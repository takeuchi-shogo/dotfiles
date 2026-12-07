#!/usr/bin/env python3
"""Completion Gate — run tests before allowing agent to stop.

Detects project type, runs appropriate test command, and injects failure
info as additionalContext so the agent can self-correct.
Uses a retry counter to prevent infinite loops (max 2 retries).

Features:
  - Selective test running: run related tests first, then full suite (Stripe Minions)
  - Graduated completion: partial handback with structured report (Stripe Minions)
Ref: Harness Engineering Best Practices 2026 — "Completion Gates (Stop)"

Triggered by: hooks.Stop
Output: JSON with additionalContext on stdout (if tests fail)
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time

# Single implementation of the review-flag key lives in lib/ (shared with /review).
# Resolved from __file__ here because the sys.path insert further down runs too late.
_FLAG_LIB_PATH = (
    pathlib.Path(__file__).resolve().parent.parent / "lib" / "harness_review_flag.py"
)
_flag_lib_error = ""
try:
    _spec = importlib.util.spec_from_file_location(
        "harness_review_flag", _FLAG_LIB_PATH
    )
    _flag_lib = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_flag_lib)
except Exception as exc:  # noqa: BLE001
    _flag_lib = None
    _flag_lib_error = f"{_FLAG_LIB_PATH}: {type(exc).__name__}: {exc}"

MAX_RETRIES = 2

# Graduated completion mode (Stripe Minions pattern)
# "strict" = default, block on test failure
# "graduated" = allow partial completion with handback report
COMPLETION_MODE = os.environ.get("COMPLETION_MODE", "strict")
COUNTER_DIR = os.path.join(tempfile.gettempdir(), "claude-completion-gate")
COUNTER_FILE = os.path.join(COUNTER_DIR, "retries")
RALPH_COUNTER_FILE = os.path.join(COUNTER_DIR, "ralph-iterations")

# Ralph Loop — active plan detection
# Ref: "Long-Running Claude" — Ralph Loop with success criteria + max iterations
PLAN_DIRS = [
    os.path.join(os.getcwd(), "docs", "plans", "active"),
    os.path.join(os.getcwd(), "tmp", "plans"),
]

# Ralph Loop — success criteria support
# Set COMPLETION_PROMISE to a string the agent must output to signal true completion
COMPLETION_PROMISE = os.environ.get("COMPLETION_PROMISE", "")
# Max iterations before Ralph Loop allows stop (prevents infinite loops)
MAX_RALPH_ITERATIONS = int(os.environ.get("MAX_RALPH_ITERATIONS", "7"))

# Harness Review Gate — path markers and flag dir live in lib/harness_review_flag.py
# 同じ内容のハーネス変更に対して停止を止める回数の上限。超えたら未レビューのまま停止を
# 許す (フラグは書かれないので、内容が変わるか次のセッションになれば再び止める)。
# レビューが外部要因で PASS にできないとき、同じ block を際限なく繰り返さないため。
DEFAULT_HARNESS_GATE_BLOCKS = 3


def _harness_gate_block_limit(raw: str | None) -> int:
    """Parse MAX_HARNESS_GATE_BLOCKS. 0 以下や数字でない値でゲートを無効にさせない。"""
    try:
        return max(1, int(raw)) if raw is not None else DEFAULT_HARNESS_GATE_BLOCKS
    except ValueError:
        return DEFAULT_HARNESS_GATE_BLOCKS


MAX_HARNESS_GATE_BLOCKS = _harness_gate_block_limit(
    os.environ.get("MAX_HARNESS_GATE_BLOCKS")
)
HARNESS_GATE_COUNTER_FILE = os.path.join(COUNTER_DIR, "harness-gate-blocks.json")

# Review Gate — edit count threshold for review reminder
REVIEW_EDIT_THRESHOLD = 10
EDIT_COUNTER_FILE = os.path.join(
    os.environ.get(
        "CLAUDE_SESSION_STATE_DIR",
        os.path.join(os.environ.get("HOME", ""), ".claude", "session-state"),
    ),
    "edit-counter.json",
)


def _get_retry_count() -> int:
    try:
        with open(COUNTER_FILE) as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def _set_retry_count(n: int) -> None:
    os.makedirs(COUNTER_DIR, exist_ok=True)
    with open(COUNTER_FILE, "w") as f:
        f.write(str(n))


def _reset_retries() -> None:
    try:
        os.remove(COUNTER_FILE)
    except FileNotFoundError:
        pass


def _session_scoped(path: str, session_id: str) -> str:
    """Embed session_id in the file name so concurrent sessions keep separate state.

    Without a usable id (no hook stdin, or characters that could leave the
    directory) the shared legacy path is kept.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session_id):
        return path
    root, ext = os.path.splitext(path)
    return f"{root}-{session_id}{ext}"


def _get_ralph_count() -> int:
    try:
        with open(RALPH_COUNTER_FILE) as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def _set_ralph_count(n: int) -> None:
    os.makedirs(COUNTER_DIR, exist_ok=True)
    with open(RALPH_COUNTER_FILE, "w") as f:
        f.write(str(n))


def _reset_ralph() -> None:
    pathlib.Path(RALPH_COUNTER_FILE).unlink(missing_ok=True)


def _harness_gate_block_count(counter_file: str, key: str) -> int:
    """How many times the gate already blocked this exact harness state."""
    try:
        with open(counter_file) as f:
            state = json.load(f)
    except (OSError, ValueError):
        return 0
    if not isinstance(state, dict) or state.get("key") != key:
        return 0
    count = state.get("count")
    return count if type(count) is int and count >= 0 else 0


def _set_harness_gate_block_count(counter_file: str, key: str, count: int) -> None:
    os.makedirs(COUNTER_DIR, exist_ok=True)
    with open(counter_file, "w") as f:
        json.dump({"key": key, "count": count}, f)


def _has_taskfile_test_target(cwd: str) -> bool:
    """True if a Taskfile in cwd declares a top-level `test:` target."""
    for name in ("Taskfile.yml", "Taskfile.yaml"):
        path = os.path.join(cwd, name)
        if not os.path.exists(path):
            continue
        try:
            with open(path) as f:
                if any(re.match(r"^ {2}test:\s*$", line) for line in f):
                    return True
        except OSError as exc:
            print(
                f"[completion-gate] {name} read failed: {exc}",
                file=sys.stderr,
            )
    return False


def _uses_pytest(cwd: str) -> bool:
    """True if conftest.py / pytest.ini exists or a project config mentions pytest."""
    if any(
        os.path.exists(os.path.join(cwd, name))
        for name in ("conftest.py", "pytest.ini")
    ):
        return True
    for name in ("pyproject.toml", "setup.cfg", "tox.ini"):
        try:
            with open(os.path.join(cwd, name), encoding="utf-8") as f:
                if "pytest" in f.read():
                    return True
        except FileNotFoundError:
            continue
        except (OSError, UnicodeDecodeError) as exc:
            print(f"[completion-gate] {name} read failed: {exc}", file=sys.stderr)
    return False


