#!/usr/bin/env python3
"""skill / command / plugin の利用実績を集計し、退役候補を決定的に分類する。

利用記録は 2 系統あり、片方だけでは取りこぼす:
- skill-executions.jsonl: Skill ツール経由の起動
  (policy/skill-tracker.py → learner/session-learner.py)
- ~/.claude/history.jsonl: ユーザーが打った `/name`
  (Skill ツールを通らないので上には残らない)

分類 (tier):
- delete: 一度も使われず、追加から GRACE_DAYS 以上経ち、
          常時ロードされる指示や配線 (PIN_GLOBS) から参照されていない
- review: 人の判断が要る。未使用だが pinned、または STALE_DAYS 以上使われていない
- young:  未使用だが追加から GRACE_DAYS 未満 (harness-stability の 30 日評価)
- keep:   それ以外

どちらかのログが無い・空、または 1 行でも読めない行がある場合は exit 2
(欠けた記録の skill が 0 回に見えて delete に倒れるため)。

usage: skill_usage.py [--json] [--repo DIR] [--history FILE] [--executions FILE]
                      [--today YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

GRACE_DAYS = 30
STALE_DAYS = 90
# ここから参照される名前を消すと、常時ロードの指示や実行時の配線が壊れる
PIN_GLOBS = [
    "CLAUDE.md",
    "AGENTS.md",
    "Taskfile.yml",
    ".config/claude/CLAUDE.md",
    ".config/claude/settings.json",
    ".config/claude/rules/**/*.md",
    ".config/claude/agents/*.md",
    ".config/claude/commands/*.md",
    ".config/claude/skills/*/SKILL.md",
    ".config/claude/references/design-skill-routing.md",
    ".config/claude/scripts/**/*.py",
    ".config/claude/scripts/**/*.sh",
]

HOME = Path.home()


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str  # skill | command | plugin
    uses: int
    uses_30d: int
    last_used: str  # YYYY-MM-DD or ""
    added: str  # YYYY-MM-DD or ""
    pinned_by: list[str]
    tier: str


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def _valid_day(text: str) -> str:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return ""
    return text


def parse_execution(d: object) -> tuple[str, str] | None:
    """skill-executions.jsonl の 1 行 → (skill 名, 日)。不正なら None。"""
    if not isinstance(d, dict):
        return None
    name, ts = d.get("skill_name"), d.get("timestamp")
    if not isinstance(name, str) or not name or not isinstance(ts, str):
        return None
    day = _valid_day(ts[:10])
    return (name, day) if day else None


def parse_history(d: object) -> tuple[str, str] | None:
    """history.jsonl の 1 行 → (`/name` の name か "", 日)。不正なら None。"""
    if not isinstance(d, dict):
        return None
    text, ts = d.get("display"), d.get("timestamp")
    if not isinstance(text, str) or isinstance(ts, bool):
        return None
    if not isinstance(ts, (int, float)):
        return None
    try:
        day = _day(ts / 1000)
    except (OverflowError, OSError, ValueError):
        return None
    m = re.match(r"\s*/([\w.:-]+)", text)
    return (m.group(1) if m else "", day)


def read_records(path: Path, parse) -> tuple[list[tuple[str, str]], int]:
    """(正しく読めたレコード, 読めなかった行数)。ファイルが無ければ ([], 0)。"""
    good: list[tuple[str, str]] = []
    bad = 0
    if not path.is_file():
        return good, bad
    for line in path.open(errors="replace"):
        try:
            rec = parse(json.loads(line))
        except (ValueError, RecursionError):
            rec = None
        if rec is None:
            bad += 1
        else:
            good.append(rec)
    return good, bad


def load_usage(executions: Path, history: Path) -> dict[str, list[str]]:
    """名前 → 利用日 (YYYY-MM-DD) のリスト。2 系統を合算する。"""
    usage: dict[str, list[str]] = {}
    for path, parse in ((executions, parse_execution), (history, parse_history)):
        for name, day in read_records(path, parse)[0]:
            if name:
                usage.setdefault(name, []).append(day)
    return usage


def git_added(repo: Path, rel: str) -> str:
    """git 管理下で最初に追加された日。未追跡なら ""。"""
    out = subprocess.run(
        ["git", "-C", str(repo), "log", "--diff-filter=A", "--format=%as", "--", rel],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return out[-1] if out else ""


def pin_sources(repo: Path) -> dict[str, str]:
    texts = {}
    for pattern in PIN_GLOBS:
        for p in repo.glob(pattern):
            if p.is_file():
                texts[str(p.relative_to(repo))] = p.read_text(errors="replace")
    return texts


def pinned_by(name: str, own_path: str, sources: dict[str, str]) -> list[str]:
    # 素の英単語 (careful 等) を参照と誤認すると、未使用でも永久に消せなくなる
    n = re.escape(name)
    forms = [
        rf"(?<![\w/-])/{n}",
        rf"skills/{n}",
        rf"commands/{n}",
        rf"`{n}`",
        rf'"{n}"',
        rf"(?m:^skills:[^\n]*?(?<![\w:-]){n})",
    ]
    if "-" in name:
        forms.append("(?i:" + re.escape(name.replace("-", " ")) + ")")
    pat = re.compile("(?:" + "|".join(forms) + r")(?![\w-])")
    return sorted(
        f
        for f, t in sources.items()
        if f != own_path and not f.startswith(own_path + "/") and pat.search(t)
    )


def _age(day: str, today: str) -> int:
    return (datetime.fromisoformat(today) - datetime.fromisoformat(day)).days


def _recent(days: list[str], today: str) -> int:
    return sum(1 for d in days if _age(d, today) < 30)


def classify(uses: int, last_used: str, added: str, pins: list[str], today: str) -> str:
    if uses == 0:
        if added and _age(added, today) < GRACE_DAYS:
            return "young"
        return "review" if pins else "delete"
    if _age(last_used, today) >= STALE_DAYS:
        return "review"
    return "keep"


def collect(repo: Path, usage: dict[str, list[str]], today: str) -> list[Entry]:
    claude = repo / ".config/claude"
    sources = pin_sources(repo)
    targets: list[tuple[str, str, str]] = []  # (name, kind, repo-relative path)
    for d in sorted((claude / "skills").iterdir()):
        if d.is_dir() and (d / "SKILL.md").exists():
            targets.append((d.name, "skill", str(d.relative_to(repo))))
    for f in sorted((claude / "commands").glob("*.md")):
        targets.append((f.stem, "command", str(f.relative_to(repo))))

    entries = []
    for name, kind, rel in targets:
        added = git_added(repo, rel)
        if not added:
            continue  # 未追跡 (例: アプリが同期する skills/synced) は管理対象外
        days = usage.get(name, [])
        pins = pinned_by(name, rel, sources)
        last = max(days, default="")
        entries.append(
            Entry(
                name,
                kind,
                len(days),
                _recent(days, today),
                last,
                added,
                pins,
                classify(len(days), last, added, pins, today),
            )
        )

    # プラグインは単位ごと (enabledPlugins) に、配下の skill/command の利用を合算する
    settings = json.loads((claude / "settings.json").read_text())
    for key, enabled in sorted(settings.get("enabledPlugins", {}).items()):
        if not enabled:
            continue
        plugin = key.split("@")[0]
        days = [d for n, ds in usage.items() if n.startswith(plugin + ":") for d in ds]
        last = max(days, default="")
        tier = (
            "keep"
            if last and classify(len(days), last, "", [], today) == "keep"
            else "review"
        )
        entries.append(
            Entry(plugin, "plugin", len(days), _recent(days, today), last, "", [], tier)
        )
    return entries


def render(entries: list[Entry]) -> str:
    lines = []
    for tier, title in [
        ("delete", "delete — 未使用・猶予切れ・未参照 (削除してよい)"),
        (
            "review",
            "review — 人が判断する (pinned / 長期未使用 / プラグイン。"
            "プラグインは skill 起動だけを数え、hook・LSP・agent の利用は数えていない)",
        ),
        ("young", "young — 追加から 30 日未満のため保留"),
    ]:
        rows = [e for e in entries if e.tier == tier]
        lines += [
            f"## {title}: {len(rows)}",
            "",
            "| name | kind | uses | last used | added | pinned by |",
            "|---|---|---|---|---|---|",
        ]
        for e in rows:
            pins = ", ".join(e.pinned_by) or "-"
            cells = [
                e.name,
                e.kind,
                str(e.uses),
                e.last_used or "-",
                e.added or "-",
                pins,
            ]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    keep = sum(e.tier == "keep" for e in entries)
    lines.append(f"keep: {keep} / total: {len(entries)}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--repo", type=Path, default=HOME / "dotfiles")
    ap.add_argument(
        "--executions",
        type=Path,
        default=HOME / ".claude/agent-memory/learnings/skill-executions.jsonl",
    )
    ap.add_argument("--history", type=Path, default=HOME / ".claude/history.jsonl")
    ap.add_argument("--today", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not (args.repo / ".config/claude/skills").is_dir():
        print(
            f"error: {args.repo} has no .config/claude/skills (not the dotfiles repo)",
            file=sys.stderr,
        )
        return 2
    for log, parse in (
        (args.executions, parse_execution),
        (args.history, parse_history),
    ):
        good, bad = read_records(log, parse)
        if not good:
            print(f"error: no parsable records in usage log: {log}", file=sys.stderr)
            return 2
        if bad:
            print(f"error: {bad} malformed lines in usage log: {log}", file=sys.stderr)
            return 2
    usage = load_usage(args.executions, args.history)
    entries = collect(args.repo, usage, args.today)
    print(
        json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=1)
        if args.json
        else render(entries)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
