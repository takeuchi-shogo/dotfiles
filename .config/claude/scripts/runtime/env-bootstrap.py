#!/usr/bin/env python3
"""Environment bootstrap — inject system snapshot at session start.

Triggered by: hooks.SessionStart
Input: stdin passthrough
Output: stdout with [Environment Snapshot] block (additionalContext)

Meta-Harness (Lee+ 2026): TerminalBench-2 best harness's core was
"environment bootstrap" — a system snapshot before the agent loop starts.
Eliminates 3-5 exploratory turns.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Leading version-like token, e.g. "v25.9.0" -> "25.9.0", "java 14 2020" -> "14".
# `{0,2}` covers single-integer versions (Java 14) and full semver alike.
_VERSION_TOKEN_RE = re.compile(r"\d+(?:\.\d+){0,2}")


def _run(cmd: list[str], timeout: int = 5) -> str | None:
    """Run a command and return stdout.

    "" = not installed / no output (stable).
    None = transient failure (timeout, OS error).
    """
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return result.stdout.strip()
    except FileNotFoundError:
        return ""
    except (subprocess.TimeoutExpired, OSError):
        return None


def _short_version(raw: str) -> str:
    """Extract the leading semver-like token; fall back to the first line."""
    first_line = raw.split("\n", 1)[0]
    m = _VERSION_TOKEN_RE.search(first_line)
    return m.group(0) if m else first_line


def _detect_runtimes() -> tuple[dict[str, str], bool]:
    """Detect available language runtimes and their versions in parallel.

    Returns (runtimes, complete). complete = 一時的な失敗 (_run が None) が無い。
    """
    checks = [
        ("node", ["node", "--version"]),
        ("python", ["python3", "--version"]),
        ("go", ["go", "version"]),
        ("rustc", ["rustc", "--version"]),
        ("ruby", ["ruby", "--version"]),
        ("java", ["java", "--version"]),
    ]
    available = [(name, cmd) for name, cmd in checks if shutil.which(cmd[0])]
    if not available:
        return {}, True
    runtimes: dict[str, str] = {}
    timed_out = False
    with ThreadPoolExecutor(max_workers=len(available)) as ex:
        futures = {name: ex.submit(_run, cmd) for name, cmd in available}
        for name, fut in futures.items():
            raw = fut.result()
            if raw is None:
                timed_out = True
            elif raw:
                runtimes[name] = _short_version(raw)
    return runtimes, not timed_out


def _detect_package_managers() -> list[str]:
    """Detect available package managers."""
    managers = []
    for pm in ("npm", "pnpm", "yarn", "pip", "cargo", "go", "brew", "apt"):
        if shutil.which(pm):
            managers.append(pm)
    return managers


def _detect_project_markers(cwd: str) -> list[str]:
    """Detect project type markers in current directory."""
    markers = []
    marker_files = [
        "package.json",
        "go.mod",
        "Cargo.toml",
        "pyproject.toml",
        "requirements.txt",
        "Gemfile",
        "pom.xml",
        "build.gradle",
        "Makefile",
        "Taskfile.yml",
        "docker-compose.yml",
        "Dockerfile",
        ".github/workflows",
        "CLAUDE.md",
    ]
    for m in marker_files:
        if (Path(cwd) / m).exists():
            markers.append(m)
    return markers


TOOLCHAIN_CACHE = (
    Path(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"))
    / "claude"
    / "env-bootstrap.json"
)
TOOLCHAIN_CACHE_TTL_SEC = 24 * 3600
_VERSION_FILES = (
    ".mise.toml",
    "mise.toml",
    ".tool-versions",
    ".node-version",
    ".nvmrc",
    ".python-version",
    ".ruby-version",
    ".go-version",
    "rust-toolchain.toml",
    "rust-toolchain",
)
_GLOBAL_VERSION_FILES = (
    "~/.config/mise/config.toml",
    "~/.tool-versions",
)


_KEY_BINARIES = (
    "node",
    "python3",
    "go",
    "rustc",
    "ruby",
    "java",
    "npm",
    "pnpm",
    "yarn",
    "pip",
    "cargo",
    "brew",
    "apt",
)


def _toolchain_cache_key(cwd: str) -> str:
    """版を左右する入力 (cwd・各バイナリの解決先・版指定ファイル) のハッシュ。

    PATH 文字列そのものは使わない。ペインごとに無関係な dir が混ざる環境
    (Orca の shim dir など) でキャッシュが毎回外れるため。
    """
    parts = [cwd]
    for name in _KEY_BINARIES:
        found = shutil.which(name)
        parts.append(f"{name}={found and os.path.realpath(found)}")
    candidates = [os.path.expanduser(p) for p in _GLOBAL_VERSION_FILES]
    d = Path(cwd)
    for parent in (d, *d.parents):
        candidates.extend(str(parent / name) for name in _VERSION_FILES)
    for path in candidates:
        try:
            parts.append(f"{path}:{os.stat(path).st_mtime_ns}")
        except FileNotFoundError:
            continue
        except OSError as exc:
            parts.append(f"{path}:{type(exc).__name__}")
    raw = "\0".join(parts).encode(errors="surrogateescape")
    return hashlib.sha256(raw).hexdigest()[:16]


def _valid_entry(entry: object, now: float) -> bool:
    if not isinstance(entry, dict):
        return False
    rt, pms, ts = entry.get("runtimes"), entry.get("package_managers"), entry.get("ts")
    return (
        isinstance(ts, (int, float))
        and 0 <= now - ts < TOOLCHAIN_CACHE_TTL_SEC
        and isinstance(rt, dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in rt.items())
        and isinstance(pms, list)
        and all(isinstance(p, str) for p in pms)
    )


def _load_toolchain_cache() -> dict[str, object]:
    try:
        data = json.loads(TOOLCHAIN_CACHE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        print(f"[env-bootstrap] cache unreadable, re-detecting: {exc}", file=sys.stderr)
        return {}
    return data if isinstance(data, dict) else {}


def _save_toolchain_cache(entries: dict[str, object]) -> None:
    tmp = TOOLCHAIN_CACHE.with_name(f"{TOOLCHAIN_CACHE.name}.{os.getpid()}.tmp")
    try:
        TOOLCHAIN_CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(entries), encoding="utf-8")
        os.replace(tmp, TOOLCHAIN_CACHE)
    except OSError as exc:
        print(f"[env-bootstrap] cache write failed: {exc}", file=sys.stderr)
    finally:
        tmp.unlink(missing_ok=True)


def _detect_toolchain(cwd: str) -> tuple[dict[str, str], list[str]]:
    """Runtimes / package managers を、版の解決に効く入力ごとに 24h キャッシュする。

    Why: 毎セッション 6 本の `--version` を exec しており、Defender の exec 検査で
    cold 時 5s 超かかっていた。キーに cwd・PATH・バージョン指定ファイルを含めるので
    プロジェクト間で版が混ざらない。タイムアウト等の一時的な失敗を含む結果は保存しない
    (欠けた版を 24h 固定しないため)。未インストール・非ゼロ終了は安定状態として保存。
    """
    now = time.time()
    key = _toolchain_cache_key(cwd)
    entries = _load_toolchain_cache()
    entry = entries.get(key)
    if _valid_entry(entry, now):
        return entry["runtimes"], entry["package_managers"]
    runtimes, complete = _detect_runtimes()
    pms = _detect_package_managers()
    if complete:
        fresh = {k: v for k, v in entries.items() if _valid_entry(v, now)}
        fresh[key] = {"ts": now, "runtimes": runtimes, "package_managers": pms}
        _save_toolchain_cache(fresh)
    return runtimes, pms


def build_snapshot() -> str:
    """Build the environment snapshot string."""
    cwd = os.getcwd()
    lines = ["[Environment Snapshot]"]

    # OS
    u = os.uname()
    lines.append(f"OS: {u.sysname} {u.release}")

    runtimes, pms = _detect_toolchain(cwd)
    if runtimes:
        rt_str = ", ".join(f"{k}: {v}" for k, v in runtimes.items())
        lines.append(f"Runtimes: {rt_str}")

    # Package managers
    if pms:
        lines.append(f"Package managers: {', '.join(pms)}")

    # Project markers
    markers = _detect_project_markers(cwd)
    if markers:
        lines.append(f"Project markers: {', '.join(markers)}")

    lines.append("[/Environment Snapshot]")
    return "\n".join(lines)


def main() -> None:
    data = sys.stdin.read()
    try:
        snapshot = build_snapshot()
        sys.stdout.write(snapshot + "\n")
    except Exception:
        # Silent failure — don't block session start
        pass
    sys.stdout.write(data)


if __name__ == "__main__":
    main()
