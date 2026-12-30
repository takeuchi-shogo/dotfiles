"""build-claude.sh の gate としての振る舞い (CI と lefthook が --check を呼ぶ)。"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".config/claude/scripts/lifecycle/build-claude.sh"
TEMPLATES = ".config/claude/templates/claude-md"
OUTPUTS = [".config/claude/CLAUDE.md", ".codex/AGENTS.md"]


def _run(repo: Path, *args: str) -> int:
    cmd = ["bash", str(SCRIPT), *args]
    return subprocess.run(cmd, cwd=repo, capture_output=True).returncode


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """前提: テンプレートだけがあり、生成物はまだ無い別リポジトリ。"""
    shutil.copytree(ROOT / TEMPLATES, tmp_path / TEMPLATES)
    (tmp_path / ".codex").mkdir()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


@pytest.mark.parametrize("drifted", OUTPUTS)
def test_check_fails_when_either_output_drifts(repo: Path, drifted: str):
    """検証: 片方の生成物だけがずれても --check は非 0 で終わる。"""
    assert _run(repo) == 0
    assert _run(repo, "--check") == 0
    with (repo / drifted).open("a") as f:
        f.write("drift\n")
    assert _run(repo, "--check") == 1


@pytest.mark.parametrize("arg", ["--chekc", ""])
def test_unknown_argument_does_not_write(repo: Path, arg: str):
    """検証: --check の打ち間違いや空の変数展開で書き込みモードに入らない。"""
    assert _run(repo, arg) == 2
    assert not any((repo / o).exists() for o in OUTPUTS)
