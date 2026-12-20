#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title Zed Keys
# @raycast.mode fullOutput
# @raycast.packageName Zed
# @raycast.icon ⌨️
# @raycast.description Zed のキー一覧 (README) を表示する
# @raycast.author takeuchi-shogo

cat "$HOME/dotfiles/.config/zed/README.md"
