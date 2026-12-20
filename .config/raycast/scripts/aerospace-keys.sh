#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title AeroSpace Keys
# @raycast.mode fullOutput
# @raycast.packageName AeroSpace
# @raycast.icon 🪟
# @raycast.description AeroSpace のキー一覧 (README) を表示する
# @raycast.author takeuchi-shogo

cat "$HOME/dotfiles/.config/aerospace/README.md"
