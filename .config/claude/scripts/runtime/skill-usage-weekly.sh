#!/usr/bin/env bash
# 週次 skill 使用レポート (catch-up: 月-水 まで実行可、その日のレポートあれば skip)

set -euo pipefail

LOG=/tmp/skill-usage-weekly.log
INBOX="$HOME/Documents/Obsidian Vault/00-Inbox"
TODAY="$(date +%Y%m%d)"
DOW="$(date +%u)"  # 1=Mon, 7=Sun
REPORT="$INBOX/skill-usage-weekly-${TODAY}.md"
TMP_REPORT="${TMPDIR:-/tmp}/skill-usage-weekly-${TODAY}.md"
STATE_DIR="$HOME/.cache/skill-health"
STATE_FILE="$STATE_DIR/last-usage-weekly.txt"
THIS_WEEK="$(date +%G-W%V)"

# 週次ゲートは状態ファイルで判定する。Inbox の出力ファイル存在で判定すると、
# ユーザーが Inbox を処理 (移動/削除) した翌日に catch-up が再発火し毎日生成になる
if [ "$(cat "$STATE_FILE" 2>/dev/null)" = "$THIS_WEEK" ]; then
  exit 0
fi

# Catch-up window: Mon-Wed のみ。月曜スリープで飛んでも火水で拾う
[ "$DOW" -gt 3 ] && exit 0

mkdir -p "$INBOX" 2>/dev/null || { echo "[$(date -Iseconds)] mkdir Inbox failed, skip" >> "$LOG"; exit 0; }

{
  echo "# Skill Usage Weekly Report"
  echo
  echo "Generated: $(date -Iseconds)"
  echo
  /usr/bin/python3 "$HOME/.claude/scripts/runtime/skill_usage.py"
} > "$TMP_REPORT" 2>>"$LOG"
mv "$TMP_REPORT" "$REPORT"

mkdir -p "$STATE_DIR" && echo "$THIS_WEEK" > "$STATE_FILE"
echo "[$(date -Iseconds)] weekly report -> $REPORT (week=$THIS_WEEK DOW=$DOW)" >> "$LOG"
