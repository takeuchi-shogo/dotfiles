"""Tests for the block ceiling of the Harness Review Gate in completion-gate.py.

Regression: when /review cannot reach PASS for a reason the agent cannot fix
(an unavailable external reviewer), the gate blocked every Stop with the same
message and the session answered "waiting" dozens of times. The gate now blocks
the same harness state a bounded number of times, then lets the stop through
without writing the PASS flag.
"""

import json
import os
import sys
from importlib import import_module
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "policy"))

gate = import_module("completion-gate")


class _FakeFlagLib:
    def __init__(self, flag_dir: Path, fingerprint: str = "aaaa") -> None:
        self.flag_dir = flag_dir
        self.fingerprint = fingerprint

    def get_changed_harness_files(self) -> list[str]:
        return [".config/claude/agents/example.md"]

    def flag_path(self, files: list[str]) -> str:
        return str(self.flag_dir / f"pass-{self.fingerprint}")


@pytest.fixture
def flag_lib(monkeypatch, tmp_path):
    """前提: 未レビューのハーネス変更が 1 件あり、PASS フラグは無い。"""
    lib = _FakeFlagLib(tmp_path / "flags")
    lib.flag_dir.mkdir()
    counter_dir = tmp_path / "counters"
    monkeypatch.setattr(gate, "_flag_lib", lib)
    monkeypatch.setattr(gate, "COUNTER_DIR", str(counter_dir))
    monkeypatch.setattr(
        gate, "HARNESS_GATE_COUNTER_FILE", str(counter_dir / "harness-gate-blocks.json")
    )
    monkeypatch.setattr(
        gate,
        "_get_changed_harness_files",
        lambda session_id="": [".config/claude/agents/example.md"],
    )
    return lib


def _block_until_released(session_id: str = "s1") -> int:
    """Stop を繰り返し、ゲートが止めた回数を返す (無限ループ防止に 20 回で打ち切る)。"""
    for blocked in range(20):
        if gate._check_harness_review_gate(session_id) is None:
            return blocked
    return 20


def test_same_harness_state_is_blocked_exactly_max_times(flag_lib, capsys):
    """検証: 同じ内容には上限回数だけ block し、その次の Stop は通す。
    通すときは、未レビューのままであることを stderr に出す。
    """
    assert _block_until_released() == gate.MAX_HARNESS_GATE_BLOCKS

    assert "未レビューのまま" in capsys.readouterr().err


def test_block_reason_shows_the_count(flag_lib):
    """検証: block の理由に「何回目か / 上限」が出る (1 回目は 1/上限)。"""
    first = gate._check_harness_review_gate("s1")

    assert first is not None
    assert first["decision"] == "block"
    assert f"(1/{gate.MAX_HARNESS_GATE_BLOCKS})" in first["reason"]


def test_release_does_not_write_the_pass_flag(flag_lib):
    """検証: 上限で停止を許しても PASS フラグは作らない (レビュー済みと偽らない)。"""
    _block_until_released()

    assert os.listdir(flag_lib.flag_dir) == []


def test_new_harness_edit_blocks_again_after_release(flag_lib):
    """事前: 上限に達して停止が許された状態。
    検証: ハーネスの内容が変わる (fingerprint が変わる) と、また 1 回目から block する。
    """
    _block_until_released()
    flag_lib.fingerprint = "bbbb"

    again = gate._check_harness_review_gate("s1")

    assert again is not None
    assert f"(1/{gate.MAX_HARNESS_GATE_BLOCKS})" in again["reason"]


def test_other_session_has_its_own_count(flag_lib):
    """検証: あるセッションで上限に達しても、別のセッションは 1 回目から block する。"""
    _block_until_released("s1")

    other = gate._check_harness_review_gate("s2")

    assert other is not None
    assert f"(1/{gate.MAX_HARNESS_GATE_BLOCKS})" in other["reason"]


def test_pass_flag_allows_stop_and_clears_the_count(flag_lib):
    """事前: 2 回 block されたあとで /review が PASS し、フラグが書かれた。
    検証: 停止を通し、数えた回数を消す (フラグが消えたら 1 回目から数え直す)。
    """
    gate._check_harness_review_gate("s1")
    gate._check_harness_review_gate("s1")
    flag = Path(flag_lib.flag_path([]))
    flag.write_text("")

    assert gate._check_harness_review_gate("s1") is None

    flag.unlink()
    after = gate._check_harness_review_gate("s1")
    assert after is not None
    assert f"(1/{gate.MAX_HARNESS_GATE_BLOCKS})" in after["reason"]


def test_fingerprint_failure_blocks_without_a_ceiling(flag_lib, monkeypatch):
    """前提: fingerprint の計算が失敗する (flag_path が RuntimeError)。
    検証: 内容を特定できないあいだは上限を使わず、毎回 block する (fail closed)。
    """

    def boom(files):
        raise RuntimeError("git failed")

    monkeypatch.setattr(flag_lib, "flag_path", boom)

    assert _block_until_released() == 20


