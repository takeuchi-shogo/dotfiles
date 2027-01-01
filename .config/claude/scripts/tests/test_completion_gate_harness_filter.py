"""Harness Review Gate の session-aware filter が実際に効くことの回帰テスト.

配線バグ: `_get_session_initial_harness()` は `CLAUDE_SESSION_ID` env だけを見ていたが、
hook 実行環境にその env は無い (常に None)。snapshot は harness-snapshot.py が
毎セッション書いていたのに読む側が存在せず、filter は一度も動いていなかった。
session_id は hook の stdin payload から来るので、引数で受け取れることを固定する。
"""

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

SPEC = Path(__file__).resolve().parent.parent / "policy" / "completion-gate.py"


def _load():
    spec = importlib.util.spec_from_file_location("completion_gate", SPEC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_snapshot(home: Path, sid: str, files: list[str]) -> None:
    d = home / ".claude" / "session-state"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"initial-harness-{sid}.txt").write_text("\n".join(files) + "\n")


def test_snapshot_read_via_session_id_argument(tmp_path, monkeypatch):
    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    assert _load()._get_session_initial_harness("sid-1") == {"CLAUDE.md"}


def test_no_session_id_yields_empty_set(tmp_path, monkeypatch):
    """env も引数も無ければ空集合 (back-compat: filter を素通り)。"""
    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    assert _load()._get_session_initial_harness() == set()


def test_env_still_works_as_fallback(tmp_path, monkeypatch):
    _write_snapshot(tmp_path, "sid-env", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_SESSION_ID", "sid-env")
    assert _load()._get_session_initial_harness() == {"CLAUDE.md"}


def test_session_id_is_basenamed(tmp_path, monkeypatch):
    """snapshot パスは session_id で組み立てるので path traversal を持ち込ませない。"""
    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    assert _load()._get_session_initial_harness("../../etc/sid-1") == {"CLAUDE.md"}


def test_env_fallback_is_also_basenamed(tmp_path, monkeypatch):
    """引数が空のとき使う env 側も正規化する (env は信頼できる前提を置かない)。"""
    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_SESSION_ID", "../../etc/sid-1")
    assert _load()._get_session_initial_harness() == {"CLAUDE.md"}


def test_dot_session_id_rejected(tmp_path, monkeypatch):
    """basename が "." / ".." に潰れる入力はディレクトリを指すので拒否する。"""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    mod = _load()
    assert mod._get_session_initial_harness("..") == set()
    assert mod._get_session_initial_harness("some/dir/") == set()


def test_preexisting_changes_excluded_but_new_ones_kept(tmp_path, monkeypatch):
    """セッション開始時からの変更は落とし、開始後の変更は残す。"""
    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    mod = _load()

    class _Result:
        returncode = 0
        stdout = (
            chr(0)
            .join(["CLAUDE.md", ".config/claude/settings.json", "README.md", ""])
            .encode()
        )

    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: _Result())

    assert mod._get_changed_harness_files("sid-1") == [".config/claude/settings.json"]
    # 引数なしでは filter が効かず、開始時からの CLAUDE.md まで残る (バグ再現)
    assert "CLAUDE.md" in mod._get_changed_harness_files()