def _detect_test_command() -> str | None:
    """Detect the appropriate test command for the current project.

    An explicit Taskfile `test:` target outranks the inferred per-ecosystem
    commands below: it is the project's own declared entry point.
    """
    cwd = os.getcwd()

    if shutil.which("task") and _has_taskfile_test_target(cwd):
        return "task test"

    # Node.js — check for test script in package.json
    pkg_json = os.path.join(cwd, "package.json")
    if os.path.exists(pkg_json):
        try:
            with open(pkg_json) as f:
                pkg = json.load(f)
            if "test" in pkg.get("scripts", {}):
                # Detect package manager
                if os.path.exists(os.path.join(cwd, "bun.lockb")):
                    return "bun test"
                if os.path.exists(os.path.join(cwd, "pnpm-lock.yaml")):
                    return "pnpm test"
                return "npm test"
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(
                f"[completion-gate] package.json parse failed: {exc}",
                file=sys.stderr,
            )

    # Go
    if os.path.exists(os.path.join(cwd, "go.mod")):
        return "go test ./..."

    if _uses_pytest(cwd):
        return "python3 -m pytest --tb=short -q"

    # Rust
    if os.path.exists(os.path.join(cwd, "Cargo.toml")):
        return "cargo test"

    # bats (shell script tests)
    if os.path.isdir(os.path.join(cwd, "test")) and any(
        f.endswith(".bats") for f in os.listdir(os.path.join(cwd, "test"))
    ):
        return "bats test/"

    return None


def _run_tests(cmd: str) -> tuple[bool, str]:
    """Run tests and return (success, output)."""
    try:
        # shell=False + shlex.split: 検出される test コマンドは単純な argv
        # (npm test / go test ./... / pytest ...) でシェルメタ文字を含まないため、
        # シェル注入面を排除しても挙動は不変。
        result = subprocess.run(
            shlex.split(cmd),
            shell=False,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=os.getcwd(),
            env={**os.environ, "NO_COLOR": "1", "CI": "1", "ENV": "local"},
        )
        output = (result.stdout + result.stderr).strip()
        # Limit output to last 30 lines
        lines = output.split("\n")
        if len(lines) > 30:
            output = "\n".join(["...(truncated)"] + lines[-30:])
        return result.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, "テストがタイムアウトしました (120秒)"
    except Exception as exc:
        print(
            f"[completion-gate] test run failed: {exc}",
            file=sys.stderr,
        )
        return False, f"test runner exception: {exc}"


FINGERPRINT_MAX_UNTRACKED_BYTES = 64 * 1024 * 1024
PASS_MARKER_TTL_SEC = 3600


