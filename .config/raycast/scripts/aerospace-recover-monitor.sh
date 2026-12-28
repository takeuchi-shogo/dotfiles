#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title AeroSpace Recover Monitor
# @raycast.mode silent
# @raycast.packageName AeroSpace
# @raycast.icon 🪟
# @raycast.description モニタを外した後、画面外に残ったウィンドウを描き直し、台数に合った配置へ戻す
# @raycast.author takeuchi-shogo

# Raycast は login shell を通さないので aerospace / zed のある Homebrew の bin を足す。
export PATH="/opt/homebrew/bin:$PATH"

# watch-monitors.sh がモニターの抜き差し時に呼ぶ処理を、手動で走らせる。
"$HOME/dotfiles/.config/aerospace/flatten-on-single-monitor.sh"
echo "モニタ復旧を実行した (ログ: ~/Library/Logs/aerospace-monitor-change.log)"