def test_rename_before_session_start_is_excluded(tmp_path, monkeypatch):
    """前提: AGENTS.md の改名が、セッション開始前から未 commit で残っている。
    検証: harness-snapshot.py の記録を差し引くと、改名元の AGENTS.md も対象に残らない。
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "AGENTS.md").write_text("rules\n" * 20)
    ident = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    for args in (
        ["init", "-q"],
        ["add", "."],
        [*ident, "commit", "-qm", "init"],
        ["mv", "AGENTS.md", "AGENTS.md.example"],
    ):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    monkeypatch.chdir(repo)
    monkeypatch.setenv("HOME", str(tmp_path))
    snapshot = SPEC.parent.parent / "runtime" / "harness-snapshot.py"
    subprocess.run(
        [sys.executable, str(snapshot)],
        input=json.dumps({"session_id": "sid-1"}),
        text=True,
        check=True,
    )
    mod = _load()
    assert mod._get_changed_harness_files() == ["AGENTS.md"]
    assert mod._get_changed_harness_files("sid-1") == []


def _run_main(mod, monkeypatch, payload, seen):
    """main() を stdin payload つきで走らせ、gate に届いた session_id を捕まえる。"""

    def _gate(session_id: str = ""):
        seen["session_id"] = session_id
        return None

    monkeypatch.setattr(mod, "_check_harness_review_gate", _gate)
    monkeypatch.setattr(mod, "_find_incomplete_plan", lambda: None)
    monkeypatch.setattr(mod, "_detect_test_command", lambda: None)
    monkeypatch.setattr(mod, "_get_retry_count", lambda: 0)
    monkeypatch.setattr(mod, "_reset_ralph", lambda: None)
    monkeypatch.setattr(mod, "_reset_retries", lambda: None)
    monkeypatch.setattr(mod, "_check_fabricated_claims", lambda _d: None)
    monkeypatch.delenv("CLAUDE_SKIP_TEST_GATE", raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO(payload))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    mod.main()


def test_main_wires_stdin_session_id_into_the_gate(monkeypatch):
    """配線の回帰: main() の呼び出しで引数を落とすとこのテストが落ちる。"""
    seen: dict = {}
    mod = _load()
    _run_main(mod, monkeypatch, json.dumps({"session_id": "sid-from-stdin"}), seen)
    assert seen["session_id"] == "sid-from-stdin"


def test_main_survives_non_object_stdin_json(monkeypatch):
    """valid JSON でも object でなければ .get は無い。落とさず素通りさせる。"""
    seen: dict = {}
    mod = _load()
    _run_main(mod, monkeypatch, "null", seen)
    assert seen["session_id"] == ""


FLAG_LIB = Path(__file__).resolve().parent.parent / "lib" / "harness_review_flag.py"


def _load_flag_lib():
    spec = importlib.util.spec_from_file_location("harness_review_flag", FLAG_LIB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gate_finds_the_pass_flag_review_actually_writes(tmp_path, monkeypatch):
    """/review の PASS が gate に届くこと。

    harness_review_flag.py は session_id を持たず常に未フィルタの全 harness diff を
    鍵にする。gate 側が session-filtered な部分集合で鍵を作ると、セッション開始時から
    dirty なツリーでは両者のハッシュが一致しない。正当な PASS を取っても永久に
    block し続ける。実 git repo で fingerprint まで通す。
    """
    repo = tmp_path / "repo"
    new_file = ".config/claude/scripts/runtime/session-load.js"
    (repo / ".config/claude/scripts/runtime").mkdir(parents=True)
    (repo / "CLAUDE.md").write_text("a\n")
    (repo / new_file).write_text("a\n")
    for cmd in (
        ["init", "-q"],
        ["config", "user.email", "t@example.com"],
        ["config", "user.name", "t"],
        ["add", "."],
        ["commit", "-qm", "init"],
    ):
        subprocess.run(["git", *cmd], cwd=repo, check=True, capture_output=True)
    (repo / "CLAUDE.md").write_text("b\n")
    (repo / new_file).write_text("b\n")

    _write_snapshot(tmp_path, "sid-1", ["CLAUDE.md"])
    state_dir = tmp_path / ".claude" / "session-state"
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_SESSION_STATE_DIR", str(state_dir))
    monkeypatch.delenv("CLAUDE_SESSION_ID", raising=False)
    monkeypatch.chdir(repo)

    mod = _load()
    lib = _load_flag_lib()

    # 開始後に変わったのは 1 件だけ → block 判定はその集合で行う
    assert mod._get_changed_harness_files("sid-1") == [new_file]
    # PASS 前は block する
    assert mod._check_harness_review_gate("sid-1") is not None

    # /review が PASS を書いたら gate は通る
    assert lib.write_flag() is True
    assert mod._check_harness_review_gate("sid-1") is None