def test_last_block_tells_the_agent_to_report(flag_lib):
    """検証: 上限に達する block だけが「次は未レビューのまま通る。ユーザーに
    報告せよ」と伝える (通すときの通知は stderr で、エージェントに届かないため)。
    """
    reasons = [
        gate._check_harness_review_gate("s1")["reason"]
        for _ in range(gate.MAX_HARNESS_GATE_BLOCKS)
    ]

    assert all("これが最後" not in reason for reason in reasons[:-1])
    assert "これが最後" in reasons[-1]
    assert "ユーザーに報告" in reasons[-1]


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "",
        "[]",
        "null",
        '{"count": 2}',
        '{"key": "pass-aaaa", "count": "3"}',
        '{"key": "pass-aaaa", "count": -100}',
        '{"key": "pass-aaaa", "count": true}',
    ],
)
def test_unusable_counter_content_counts_from_zero(flag_lib, content):
    """前提: カウンタの中身が壊れている、型が違う、負数、鍵が無い。
    検証: 例外にせず 0 回として扱い、1 回目の block になる。
    負数でも上限を超えて止め続けない。
    """
    os.makedirs(gate.COUNTER_DIR)
    Path(gate._session_scoped(gate.HARNESS_GATE_COUNTER_FILE, "s1")).write_text(content)

    first = gate._check_harness_review_gate("s1")

    assert first is not None
    assert f"(1/{gate.MAX_HARNESS_GATE_BLOCKS})" in first["reason"]
    assert _block_until_released() == gate.MAX_HARNESS_GATE_BLOCKS - 1


def test_unreadable_counter_path_still_blocks(flag_lib):
    """前提: カウンタのパスがディレクトリになっていて、読むことも書くこともできない。
    検証: hook を落とさず、回数を数えられないあいだは毎回 block する (fail closed)。
    """
    Path(gate._session_scoped(gate.HARNESS_GATE_COUNTER_FILE, "s1")).mkdir(parents=True)

    assert _block_until_released() == 20


def test_stop_stays_allowed_after_release(flag_lib):
    """事前: 上限に達して停止が許された。内容は変わっていない。
    検証: 次の Stop も通す (数え直して、また止めたりしない)。
    """
    _block_until_released()

    assert gate._check_harness_review_gate("s1") is None
    assert gate._check_harness_review_gate("s1") is None


def test_without_session_id_the_gate_is_still_capped(flag_lib):
    """前提: session_id が取れない (共有のカウンタになる)。
    検証: その場合も同じ上限で止まる。
    """
    assert _block_until_released("") == gate.MAX_HARNESS_GATE_BLOCKS


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(None, 3), ("5", 5), ("1", 1), ("0", 1), ("-4", 1), ("abc", 3), ("", 3)],
)
def test_env_limit_cannot_disable_the_gate(raw, expected):
    """検証: 環境変数が 0 以下なら 1 に、数字でなければ既定の 3 にする。
    (0 を許すと、ゲートが 1 回も止めずに黙って無効になる)
    """
    assert gate._harness_gate_block_limit(raw) == expected


def test_main_advances_the_count_once_per_stop(flag_lib, monkeypatch, capsys):
    """前提: plan なし、retry 0、未レビューのハーネス変更あり。main() を通す。
    検証: Stop 1 回につき block は 1 回分だけ進み、上限の次の Stop では
    harness gate が止めずにテストのゲートまで進む。
    """
    reached: list[str] = []
    monkeypatch.setattr(gate, "_get_retry_count", lambda: 0)
    monkeypatch.setattr(gate, "_reset_retries", lambda: None)
    monkeypatch.setattr(gate, "_reset_ralph", lambda: None)
    monkeypatch.setattr(gate, "_find_incomplete_plan", lambda: None)
    monkeypatch.setattr(
        gate, "_detect_test_command", lambda: reached.append("test gate")
    )
    monkeypatch.delenv("CLAUDE_SKIP_TEST_GATE", raising=False)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)

    reasons = []
    for _ in range(gate.MAX_HARNESS_GATE_BLOCKS):
        gate.main()
        reasons.append(json.loads(capsys.readouterr().out)["reason"])
    gate.main()

    for n, reason in enumerate(reasons, 1):
        assert f"({n}/{gate.MAX_HARNESS_GATE_BLOCKS})" in reason
    assert "test gate" in reached


def test_ceiling_stays_under_the_stop_hook_block_cap():
    """Claude Code は Stop hook の連続 block を 8 回で打ち切る。

    上限がそれ以上だと、こちらの上限に届く前にランタイムが先に止める。
    """
    assert 1 <= gate.MAX_HARNESS_GATE_BLOCKS < 8
