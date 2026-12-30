#!/usr/bin/env bash
# Claude と Codex のグローバル指示を、共通のテンプレートから結合生成する
#   .config/claude/CLAUDE.md → ~/.claude/CLAUDE.md
#   .codex/AGENTS.md         → ~/.codex/AGENTS.md
# Usage: bash build-claude.sh [--check]
#   --check: 差分確認のみ（書き込みしない）
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || echo "${HOME}/dotfiles")"
TEMPLATE_DIR="${REPO_ROOT}/.config/claude/templates/claude-md"
MODE="${1:-}"
if [[ $# -gt 1 || ( -n "$MODE" && "$MODE" != "--check" ) ]]; then
  echo "Usage: bash build-claude.sh [--check]" >&2
  exit 2
fi
TMPFILE=$(mktemp)
trap 'rm -f "$TMPFILE"' EXIT

# build <出力先> <header> <component>...
# --check で差分があれば status を 1 にする（関数の戻り値にすると set -e が効かなくなる）
build() {
  local output="${REPO_ROOT}/$1" name="$1" header="$2"
  shift 2

  # 結合（セクション間に --- セパレータ）
  cat "${TEMPLATE_DIR}/${header}" > "$TMPFILE"
  local c sep=""
  for c in "$@"; do
    printf '\n%s' "$sep" >> "$TMPFILE"
    cat "${TEMPLATE_DIR}/${c}" >> "$TMPFILE"
    sep=$'---\n\n'
  done

  if diff -q "$output" "$TMPFILE" > /dev/null 2>&1; then
    echo "${name} is up to date (no changes)"
    return 0
  fi

  if [[ "$MODE" == "--check" ]]; then
    echo "${name} has differences:"
    diff -u "$output" "$TMPFILE" || true
    status=1
    return 0
  fi

  if [[ -f "$output" ]]; then cp "$output" "${output}.bak"; fi
  cp "$TMPFILE" "$output"
  echo "${name} rebuilt from templates"
}

# 片方だけ書き換わらないよう、書き込む前に全部の部品を確認する
for c in header.md codex-header.md shared.md rules.md workflow.md codex.md principles.md; do
  if [[ ! -f "${TEMPLATE_DIR}/${c}" ]]; then
    echo "ERROR: ${TEMPLATE_DIR}/${c} not found" >&2
    exit 1
  fi
done

status=0
build .config/claude/CLAUDE.md header.md shared.md rules.md workflow.md principles.md
build .codex/AGENTS.md codex-header.md shared.md codex.md principles.md
exit "$status"
