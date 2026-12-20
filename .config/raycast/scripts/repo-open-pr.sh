#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title Open PR of Repo
# @raycast.mode compact
# @raycast.packageName Dev
# @raycast.icon 🔀
# @raycast.argument1 { "type": "text", "placeholder": "repo 名の一部" }
# @raycast.description repo の今のブランチの PR をブラウザで開く。PR が無ければ PR 一覧を開く
# @raycast.author takeuchi-shogo

# Raycast は login shell を通さないので fd / gh のある Homebrew の bin を足す。
export PATH="/opt/homebrew/bin:$PATH"

# repo の探し方は repo-open-zed.sh と同じ。
ROOTS=("$HOME/dev-app" "$HOME/Developer" "$HOME/dotfiles")
query="$1"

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

cd "$repo"
branch=$(git branch --show-current)
if gh pr view --web >/dev/null 2>&1; then
  echo "$(basename "$repo") ($branch) の PR を開いた"
else
  gh pr list --web >/dev/null
  echo "$branch の PR は無いので、$(basename "$repo") の PR 一覧を開いた"
fi
