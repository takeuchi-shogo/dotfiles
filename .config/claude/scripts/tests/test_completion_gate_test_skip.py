"""completion-gate の「前回テスト通過時から作業ツリー不変なら省略」判定のテスト。

前提: 一時ディレクトリに 1 コミットだけの git リポジトリを作る。
検証: 指紋は同一ツリーで安定し、追跡ファイル・未追跡ファイル・HEAD のどれが変わっても
変化すること。通過記録と指紋が一致したときだけ省略判定が真になること。
"""

import importlib.util
import io
import os
import subprocess
from pathlib import Path

import pytest

SPEC = Path(__file__).resolve().parent.parent / "policy" / "completion-gate.py"


def _load():
    spec = importlib.util.spec_from_file_location("completion_gate", SPEC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    (tmp_path / "a.txt").write_text("one\n")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-q", "-m", "init")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_fingerprint_is_stable_for_unchanged_tree(repo):
    gate = _load()
    assert gate._worktree_fingerprint() == gate._worktree_fingerprint()


def test_fingerprint_changes_when_tracked_file_is_modified(repo):
    gate = _load()
    before = gate._worktree_fingerprint()
    (repo / "a.txt").write_text("two\n")
    assert gate._worktree_fingerprint() != before


def test_fingerprint_changes_when_untracked_file_content_changes(repo):
    gate = _load()
    (repo / "new.txt").write_text("x\n")
    with_new = gate._worktree_fingerprint()
    (repo / "new.txt").write_text("y\n")
    assert gate._worktree_fingerprint() != with_new


def test_fingerprint_changes_when_head_moves(repo):
    gate = _load()
    before = gate._worktree_fingerprint()
    _git(repo, "commit", "-q", "--allow-empty", "-m", "empty")
    assert gate._worktree_fingerprint() != before


def test_fingerprint_covers_whole_repo_from_subdirectory(repo, monkeypatch):
    gate = _load()
    (repo / "sub").mkdir()
    monkeypatch.chdir(repo / "sub")
    before = gate._worktree_fingerprint()
    (repo / "outside-cwd.txt").write_text("z\n")
    assert gate._worktree_fingerprint() != before


def test_fingerprint_is_none_outside_git(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _load()._worktree_fingerprint() is None


def test_skip_only_after_recorded_pass_with_same_fingerprint(
    repo, monkeypatch, tmp_path_factory
):
    gate = _load()
    monkeypatch.setattr(gate, "COUNTER_DIR", str(tmp_path_factory.mktemp("state")))
    fp = gate._worktree_fingerprint()
    assert gate._tests_already_passed("task test", fp) is False
    gate._record_tests_passed("task test", fp)
    assert gate._tests_already_passed("task test", fp) is True
    assert gate._tests_already_passed("go test ./...", fp) is False
    (repo / "a.txt").write_text("changed\n")
    assert (
        gate._tests_already_passed("task test", gate._worktree_fingerprint()) is False
    )


def test_no_skip_without_fingerprint(repo, monkeypatch, tmp_path_factory):
    gate = _load()
    monkeypatch.setattr(gate, "COUNTER_DIR", str(tmp_path_factory.mktemp("state")))
    gate._record_tests_passed("task test", None)
    assert gate._tests_already_passed("task test", None) is False


def test_fingerprint_is_none_for_untracked_nested_repo(repo):
    """未追跡のネスト repo は ls-files に `dir/` で出て中身が見えないので省略しない。"""
    _git(repo, "init", "-q", "nested")
    assert _load()._worktree_fingerprint() is None


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read chmod 0 files")
def test_fingerprint_is_none_for_unreadable_untracked_file(repo):
    gate = _load()
    secret = repo / "secret.txt"
    secret.write_text("x\n")
    secret.chmod(0)
    try:
        assert gate._worktree_fingerprint() is None
    finally:
        secret.chmod(0o644)


def test_fingerprint_changes_when_untracked_file_mode_changes(repo):
    gate = _load()
    script = repo / "run.sh"
    script.write_text("echo hi\n")
    before = gate._worktree_fingerprint()
    script.chmod(0o755)
    assert gate._worktree_fingerprint() != before


def test_untracked_symlink_hashes_target_path_not_content(repo):
    gate = _load()
    (repo / "link").symlink_to("/dev/zero")
    first = gate._worktree_fingerprint()
    assert first is not None
    (repo / "link").unlink()
    (repo / "link").symlink_to("/dev/null")
    assert gate._worktree_fingerprint() != first


def test_fingerprint_is_none_when_untracked_bytes_exceed_cap(repo, monkeypatch):
    gate = _load()
    monkeypatch.setattr(gate, "FINGERPRINT_MAX_UNTRACKED_BYTES", 4)
    (repo / "big.txt").write_text("12345\n")
    assert gate._worktree_fingerprint() is None


def test_expired_pass_marker_is_ignored(repo, monkeypatch, tmp_path_factory):
    gate = _load()
    monkeypatch.setattr(gate, "COUNTER_DIR", str(tmp_path_factory.mktemp("state")))
    fp = gate._worktree_fingerprint()
    gate._record_tests_passed("task test", fp)
    old = gate.time.time() - gate.PASS_MARKER_TTL_SEC - 1
    os.utime(gate._pass_marker_path("task test"), (old, old))
    assert gate._tests_already_passed("task test", fp) is False


@pytest.fixture
def gate_for_main(repo, monkeypatch, tmp_path_factory):
    """main() を外部状態から切り離す。テスト実行と助言だけを観測できるようにする。"""
    gate = _load()
    state = tmp_path_factory.mktemp("state")
    monkeypatch.setattr(gate, "COUNTER_DIR", str(state))
    monkeypatch.setattr(gate, "COUNTER_FILE", str(state / "retries"))
    monkeypatch.setattr(gate, "RALPH_COUNTER_FILE", str(state / "ralph"))
    monkeypatch.setattr(gate, "_find_incomplete_plan", lambda: None)
    monkeypatch.setattr(gate, "_check_harness_review_gate", lambda *_: None)
    monkeypatch.setattr(gate, "_detect_test_command", lambda: "task test")
    monkeypatch.setattr(gate, "_try_selective_tests", lambda: None)
    for name in (
        "_check_test_coverage_for_changes",
        "_check_design_rationale",
        "_check_progress_log",
        "_check_clean_state",
        "_check_session_focus",
        "_check_knowledge_extraction",
        "_check_ui_verification",
    ):
        monkeypatch.setattr(gate, name, lambda: None)
    monkeypatch.setattr(gate, "_check_review_gate", lambda: "ADVISORY")
    calls = []
    gate.calls = calls
    return gate


def _run_main(gate, monkeypatch, capsys, test_result):
    gate.calls.clear()

    def fake_run(cmd):
        gate.calls.append(cmd)
        return test_result

    monkeypatch.setattr(gate, "_run_tests", fake_run)
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    gate.main()
    return capsys.readouterr().out


def test_main_skips_tests_on_unchanged_tree_but_keeps_advisories(
    gate_for_main, repo, monkeypatch, capsys
):
    gate = gate_for_main
    out = _run_main(gate, monkeypatch, capsys, (True, "ok"))
    assert gate.calls == ["task test"]
    assert "ADVISORY" in out
    out = _run_main(gate, monkeypatch, capsys, (True, "ok"))
    assert gate.calls == []
    assert "ADVISORY" in out
    (repo / "a.txt").write_text("changed\n")
    _run_main(gate, monkeypatch, capsys, (True, "ok"))
    assert gate.calls == ["task test"]


def test_main_does_not_record_pass_when_tests_fail(gate_for_main, monkeypatch, capsys):
    gate = gate_for_main
    out = _run_main(gate, monkeypatch, capsys, (False, "boom"))
    assert '"decision": "block"' in out
    _run_main(gate, monkeypatch, capsys, (True, "ok"))
    assert gate.calls == ["task test"]
