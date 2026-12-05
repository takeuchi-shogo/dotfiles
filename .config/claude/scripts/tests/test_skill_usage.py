"""skill_usage.py の分類テスト。

前提: tmp_path に dotfiles と同じ形の最小 git repo を作り、
      2026-01-01 に全ファイルを追加する。
検証: 利用 2 系統の合算、pin 判定、30 日猶予が tier に正しく反映されること。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runtime"))
import skill_usage  # noqa: E402

TODAY = "2026-12-01"


def _git(repo: Path, *args: str, date: str = "2026-01-01T00:00:00") -> None:
    env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    subprocess.run(
        ["git", "-C", str(repo), *args], check=True, env=env, capture_output=True
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    claude = tmp_path / ".config/claude"
    for name in ["typed", "slashed", "unused", "guarded", "stage-name"]:
        (claude / "skills" / name).mkdir(parents=True)
        (claude / "skills" / name / "SKILL.md").write_text(f"name: {name}\n")
    (claude / "commands").mkdir()
    (claude / "commands/sec.md").write_text("x")
    (claude / "agents").mkdir()
    (claude / "agents/a.md").write_text("contract: read commands/sec.md first\n")
    (claude / "agents/b.md").write_text("---\nskills: other, guarded\n---\n")
    (claude / "rules").mkdir()
    (claude / "rules/r.md").write_text("be careful with unused variables\n")
    (tmp_path / "CLAUDE.md").write_text("Plan -> Stage Name -> Implement\n")
    (claude / "settings.json").write_text(json.dumps({"enabledPlugins": {}}))
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    return tmp_path


def _tiers(repo: Path, executions: list[dict], history: list[dict]) -> dict[str, str]:
    ex = repo / "ex.jsonl"
    hi = repo / "hi.jsonl"
    ex.write_text("".join(json.dumps(d) + "\n" for d in executions))
    hi.write_text("".join(json.dumps(d) + "\n" for d in history))
    usage = skill_usage.load_usage(ex, hi)
    return {e.name: e.tier for e in skill_usage.collect(repo, usage, TODAY)}


def test_non_object_lines_are_skipped_without_crashing(repo: Path) -> None:
    """null や配列の行が混ざっても落ちず、正しい行だけを数える。"""
    ex = repo / "ex.jsonl"
    ex.write_text('null\n[1]\n{"timestamp": "2026-11-20", "skill_name": "typed"}\n')
    hi = repo / "hi.jsonl"
    hi.write_text('null\n"str"\n')
    assert skill_usage.load_usage(ex, hi) == {"typed": ["2026-11-20"]}


def test_slash_typed_usage_counts_even_without_skill_tool_record(repo: Path) -> None:
    """手で打った /slashed は history にしか残らない。これを未使用扱いしないこと。"""
    recent = skill_usage.datetime(2026, 11, 20, tzinfo=skill_usage.timezone.utc)
    recent_ms = int(recent.timestamp() * 1000)
    tiers = _tiers(
        repo,
        [{"timestamp": "2026-11-20T00:00:00+00:00", "skill_name": "typed"}],
        [
            {"display": "/slashed some args", "timestamp": recent_ms},
            {"display": "plain prompt about unused", "timestamp": recent_ms},
        ],
    )
    assert tiers["typed"] == "keep"
    assert tiers["slashed"] == "keep"


def test_unused_unreferenced_skill_past_grace_is_delete(repo: Path) -> None:
    """rules に英単語として "unused" が出てきても参照とはみなさない。"""
    assert _tiers(repo, [], [])["unused"] == "delete"


def test_reference_by_commands_path_pins_to_review(repo: Path) -> None:
    """agents が commands/sec.md を正典として読む場合、未使用でも delete にしない。"""
    assert _tiers(repo, [], [])["sec"] == "review"


def test_stage_name_spelling_in_claude_md_pins_to_review(repo: Path) -> None:
    """CLAUDE.md の段階名 "Stage Name" は stage-name スキルへの参照。"""
    assert _tiers(repo, [], [])["stage-name"] == "review"


def test_unused_within_grace_period_is_young(repo: Path) -> None:
    usage = skill_usage.load_usage(repo / "none", repo / "none")
    entries = skill_usage.collect(repo, usage, "2026-01-20")
    assert {e.name: e.tier for e in entries}["unused"] == "young"


def test_agent_frontmatter_skills_list_pins_to_review(repo: Path) -> None:
    """agents の `skills: other, guarded` で preload される skill は消さない。"""
    assert _tiers(repo, [], [])["guarded"] == "review"


def test_main_fails_instead_of_reporting_all_unused_when_a_log_is_missing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Skill ツール側のログが無いと全件 0 回に見える。delete を出さず exit 2 にする。"""
    hi = repo / "hi.jsonl"
    hi.write_text(json.dumps({"display": "/typed", "timestamp": 1}) + "\n")
    argv = ["x", "--repo", str(repo), "--history", str(hi)]
    monkeypatch.setattr(sys, "argv", [*argv, "--executions", str(repo / "absent")])
    assert skill_usage.main() == 2
    assert "delete" not in capsys.readouterr().out