def _hash_untracked(top: str, names: list[bytes], h: "hashlib._Hash") -> bool:
    """未追跡ファイルを h に混ぜる。内容を確定できない物が 1 つでもあれば False。"""
    total = 0
    for name in names:
        path = os.path.join(top, os.fsdecode(name))
        h.update(name + b"\0")
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            h.update(b"L" + os.fsencode(os.readlink(path)))
            continue
        if not stat.S_ISREG(st.st_mode):
            return False
        total += st.st_size
        if total > FINGERPRINT_MAX_UNTRACKED_BYTES:
            return False
        h.update(f"{stat.S_IMODE(st.st_mode):o}".encode())
        with open(path, "rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    return True


def _worktree_fingerprint() -> str | None:
    """HEAD・未コミット差分・未追跡ファイル内容のハッシュ。確定できなければ None。

    Stop のたびに全テスト (dotfiles では ~45s) を回していたため、前回通過時と
    作業ツリーが同一なら結果も同一とみなして省略する判定に使う。None は
    「省略しない (テストを実行する)」側に倒すための値。
    指紋に入らない入力 (gitignore 済みファイル・環境変数・repo 外の状態・flaky)
    は PASS_MARKER_TTL_SEC で再実行させて上限を切る。
    """

    def git(*args: str, cwd: str | None = None) -> bytes:
        return subprocess.run(
            ["git", *args],
            capture_output=True,
            check=True,
            timeout=10,
            cwd=cwd or os.getcwd(),
        ).stdout

    try:
        top = os.fsdecode(git("rev-parse", "--show-toplevel").strip())
        h = hashlib.sha256()
        h.update(git("rev-parse", "HEAD", cwd=top))
        h.update(
            git(
                "diff",
                "HEAD",
                "--binary",
                "--no-ext-diff",
                "--no-textconv",
                "--no-color",
                "--ignore-submodules=none",
                cwd=top,
            )
        )
        untracked = git("ls-files", "-o", "--exclude-standard", "-z", cwd=top)
        names = sorted(filter(None, untracked.split(b"\0")))
        if not _hash_untracked(top, names, h):
            return None
    except (subprocess.SubprocessError, OSError):
        return None
    return h.hexdigest()


def _pass_marker_path(test_cmd: str) -> str:
    raw = f"{os.getcwd()}\0{test_cmd}".encode(errors="surrogateescape")
    key = hashlib.sha256(raw).hexdigest()[:16]
    return os.path.join(COUNTER_DIR, f"tests-passed-{key}")


def _tests_already_passed(test_cmd: str, fingerprint: str | None) -> bool:
    if fingerprint is None:
        return False
    path = _pass_marker_path(test_cmd)
    try:
        age = time.time() - os.stat(path).st_mtime
        if not 0 <= age < PASS_MARKER_TTL_SEC:
            return False
        with open(path, encoding="utf-8") as f:
            return f.read().strip() == fingerprint
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as exc:
        print(f"[completion-gate] pass marker unreadable: {exc}", file=sys.stderr)
        return False


def _record_tests_passed(test_cmd: str, fingerprint: str | None) -> None:
    if fingerprint is None:
        return
    path = _pass_marker_path(test_cmd)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        os.makedirs(COUNTER_DIR, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(fingerprint)
        os.replace(tmp, path)
    except OSError as exc:
        print(f"[completion-gate] pass marker write failed: {exc}", file=sys.stderr)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


def _classify_test_failure(output: str) -> tuple[str, str]:
    """Classify test failure pattern and return (category, hint).

    Returns:
        (category, hint) where category is the failure type and hint is
        a targeted fix suggestion for the agent.
    """
    output_lower = output.lower()

    # Type errors
    if any(
        kw in output_lower
        for kw in [
            "type error",
            "typeerror",
            "cannot assign",
            "incompatible type",
            "type mismatch",
        ]
    ):
        return (
            "type_error",
            "型定義を確認し、引数・戻り値の型を修正してください。import の不足も確認。",
        )

    # Nil/null pointer
    if any(
        kw in output_lower
        for kw in [
            "nil pointer",
            "null pointer",
            "nullpointerexception",
            "cannot read properties of null",
            "cannot read properties of undefined",
            "typeerror: cannot read",
        ]
    ):
        return (
            "nil_null",
            "nil/null チェックを追加してください。"
            "オプショナルチェーン(?.)やガード節を検討。",
        )

    # Assertion failures
    if any(
        kw in output_lower
        for kw in ["assert", "expected", "to equal", "to be", "got:", "want:"]
    ):
        return (
            "assertion",
            "期待値と実際の出力を比較し、ロジックの誤りを修正してください。テストの期待値が古い可能性も検討。",
        )

    # Import/module errors
    if any(
        kw in output_lower
        for kw in [
            "import error",
            "module not found",
            "cannot find module",
            "no such file",
            "unresolved import",
        ]
    ):
        return (
            "import",
            "import パスとモジュール名を確認してください。"
            "ファイルの移動・リネームが原因の可能性。",
        )

    # Compilation errors
    if any(
        kw in output_lower
        for kw in [
            "syntax error",
            "syntaxerror",
            "unexpected token",
            "compile error",
            "build failed",
        ]
    ):
        return (
            "syntax",
            "構文エラーを修正してください。括弧の対応、セミコロン、インデントを確認。",
        )

    # Timeout
    if any(kw in output_lower for kw in ["timeout", "timed out", "deadline exceeded"]):
        return (
            "timeout",
            "テストがタイムアウトしています。無限ループ、未解決の非同期処理、外部依存のモックを確認。",
        )

    # Permission / access
    if any(
        kw in output_lower for kw in ["permission denied", "eacces", "access denied"]
    ):
        return (
            "permission",
            "ファイルまたはリソースのアクセス権限を確認してください。",
        )

    return ("unknown", "テスト出力を注意深く読み、失敗の根本原因を特定してください。")


SNAPSHOT_FILE = os.path.join(
    os.environ.get(
        "CLAUDE_SESSION_STATE_DIR",
        os.path.join(os.environ.get("HOME", ""), ".claude", "session-state"),
    ),
    "active-plans-snapshot.json",
)


def _load_plan_snapshot() -> dict:
    """Load the session-start snapshot of active plans."""
    try:
        with open(SNAPSHOT_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _is_session_relevant(plan_name: str, plan_path: str, snapshot: dict) -> bool:
    """Check if a plan was created or modified during the current session."""
    if not snapshot or "plans" not in snapshot:
        # No snapshot = no session-load ran
        # Treat all plans as relevant (backward compat)
        return True

    known = snapshot.get("plans", {})
    if plan_name not in known:
        # Plan was created after session start
        return True

    try:
        current_mtime = os.path.getmtime(plan_path)
        snapshot_mtime = known[plan_name].get("mtime", 0)
        # Modified since session start (tolerance: 1 second)
        if current_mtime > snapshot_mtime / 1000 + 1:
            return True
    except OSError:
        return True

    return False


def _has_active_status(lines: list[str]) -> bool:
    """Check if plan has 'status: active' in frontmatter — skip these plans."""
    in_frontmatter = False
    for line in lines:
        stripped = line.strip()
        if stripped == "---":
            if not in_frontmatter:
                in_frontmatter = True
                continue
            else:
                break  # end of frontmatter
        if in_frontmatter and stripped.startswith("status:"):
            value = stripped.split(":", 1)[1].strip().lower()
            return value == "active"
    return False


def _extract_success_criteria(lines: list[str]) -> str | None:
    """Extract success_criteria from plan frontmatter.

    Both schemas are in use across docs/plans/active/: a scalar string
    (PLANS.md Required Sections) and a YAML list (resume-anchor-contract.md).
    Reading only the scalar form made list-form plans fall back to the generic
    COMPLETION_PROMISE with no signal, so both are accepted here.

    This is a line scanner, not a YAML parser. Only an unindented
    ``success_criteria:`` is read, so an indented key of the same name under
    some other mapping is ignored. Scalar, block sequence (``- ``) and block
    scalar (``|`` / ``>``) forms are understood; comments and blank lines
    inside a block are skipped; an unindented line ends the block. Anything
    else returns None so the caller falls back to the generic prompt, rather
    than surfacing a wrong value such as ">" or "[]".
    """
    in_frontmatter = False
    mode: str | None = None
    items: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        if stripped == "---":
            if not in_frontmatter:
                in_frontmatter = True
                continue
            break
        if not in_frontmatter:
            continue
        if mode:
            if not stripped or stripped.startswith("#"):
                continue
            if len(raw) - len(raw.lstrip()) == 0:
                break
            if mode == "list":
                if not stripped.startswith("- "):
                    break
                items.append(stripped[2:].strip().strip("\"'"))
            else:
                items.append(stripped)
            continue
        if raw.startswith("success_criteria:"):
            value = stripped.split(":", 1)[1].strip()
            if value in ("|", ">", "|-", ">-", "|+", ">+"):
                mode = "block"
                continue
            if value in ("[]", "{}", "~", "null"):
                return None
            if value:
                return value
            mode = "list"
    if not items:
        return None
    return " / ".join(items) if mode == "list" else " ".join(items)


def _format_criteria_lines(
    plan_name: str, success_criteria: str | None, fallback: str | None
) -> list[str]:
    """Render the success-criteria block of the Ralph Loop message.

    Names the source of the criteria. Substituting ``fallback`` for a missing
    ``success_criteria`` without saying so let a generic env string read as the
    plan's own criteria, which hides plans that never declared any.
    """
    if success_criteria:
        return [f"  成功基準 (plan frontmatter): {success_criteria}", ""]
    if fallback:
        return [
            f"  成功基準 (汎用 fallback): {fallback}",
            f"  ⚠ '{plan_name}' の frontmatter に success_criteria が"
            "無い/読めないため、plan 固有の完了条件では判定していません "
            "(このゲートが読むのは frontmatter だけで、本文の "
            "`## Success Criteria` は読みません)。"
            "resume-anchor-contract.md の Success Criteria Schema に従い "
            "frontmatter を補ってください。",
            "",
        ]
    return [
        f"  ⚠ '{plan_name}' に success_criteria が無く、汎用 fallback も未設定です。"
        "完了条件が未定義のまま Ralph Loop が回っています。",
        "",
    ]


def _find_incomplete_plan() -> tuple[str, list[str], str | None] | None:
    """Find active plan with unchecked items that is relevant to the current session.

    Returns (plan_name, pending_items, success_criteria) or None.
    """
    import glob

    snapshot = _load_plan_snapshot()

    for plan_dir in PLAN_DIRS:
        if not os.path.isdir(plan_dir):
            continue
        for plan_file in glob.glob(os.path.join(plan_dir, "*.md")):
            plan_name = os.path.basename(plan_file)

            if not _is_session_relevant(plan_name, plan_file, snapshot):
                continue

            try:
                with open(plan_file) as f:
                    lines = f.readlines()
            except OSError:
                continue

            # status: active means another session owns this plan — skip
            if _has_active_status(lines):
                continue

            pending = [
                ln.strip()
                for ln in lines
                if ln.strip().startswith("- [ ]") and "(blocked:" not in ln
            ]
            if pending:
                criteria = _extract_success_criteria(lines)
                return (plan_name, pending, criteria)
    return None


def _check_layer0_verification() -> str | None:
    """Layer 0: Check if tests exist but were never run in this session (advisory).

    Trust Verification Policy: テスト結果 > レビュー合意 > 自己評価。
    テストファイルが存在するのにテストが実行されていない場合に警告。
    Ref: references/trust-verification-policy.md
    """
    test_cmd = _detect_test_command()
    if not test_cmd:
        return None  # no tests to run

    # Check session state for test execution history
    _home = os.environ.get("HOME") or os.path.expanduser("~")
    state_dir = os.environ.get(
        "CLAUDE_SESSION_STATE_DIR",
        os.path.join(_home, ".claude", "session-state"),
    )
    test_history = os.path.join(state_dir, "test-execution.json")
    try:
        with open(test_history) as f:
            history = json.load(f)
        if history.get("last_run_epoch", 0) > 0:
            return None  # tests were run
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"[Layer 0] test history not found: {exc}", file=sys.stderr)

    return (
        "[Layer 0 — Trust Verification] テストコマンドが検出されましたが、"
        "このセッションでテストが実行された記録がありません。"
        f"コマンド: `{test_cmd}` を実行してから完了してください。"
        "テスト結果は LLM の判断より常に優先されます。"
    )


def _check_review_gate() -> str | None:
    """Check if session had significant edits without review.

    Reads edit-counter.json (managed by suggest-compact.js).
    Returns a reminder message if edits exceed threshold, else None.
    This is advisory only — does not block stop.
    """
    try:
        with open(EDIT_COUNTER_FILE) as f:
            counter = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    edit_count = counter.get("count", 0)
    if edit_count < REVIEW_EDIT_THRESHOLD:
        return None

    return (
        f"[Review Gate] このセッションで {edit_count} 回の編集がありました。"
        "`/review` でコードレビューを実行することを推奨します。"
    )


def _get_session_initial_harness(session_id: str = "") -> set[str]:
    """Read snapshot of files modified at session start.

    Returns empty set if snapshot is missing (back-compat: behave as before).
    Used to filter out parallel-session edits from this session's harness gate.

    session_id comes from the hook stdin payload. CLAUDE_SESSION_ID is not set
    in the hook environment, so the env lookup alone always yielded "" and the
    filter never ran (harness-snapshot.py wrote snapshots nobody read).
    """
    sid = os.path.basename(session_id or os.environ.get("CLAUDE_SESSION_ID", ""))
    if not sid or sid in (".", ".."):
        return set()
    snapshot = os.path.join(
        os.environ.get("HOME", ""),
        ".claude",
        "session-state",
        f"initial-harness-{sid}.txt",
    )
    if not os.path.exists(snapshot):
        return set()
    try:
        with open(snapshot, encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except OSError:
        return set()


def _get_changed_harness_files(session_id: str = "") -> list[str]:
    """Get uncommitted harness file changes from git diff.

    Filters out files that were already modified when this session started
    (parallel session edits). Without filter, multi-session workflow triggers
    false-positive Harness Review Gate warnings on each session.
    """
    all_changed = _flag_lib.get_changed_harness_files()

    # Session-aware filter: exclude files that were already modified at session start
    initial = _get_session_initial_harness(session_id)
    if initial:
        return [f for f in all_changed if f not in initial]
    return all_changed


def _check_harness_review_gate(session_id: str = "") -> dict | None:
    """Mandatory review gate for harness file changes.

    Blocks stop if harness files changed without /review PASS. The same harness
    state is blocked at most MAX_HARNESS_GATE_BLOCKS times; after that the stop is
    allowed with the flag still unwritten, so a new edit or session blocks again.
    The ceiling needs the fingerprint as its key: while the fingerprint cannot be
    computed, every stop is blocked.
    The flag is keyed by a content fingerprint (harness_review_flag.fingerprint),
    so any edit after review invalidates it. A fingerprint failure blocks (fail
    closed). The fingerprint covers the unfiltered changed set, as /review writes.
    """
    if _flag_lib is None:
        return {
            "decision": "block",
            "reason": (
                "[Harness Review Gate] review flag ライブラリを読み込めません:\n"
                f"  {_flag_lib_error}\n\n"
                "lib/harness_review_flag.py を直すまで停止できません (fail closed)。"
            ),
        }

    harness_files = _get_changed_harness_files(session_id)
    if not harness_files:
        return None

    counter_file = _session_scoped(HARNESS_GATE_COUNTER_FILE, session_id)
    state_key = None
    try:
        flag = _flag_lib.flag_path(_flag_lib.get_changed_harness_files())
        if os.path.exists(flag):
            pathlib.Path(counter_file).unlink(missing_ok=True)
            return None
        state_key = os.path.basename(flag)
    except (RuntimeError, OSError) as exc:
        print(f"[Harness Review Gate] {exc}", file=sys.stderr)

    progress = ""
    last_block_note = ""
    if state_key is not None:
        blocks = _harness_gate_block_count(counter_file, state_key)
        if blocks >= MAX_HARNESS_GATE_BLOCKS:
            print(
                "[Harness Review Gate] 同じ内容のハーネス変更に対して "
                f"{blocks} 回 block しました。未レビューのまま停止を許可します "
                "(PASS のフラグは書いていません)。",
                file=sys.stderr,
            )
            return None
        try:
            _set_harness_gate_block_count(counter_file, state_key, blocks + 1)
        except OSError as exc:
            print(
                f"[Harness Review Gate] block の回数を記録できません: {exc}",
                file=sys.stderr,
            )
        progress = f" ({blocks + 1}/{MAX_HARNESS_GATE_BLOCKS})"
        if blocks + 1 >= MAX_HARNESS_GATE_BLOCKS:
            last_block_note = (
                "\nこの内容での block はこれが最後です。次の停止は未レビューのまま"
                "通ります。PASS を取れていないなら、未レビューであることと理由を"
                "この返答でユーザーに報告してください。"
            )

    flist = "\n".join(f"  - {f}" for f in harness_files[:10])
    extra = ""
    if len(harness_files) > 10:
        extra = f"\n  ...他 {len(harness_files) - 10} 件"
    return {
        "decision": "block",
        "reason": (
            "[Harness Review Gate] "
            f"ハーネスファイルが変更されています{progress}:\n"
            f"{flist}{extra}\n\n"
            "`/review` を実行して PASS を取得してください。\n"
            "ハーネス変更は mandatory review の対象です。\n"
            "レビューアーを実行できないなど、自分では PASS にできない理由があるときは、"
            "同じ返答を繰り返さず、その理由を 1 回だけユーザーに報告してください。"
            f"{last_block_note}"
        ),
    }


# Test file naming conventions per language
_TEST_FILE_MAPPINGS = {
    ".ts": [".test.ts", ".spec.ts"],
    ".tsx": [".test.tsx", ".spec.tsx"],
    ".js": [".test.js", ".spec.js"],
    ".jsx": [".test.jsx", ".spec.jsx"],
    ".go": ["_test.go"],
    ".py": ["test_{name}.py", "{name}_test.py"],
    ".rs": [],  # Rust uses inline #[cfg(test)]
}


def _try_selective_tests() -> tuple[bool, str, str] | None:
    """Try running only tests related to changed files (fast feedback).

    Returns (success, output, cmd) or None if selective tests aren't available.
    """
    try:
        # Import test_selector from sibling lib/ directory
        lib_dir = os.path.join(os.path.dirname(__file__), "..", "lib")
        if lib_dir not in sys.path:
            sys.path.insert(0, lib_dir)
        from test_selector import select_tests

        selective_cmd, _full_cmd = select_tests(project_root=os.getcwd())
        if selective_cmd is None:
            return None

        print(
            f"[Completion Gate] 選択的テスト実行: {selective_cmd}",
            file=sys.stderr,
        )
        success, output = _run_tests(selective_cmd)
        return (success, output, selective_cmd)
    except ImportError:
        print("[Completion Gate] test_selector not available", file=sys.stderr)
        return None
    except Exception as exc:
        print(f"[Completion Gate] selective test error: {exc}", file=sys.stderr)
        return None


def _generate_handback_report() -> str:
    """Generate a structured handback report for graduated completion.

    Collects: completed tasks, failed tests, and recommended actions.
    """
    parts = [
        "[Graduated Completion] ハンドバックレポート",
        "",
        "## Status: Partial",
        "",
    ]

    # Collect recent test failure info
    test_cmd = _detect_test_command()
    if test_cmd:
        success, output = _run_tests(test_cmd)
        if not success:
            parts.extend(
                [
                    "### 失敗テスト",
                    f"コマンド: `{test_cmd}`",
                    "```",
                    output,
                    "```",
                    "",
                ]
            )
        else:
            parts.extend(["### テスト: 全通過", ""])

    # Collect changed files as "completed work"
    try:
        result = subprocess.run(
            ["git", "diff", "--stat", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.getcwd(),
        )
        if result.returncode == 0 and result.stdout.strip():
            parts.extend(
                [
                    "### 未コミットの変更ファイル",
                    "```",
                    result.stdout.strip(),
                    "```",
                    "",
                ]
            )
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(f"[Completion Gate] git diff failed: {exc}", file=sys.stderr)

    parts.extend(
        [
            "### 推奨アクション",
            "1. 失敗テストを確認し、手動で修正を検討してください",
            "2. working tree に未コミットの変更が残っています。"
            "必要に応じて commit してください",
            "3. PR を作成する場合は `[WIP]` を title に付加してください",
        ]
    )

    return "\n".join(parts)


def _check_test_coverage_for_changes() -> str | None:
    """Check if changed source files have corresponding test files (advisory)."""
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "diff", "--name-only", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.getcwd(),
        )
        if result.returncode != 0:
            return None
        changed = [f.strip() for f in result.stdout.strip().split("\n") if f.strip()]
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(
            f"[completion-gate] test coverage check git diff failed: {exc}",
            file=sys.stderr,
        )
        return None

    if not changed:
        return None

    uncovered: list[str] = []
    cwd = os.getcwd()

    for filepath in changed:
        base, ext = os.path.splitext(filepath)
        name = os.path.basename(base)

        # Skip test files, configs, docs themselves
        if any(
            filepath.endswith(s)
            for s in (
                "_test.go",
                ".test.ts",
                ".test.tsx",
                ".test.js",
                ".test.jsx",
                ".spec.ts",
                ".spec.tsx",
                ".spec.js",
                ".spec.jsx",
            )
        ) or name.startswith("test_"):
            continue
        if ext in (".md", ".json", ".yaml", ".yml", ".toml", ".lock", ".css", ".html"):
            continue

        suffixes = _TEST_FILE_MAPPINGS.get(ext)
        if suffixes is None:
            continue

        # Check if any test file exists
        has_test = False
        dirpath = os.path.dirname(filepath)

        for suffix in suffixes:
            if "{name}" in suffix:
                test_name = suffix.replace("{name}", name)
            else:
                test_name = name + suffix

            # Check same directory
            if os.path.exists(os.path.join(cwd, dirpath, test_name)):
                has_test = True
                break

            # Check __tests__ subdirectory
            tests_dir = os.path.join(cwd, dirpath, "__tests__")
            if os.path.exists(os.path.join(tests_dir, test_name)):
                has_test = True
                break

        if not has_test:
            uncovered.append(filepath)

    if not uncovered:
        return None

    files_str = ", ".join(f"`{f}`" for f in uncovered[:5])
    extra = f" 他{len(uncovered) - 5}件" if len(uncovered) > 5 else ""
    return (
        f"[Test Coverage] テストファイルが見つからない変更: {files_str}{extra}。"
        "対応するテストの追加を検討してください。"
    )


# --- Comprehension Check: Design Rationale for M/L changes ---
# Ref: Addy Osmani "Comprehension Debt" + comprehension-debt-policy.md
_CHANGE_SIZE_M = 30  # lines changed threshold for M-size
_RATIONALE_KEYWORDS = {
    "what": ["解決", "目的", "what", "solve", "address", "purpose"],
    "why": [
        "なぜ",
        "アプローチ",
        "選んだ",
        "理由",
        "why",
        "approach",
        "chose",
        "because",
        "代替",
    ],
    "risk": ["リスク", "壊れ", "影響", "risk", "break", "impact", "mitigation"],
}


def _estimate_change_size() -> int:
    """Estimate lines changed from git diff --stat."""
    try:
        result = subprocess.run(
            ["git", "diff", "--stat", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.getcwd(),
        )
        if result.returncode != 0 or not result.stdout.strip():
            return 0
        # Last line: " N files changed, X insertions(+), Y deletions(-)"
        import re

        m = re.search(r"(\d+) insertion", result.stdout)
        ins = int(m.group(1)) if m else 0
        m = re.search(r"(\d+) deletion", result.stdout)
        dels = int(m.group(1)) if m else 0
        return ins + dels
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(f"[Comprehension Check] git diff error: {exc}", file=sys.stderr)
        return 0


def _find_rationale_text() -> str:
    """Collect text from active plan and recent commit message."""
    parts: list[str] = []
    # Check active plans
    import glob as _glob

    for plan_dir in PLAN_DIRS:
        if not os.path.isdir(plan_dir):
            continue
        for plan_file in _glob.glob(os.path.join(plan_dir, "*.md")):
            try:
                with open(plan_file) as f:
                    parts.append(f.read()[:2000])
            except OSError as exc:
                print(f"[Comprehension Check] plan read error: {exc}", file=sys.stderr)
    # Check latest commit message
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--pretty=%B"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=os.getcwd(),
        )
        if result.returncode == 0:
            parts.append(result.stdout)
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(f"[Comprehension Check] git log error: {exc}", file=sys.stderr)
    return "\n".join(parts).lower()


def _check_design_rationale() -> str | None:
    """Check if M/L changes have Design Rationale (What/Why/Risk).

    Advisory only — returns a message if rationale is missing, else None.
    """
    change_size = _estimate_change_size()
    if change_size < _CHANGE_SIZE_M:
        return None  # S-size: exempt

    text = _find_rationale_text()
    if not text:
        return (
            f"[Comprehension Check] {change_size}行の変更がありますが、"
            "Design Rationale（What/Why/Risk）が Plan にもコミットにも見つかりません。"
            "理解負債を防ぐため、変更意図を記録してください。"
        )

    missing: list[str] = []
    for dimension, keywords in _RATIONALE_KEYWORDS.items():
        if not any(kw in text for kw in keywords):
            missing.append(dimension)

    if not missing:
        return None

    labels = {
        "what": "What(何を解決)",
        "why": "Why(なぜこのアプローチ)",
        "risk": "Risk(何が壊れうるか)",
    }
    missing_str = ", ".join(labels[d] for d in missing)
    return (
        f"[Comprehension Check] {change_size}行の変更で "
        f"Design Rationale の {missing_str} が不十分です。"
        "Plan またはコミットメッセージに記録を推奨します。"
    )


def _check_progress_log() -> str | None:
    """Check if progress.log was updated during this session.

    Advisory only — returns a message if stale, else None.
    """
    cwd = os.getcwd()
    progress_log = os.path.join(cwd, "progress.log")
    feature_list = os.path.join(cwd, "feature_list.json")

    # Only check if feature_list.json or progress.log exists
    if not os.path.exists(feature_list) and not os.path.exists(progress_log):
        return None

    if not os.path.exists(progress_log):
        return (
            "[Progress Log] feature_list.json が存在しますが "
            "progress.log がありません。"
            "/checkpoint で進捗を記録してください。"
        )

    # Check if progress.log was updated in the last hour
    try:
        mtime = os.path.getmtime(progress_log)
        age_hours = (time.time() - mtime) / 3600
        if age_hours > 1:
            return (
                "[Progress Log] progress.log が "
                f"{age_hours:.1f}時間前から更新されていません。"
                "/checkpoint で進捗を記録してください。"
            )
    except OSError as exc:
        print(
            f"[Completion Gate] progress.log stat error: {exc}",
            file=sys.stderr,
        )

    return None


def _check_session_focus() -> str | None:
    """Warn if multiple features were completed in one session.

    Compares current feature_list.json passes state against
    the session-start snapshot saved by session-load.js.
    Advisory only.
    """
    cwd = os.getcwd()
    feature_path = os.path.join(cwd, "feature_list.json")
    if not os.path.exists(feature_path):
        return None

    snapshot_path = os.path.join(
        os.environ.get(
            "CLAUDE_SESSION_STATE_DIR",
            os.path.join(
                os.environ.get("HOME", ""),
                ".claude",
                "session-state",
            ),
        ),
        "feature-passes-snapshot.json",
    )

    try:
        with open(snapshot_path) as f:
            snapshot = json.load(f)
        with open(feature_path) as f:
            current = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    old_passes = snapshot.get("passes", {})
    newly_passed = []
    for feat in current.get("features", []):
        fid = feat.get("id", "")
        if feat.get("passes") and not old_passes.get(fid, False):
            newly_passed.append(fid)

    if len(newly_passed) >= 2:
        ids = ", ".join(newly_passed)
        return (
            f"[Session Focus] このセッションで {len(newly_passed)} "
            f"機能が完了しました ({ids})。"
            "1セッション1機能を推奨します。"
        )

    return None


_FRONTEND_EXTENSIONS = {".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".less"}

# UI verification marker — set by webapp-testing / agent-browser hooks
_UI_VERIFIED_MARKER = os.path.join(
    os.environ.get(
        "CLAUDE_SESSION_STATE_DIR",
        os.path.join(os.environ.get("HOME", ""), ".claude", "session-state"),
    ),
    "ui-verified.marker",
)


def _check_ui_verification() -> str | None:
    """Check if frontend changes were verified via browser (advisory).

    Detects frontend file changes and checks if agent-browser
    was used during the session. If not, suggests UI self-verification.
    Ref: Neil Kakkar — "a change isn't done until the agent has verified the UI"
    """
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.getcwd(),
        )
        if result.returncode != 0:
            return None
        changed = [f.strip() for f in result.stdout.strip().split("\n") if f.strip()]
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(
            f"[completion-gate] UI verification git diff failed: {exc}",
            file=sys.stderr,
        )
        return None

    if not changed:
        return None

    frontend_changes = [
        f for f in changed if os.path.splitext(f)[1] in _FRONTEND_EXTENSIONS
    ]

    if not frontend_changes:
        return None

    # Check if UI was verified this session
    if os.path.exists(_UI_VERIFIED_MARKER):
        return None

    files_str = ", ".join(f"`{f}`" for f in frontend_changes[:3])
    extra = f" 他{len(frontend_changes) - 3}件" if len(frontend_changes) > 3 else ""
    return (
        f"[UI Verification] フロントエンド変更を検出: {files_str}{extra}。"
        "`/webapp-testing` (agent-browser CLI) でUI検証を推奨します。"
    )


def _check_knowledge_extraction() -> str | None:
    """Suggest /analyze-tacit-knowledge when session had significant activity.

    Inspired by 724-office compress_async pattern: auto-trigger knowledge
    extraction when session crosses activity threshold.
    Advisory only — does not block stop.
    """
    try:
        with open(EDIT_COUNTER_FILE) as f:
            counter = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    edit_count = counter.get("count", 0)
    if edit_count < 15:
        return None

    # Check if analyze-tacit-knowledge was already run this session
    marker = os.path.join(
        os.path.dirname(EDIT_COUNTER_FILE),
        "tacit-knowledge-ran.marker",
    )
    if os.path.exists(marker):
        return None

    return (
        f"[Knowledge Capture] このセッションで {edit_count} 回の編集がありました。"
        "`/analyze-tacit-knowledge` でセッションの知見を抽出することを推奨します。"
    )


def _check_clean_state() -> str | None:
    """Check if workspace is in a clean state (advisory).

    Warns about uncommitted changes at session end.
    """
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.getcwd(),
        )
        if result.returncode != 0:
            return None
        dirty = [ln for ln in result.stdout.strip().splitlines() if ln.strip()]
        if not dirty:
            return None

        count = len(dirty)
        return (
            f"[Clean State] {count} 件の未コミット変更があります。"
            "セッション終了前にコミットを推奨します。"
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(
            f"[Completion Gate] git status error: {exc}",
            file=sys.stderr,
        )
        return None


_CLAIM_GATE_MARKER_DIR = os.path.join(
    os.environ.get(
        "CLAUDE_SESSION_STATE_DIR",
        os.path.join(os.environ.get("HOME", ""), ".claude", "session-state"),
    ),
    "claim-gate",
)

_CLAIM_VERB_RE = re.compile(
    r"(?:書いた|書きました|書き出した|書き込んだ|作成した|作成しました"
    r"|生成した|生成しました|保存した|保存しました|作った|作りました"
    r"|出力した|出力しました|配置した|配置しました)"
    r"(?!い|たい|ら|り|ほうが|方が|べき|だけ|もの|そう)"
    r"|実在(?:を)?確認|確認済み|ls\s*で.*確認|stat\s*で.*確認"
    r"|\bwrote\b|\bcreated\b|\bsaved\b|\bgenerated the file\b|\bverified\b.*\bfile\b",
    re.IGNORECASE,
)

_ABSENCE_RE = re.compile(
    r"存在しない|存在せず|見つから|不在|なかった|ありません|消えて|削除"
    r"|does not exist|doesn'?t exist|not found|no such|absent|missing"
    r"|never (?:written|created)",
    re.IGNORECASE,
)

_SHELL_CMD_TOKENS = frozenset(
    {
        "ls",
        "cat",
        "stat",
        "grep",
        "rg",
        "ag",
        "fd",
        "head",
        "tail",
        "sed",
        "awk",
        "find",
        "cp",
        "mv",
        "rm",
        "echo",
        "touch",
        "mkdir",
        "chmod",
        "diff",
        "wc",
        "sort",
        "uniq",
        "jq",
        "bat",
        "less",
        "more",
        "tree",
        "open",
        "git",
        "python3",
        "node",
        "cd",
    }
)

_BACKTICK_PATH_RE = re.compile(r"`([^`\n]+)`")
_BARE_PATH_RE = re.compile(r"(?<![\w`:/~.])((?:/|~/|\.{1,2}/)[\w./\-]+\.\w{1,8})")
_TRANSCRIPT_TAIL_BYTES = 262144


def _normalize_claim_path(raw: str) -> str | None:
    """Normalize a mentioned path to an abspath; None if it is not path-like.

    Rejects backticked commands (`ls -la /x`, `stat <path>`), URLs, and
    placeholders — these share the path surface but are not file claims.
    """
    p = raw.strip().strip("'\"() 　")
    if "/" not in p or not p:
        return None
    if "://" in p or "<" in p or ">" in p:
        return None
    if re.search(r"\s", p):
        first = p.split()[0].lstrip("$")
        if " -" in p or first in _SHELL_CMD_TOKENS:
            return None
    expanded = os.path.expanduser(p)
    if not os.path.isabs(expanded):
        expanded = os.path.join(os.getcwd(), expanded)
    return os.path.normpath(expanded)


def _parse_transcript_for_claims(transcript_path: str) -> tuple[set[str], str]:
    """Return (paths written via Write tool_use, text of the last assistant turn).

    Only the final assistant turn's text is kept — that is where a wrap-up
    completion claim lives — which bounds false positives from earlier mentions.
    """
    try:
        with open(transcript_path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - _TRANSCRIPT_TAIL_BYTES))
            blob = fh.read()
    except OSError:
        return set(), ""

    lines = blob.decode("utf-8", errors="replace").split("\n")
    if size > _TRANSCRIPT_TAIL_BYTES and lines:
        lines = lines[1:]

    written: set[str] = set()
    last_assistant = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = entry.get("message")
        if not isinstance(msg, dict) or msg.get("role") != "assistant":
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        texts: list[str] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "tool_use" and block.get("name") in ("Write", "NotebookEdit"):
                fp = (block.get("input") or {}).get("file_path")
                norm = _normalize_claim_path(fp) if isinstance(fp, str) else None
                if norm:
                    written.add(norm)
            elif btype == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
        if texts:
            last_assistant = "\n".join(texts)
    return written, last_assistant


def _find_unbacked_claimed_paths(text: str, written: set[str]) -> list[str]:
    """Paths claimed (near a claim verb) but absent on disk AND never written.

    Bare (non-backticked) paths are matched only when they carry an extension
    (see _BARE_PATH_RE); extensionless paths like /tmp/output are intentionally
    not flagged here. Backticked mentions still cover those.
    """
    paras = re.split(r"\n\s*\n", text)
    has_verb = [bool(_CLAIM_VERB_RE.search(p)) for p in paras]
    has_absence = [bool(_ABSENCE_RE.search(p)) for p in paras]

    flagged: list[str] = []
    seen: set[str] = set()
    for i, para in enumerate(paras):
        near_claim = (
            has_verb[i]
            or (i > 0 and has_verb[i - 1])
            or (i + 1 < len(paras) and has_verb[i + 1])
        )
        if not near_claim:
            continue
        near_absence = (
            has_absence[i]
            or (i > 0 and has_absence[i - 1])
            or (i + 1 < len(paras) and has_absence[i + 1])
        )
        if near_absence:
            continue
        candidates = [m.group(1) for m in _BACKTICK_PATH_RE.finditer(para)]
        candidates += [m.group(1) for m in _BARE_PATH_RE.finditer(para)]
        for raw in candidates:
            norm = _normalize_claim_path(raw)
            if not norm or norm in seen:
                continue
            if os.path.exists(norm) or norm in written:
                continue
            seen.add(norm)
            flagged.append(norm)
    return flagged


def _check_fabricated_claims(data: dict) -> dict | None:
    """Block stop once if the final message claims file writes that never happened."""
    transcript_path = data.get("transcript_path") if isinstance(data, dict) else None
    if not transcript_path or not os.path.isfile(transcript_path):
        return None

    written, last_text = _parse_transcript_for_claims(transcript_path)
    if not last_text or not _CLAIM_VERB_RE.search(last_text):
        return None

    missing = _find_unbacked_claimed_paths(last_text, written)
    if not missing:
        return None

    shown = "\n".join(f"  - {p}" for p in missing[:8])
    extra = f"\n  ...他 {len(missing) - 8} 件" if len(missing) > 8 else ""
    body = (
        "[Claim Verification Gate] 完了主張がツール実行と一致しません。\n"
        "最終メッセージで「書いた / 作成した / 確認済み」と述べているパスのうち、"
        "ディスクに存在せず Write も実行されていないものがあります:\n"
        f"{shown}{extra}\n\n"
    )

    session_id = os.path.basename(str(data.get("session_id", "nosid"))) or "nosid"
    marker = os.path.join(_CLAIM_GATE_MARKER_DIR, f"blocked-{session_id}")
    if os.path.exists(marker):
        return None

    try:
        os.makedirs(_CLAIM_GATE_MARKER_DIR, exist_ok=True)
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write("1")
    except OSError as exc:
        print(f"[completion-gate] claim marker write failed: {exc}", file=sys.stderr)
        return None

    return {
        "decision": "block",
        "reason": body
        + (
            "対応: (1) 実際に Write で作成する、または "
            "(2) `stat <path>` で不在を確認し主張を訂正してから停止する。\n"
            "ツール出力テキストの成功表示・exit code を証拠にしないこと。"
        ),
    }


def main() -> None:
    if os.environ.get("CLAUDE_SKIP_TEST_GATE") == "1":
        return

    hook_data: dict = {}
    if not sys.stdin.isatty():
        try:
            hook_data = json.load(sys.stdin)
        except (json.JSONDecodeError, EOFError, ValueError):
            hook_data = {}
    if not isinstance(hook_data, dict):
        hook_data = {}
    raw_session_id = hook_data.get("session_id")
    session_id = raw_session_id if isinstance(raw_session_id, str) else ""
    global SNAPSHOT_FILE, RALPH_COUNTER_FILE, COUNTER_FILE
    SNAPSHOT_FILE = _session_scoped(SNAPSHOT_FILE, session_id)
    RALPH_COUNTER_FILE = _session_scoped(RALPH_COUNTER_FILE, session_id)
    COUNTER_FILE = _session_scoped(COUNTER_FILE, session_id)
    if hook_data:
        claim_result = _check_fabricated_claims(hook_data)
        if claim_result is not None:
            json.dump(claim_result, sys.stdout)
            return

    retries = _get_retry_count()

    try:
        incomplete = _find_incomplete_plan()
    except (OSError, UnicodeError):
        incomplete = None

    if not incomplete:
        _reset_ralph()

    # Safety valve: if we've hit max retries, allow stop (or handback)
    if retries >= MAX_RETRIES and not incomplete:
        harness_block = _check_harness_review_gate(session_id)
        if harness_block:
            json.dump(harness_block, sys.stdout)
            return
        _reset_retries()
        if COMPLETION_MODE == "graduated":
            report = _generate_handback_report()
            print(
                "[Completion Gate] リトライ上限到達 — graduated mode: "
                "ハンドバックレポートを生成します。",
                file=sys.stderr,
            )
            json.dump({"systemMessage": report}, sys.stdout)
        else:
            print(
                "[Completion Gate] リトライ上限"
                f"({MAX_RETRIES}回)に到達。停止を許可します。",
                file=sys.stderr,
            )
        return

    # --- Ralph Loop: check for incomplete active plans ---
    if incomplete:
        plan_name, pending, success_criteria = incomplete
        ralph_iteration = _get_ralph_count() + 1

        if ralph_iteration > MAX_RALPH_ITERATIONS:
            harness_block = _check_harness_review_gate(session_id)
            if harness_block:
                json.dump(harness_block, sys.stdout)
                return
            _reset_ralph()
            _reset_retries()
            print(
                "[Completion Gate] [Ralph Loop] max iterations "
                f"({MAX_RALPH_ITERATIONS}) 到達。停止を許可。",
                file=sys.stderr,
            )
            if COMPLETION_MODE == "graduated":
                json.dump({"systemMessage": _generate_handback_report()}, sys.stdout)
            return

        shown = pending[:5]
        remaining_count = len(pending) - len(shown)

        ctx_parts = [
            f"[Ralph Loop] アクティブプラン '{plan_name}' に未完了ステップがあります "
            f"(iteration {ralph_iteration}/{MAX_RALPH_ITERATIONS}):",
            "",
        ]
        ctx_parts.extend(
            _format_criteria_lines(plan_name, success_criteria, COMPLETION_PROMISE)
        )
        ctx_parts.extend(shown)
        if remaining_count > 0:
            ctx_parts.append(f"  ...他 {remaining_count} 件")
        ctx_parts.extend(
            [
                "",
                "タスクを続行してください。user の入力なしには進められない項目は、"
                "その行末に `(blocked: 何が塞いでいるか)` を書いてから、"
                "それに依存しない項目を進めてください。完了不要なら、"
                "プランを completed/ に移動してから停止してください。",
            ]
        )

        _set_ralph_count(ralph_iteration)
        _reset_retries()
        json.dump(
            {"decision": "block", "reason": "\n".join(ctx_parts)},
            sys.stdout,
        )
        return

    # --- Harness Review Gate (mandatory) ---
    harness_block = _check_harness_review_gate(session_id)
    if harness_block:
        json.dump(harness_block, sys.stdout)
        return

    # --- Test gate ---
    test_cmd = _detect_test_command()
    if not test_cmd:
        _reset_retries()
        # Advisory: suggest review if many edits (no tests to run)
        advisories_notests: list[str] = []
        layer0_msg = _check_layer0_verification()
        if layer0_msg:
            advisories_notests.append(layer0_msg)
        review_msg = _check_review_gate()
        if review_msg:
            advisories_notests.append(review_msg)
        rationale_msg = _check_design_rationale()
        if rationale_msg:
            advisories_notests.append(rationale_msg)
        progress_msg = _check_progress_log()
        if progress_msg:
            advisories_notests.append(progress_msg)
        clean_msg = _check_clean_state()
        if clean_msg:
            advisories_notests.append(clean_msg)
        focus_msg = _check_session_focus()
        if focus_msg:
            advisories_notests.append(focus_msg)
        knowledge_msg = _check_knowledge_extraction()
        if knowledge_msg:
            advisories_notests.append(knowledge_msg)
        ui_msg = _check_ui_verification()
        if ui_msg:
            advisories_notests.append(ui_msg)
        if advisories_notests:
            json.dump({"systemMessage": "\n".join(advisories_notests)}, sys.stdout)
        return

    fingerprint = _worktree_fingerprint()
    tests_skipped = _tests_already_passed(test_cmd, fingerprint)
    if tests_skipped:
        print(
            "[Completion Gate] 前回テスト通過時から作業ツリーに変更なし — テストを省略",
            file=sys.stderr,
        )

    # Step 1: Try selective tests first (fast feedback)
    selective = None if tests_skipped else _try_selective_tests()
    if selective is not None:
        sel_success, sel_output, sel_cmd = selective
        if not sel_success:
            # Selective tests failed — skip full suite, report immediately
            _set_retry_count(retries + 1)
            remaining = MAX_RETRIES - retries - 1
            _sel_category, _sel_hint = _classify_test_failure(sel_output)
            ctx_lines = [
                f"[Completion Gate] 関連テストが失敗: `{sel_cmd}`",
                f"リトライ残り: {remaining}回",
                f"分類: {_sel_category} — {_sel_hint}",
                "",
                "```",
                sel_output,
                "```",
                "",
                "FIX: 関連テストを通過させてから完了してください。",
            ]
            json.dump(
                {"decision": "block", "reason": "\n".join(ctx_lines)},
                sys.stdout,
            )
            return
        print(
            f"[Completion Gate] 関連テスト通過 ({sel_cmd})",
            file=sys.stderr,
        )

    # Step 2: Run full test suite
    success, output = (True, "") if tests_skipped else _run_tests(test_cmd)

    if success:
        _reset_retries()
        if not tests_skipped:
            _record_tests_passed(test_cmd, fingerprint)
            print(f"[Completion Gate] テスト通過 ({test_cmd})", file=sys.stderr)
        # Advisory messages (non-blocking)
        advisories: list[str] = []
        # Layer 0 チェックはスキップ — このブランチは直前にテスト実行・成功済み
        review_msg = _check_review_gate()
        if review_msg:
            advisories.append(review_msg)
        coverage_msg = _check_test_coverage_for_changes()
        if coverage_msg:
            advisories.append(coverage_msg)
        rationale_msg = _check_design_rationale()
        if rationale_msg:
            advisories.append(rationale_msg)
        progress_msg = _check_progress_log()
        if progress_msg:
            advisories.append(progress_msg)
        clean_msg = _check_clean_state()
        if clean_msg:
            advisories.append(clean_msg)
        focus_msg = _check_session_focus()
        if focus_msg:
            advisories.append(focus_msg)
        knowledge_msg = _check_knowledge_extraction()
        if knowledge_msg:
            advisories.append(knowledge_msg)
        ui_msg = _check_ui_verification()
        if ui_msg:
            advisories.append(ui_msg)
        if advisories:
            json.dump({"systemMessage": "\n".join(advisories)}, sys.stdout)
        return

    # Tests failed — increment retry counter and report
    _set_retry_count(retries + 1)
    remaining = MAX_RETRIES - retries - 1
    _category, _hint = _classify_test_failure(output)

    ctx_lines = [
        f"[Completion Gate] テストが失敗しています: `{test_cmd}`",
        f"リトライ残り: {remaining}回 (上限到達で自動停止許可)",
        f"分類: {_category} — {_hint}",
        "",
        "```",
        output,
        "```",
        "",
        "FIX: テストを通過させてから完了してください。",
    ]

    json.dump(
        {"decision": "block", "reason": "\n".join(ctx_lines)},
        sys.stdout,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[completion-gate] error: {e}", file=sys.stderr)
