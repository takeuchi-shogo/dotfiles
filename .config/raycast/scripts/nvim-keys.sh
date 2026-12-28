#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title Neovim Keys
# @raycast.mode fullOutput
# @raycast.packageName Neovim
# @raycast.icon ⌨️
# @raycast.description Neovim のキー一覧 (README) を表示する
# @raycast.author takeuchi-shogo

cat "$HOME/dotfiles/.config/nvim/README.md"