def test_main_fails_when_a_log_exists_but_is_entirely_corrupt(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """history が全行壊れていると手打ちの /name が消える。黙って続行しない。"""
    ex = repo / "ex.jsonl"
    ex.write_text(json.dumps({"timestamp": "2026-11-20", "skill_name": "typed"}) + "\n")
    hi = repo / "hi.jsonl"
    hi.write_text("{not json\n{}\nnull\n")
    argv = ["x", "--repo", str(repo), "--executions", str(ex), "--history", str(hi)]
    monkeypatch.setattr(sys, "argv", argv)
    assert skill_usage.main() == 2
    assert "delete" not in capsys.readouterr().out


def test_slash_invocation_from_another_command_pins_to_review(repo: Path) -> None:
    """commands/ の本文が `/unused` を呼ぶなら、単独利用 0 回でも消さない。"""
    cmd = repo / ".config/claude/commands/caller.md"
    cmd.write_text("finally run /unused on the result\n")
    helper = repo / ".config/claude/skills/typed-helper"
    helper.mkdir()
    (helper / "SKILL.md").write_text("then run /typed\n")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "caller")
    tiers = _tiers(repo, [], [])
    assert tiers["unused"] == "review"
    assert tiers["typed"] == "review", "skills/typed-helper is not typed's own dir"


def test_last_use_older_than_stale_days_is_review(repo: Path) -> None:
    tiers = _tiers(
        repo, [{"timestamp": "2026-08-01T00:00:00+00:00", "skill_name": "typed"}], []
    )
    assert tiers["typed"] == "review"


def test_uses_30d_counts_only_the_last_30_days(repo: Path) -> None:
    """skill-audit の Weekly/Monthly 区分は直近 30 日の回数で決まる。"""
    ex = repo / "ex.jsonl"
    ex.write_text(
        json.dumps({"timestamp": "2026-11-25T00:00:00+00:00", "skill_name": "typed"})
        + "\n"
        + json.dumps({"timestamp": "2026-10-01T00:00:00+00:00", "skill_name": "typed"})
        + "\n"
    )
    usage = skill_usage.load_usage(ex, repo / "none")
    typed = {e.name: e for e in skill_usage.collect(repo, usage, TODAY)}["typed"]
    assert (typed.uses, typed.uses_30d) == (2, 1)


def test_wrongly_typed_records_are_skipped_without_crashing(repo: Path) -> None:
    """キーはあっても型・日付が不正な行は数えず、例外も出さない。"""
    ex = repo / "ex.jsonl"
    ex.write_text(
        json.dumps({"timestamp": "2026-11-20", "skill_name": ["typed"]})
        + "\n"
        + json.dumps({"timestamp": "garbage", "skill_name": "typed"})
        + "\n"
    )
    hi = repo / "hi.jsonl"
    hi.write_text(
        json.dumps({"display": 5, "timestamp": 1})
        + "\n"
        + '{"display": "/typed", "timestamp": '
        + "9" * 5000
        + "}\n"
        + "[" * 100000
        + "\n"
    )
    with hi.open("ab") as f:
        f.write(b"\xff\xfe broken bytes\n")
    assert skill_usage.load_usage(ex, hi) == {}


def test_settings_json_key_pins_to_review(repo: Path) -> None:
    """skillOverrides のキーとして設定されている skill は消さない。"""
    settings = repo / ".config/claude/settings.json"
    overrides = {"enabledPlugins": {}, "skillOverrides": {"unused": "name-only"}}
    settings.write_text(json.dumps(overrides))
    assert _tiers(repo, [], [])["unused"] == "review"


def test_main_fails_when_any_line_is_malformed(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """壊れた行が唯一の利用記録かもしれないので、混在ログでも delete を出さない。"""
    ex = repo / "ex.jsonl"
    ex.write_text(
        json.dumps({"timestamp": "2026-11-20", "skill_name": "typed"}) + "\n{broken\n"
    )
    hi = repo / "hi.jsonl"
    hi.write_text(json.dumps({"display": "/typed", "timestamp": 1}) + "\n")
    argv = ["x", "--repo", str(repo), "--executions", str(ex), "--history", str(hi)]
    monkeypatch.setattr(sys, "argv", argv)
    assert skill_usage.main() == 2
    assert "delete" not in capsys.readouterr().out
