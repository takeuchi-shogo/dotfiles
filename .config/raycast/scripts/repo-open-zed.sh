#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title Open Repo in Zed
# @raycast.mode compact
# @raycast.packageName Dev
# @raycast.icon 📂
# @raycast.argument1 { "type": "text", "placeholder": "repo 名の一部" }
# @raycast.description repo を名前の一部で探して Zed で開く
# @raycast.author takeuchi-shogo

# Raycast は login shell を通さないので fd / zed のある Homebrew の bin を足す。
export PATH="/opt/homebrew/bin:$PATH"

# repo の置き場所。ghq は使っていない (~/ghq は空)。
ROOTS=("$HOME/dev-app" "$HOME/Developer" "$HOME/dotfiles")
query="$1"

# basename が完全一致する repo を優先し、無ければ部分一致が 1 件のときだけ開く。
repos=$(fd -H -I -t d '^\.git$' "${ROOTS[@]}" -d 4 -E worktrees -E node_modules | sed 's#/\.git/*$##')
exact=$(echo "$repos" | awk -F/ -v q="$query" 'tolower($NF) == tolower(q)' | head -1)
partial=$(echo "$repos" | awk -F/ -v q="$query" 'index(tolower($NF), tolower(q))')
count=$(echo "$partial" | grep -c . || true)

if [[ -n "$exact" ]]; then
  repo="$exact"
elif [[ "$count" -eq 1 ]]; then
  repo="$partial"
elif [[ "$count" -eq 0 ]]; then
  echo "「$query」に一致する repo が無い"
  exit 1
else
  echo "候補が $count 件: $(echo "$partial" | xargs -n1 basename | head -5 | paste -sd ' ' -)"
  exit 1
fi

zed "$repo"
echo "$(basename "$repo") を開いた"
