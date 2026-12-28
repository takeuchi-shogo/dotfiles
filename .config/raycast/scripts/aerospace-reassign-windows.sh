#!/usr/bin/env bash
set -euo pipefail

# @raycast.schemaVersion 1
# @raycast.title AeroSpace Reassign Windows
# @raycast.mode silent
# @raycast.packageName AeroSpace
# @raycast.icon 🪟
# @raycast.description 全ウィンドウに on-window-detected のルールを再適用し、モニターの台数に合った配置へ戻す
# @raycast.author takeuchi-shogo

# Raycast は login shell を通さないので aerospace / zed のある Homebrew の bin を足す。
export PATH="/opt/homebrew/bin:$PATH"

original=$(aerospace list-workspaces --focused)
focused_window=$(aerospace list-windows --focused --format '%{window-id}' 2>/dev/null || true)
aerospace run-callback --for-every-window on-window-detected

move_to_workspace() {
    aerospace list-windows --monitor all --app-bundle-id "$1" --format '%{window-id}' | while read -r id; do
        aerospace move-node-to-workspace --window-id "$id" "$2" || echo "移動を飛ばした: $1 ($id)"
    done
}

# ルールでは並び順を決められないので、Orca を左、Brave を上へ寄せる。すでに端なら動かない。
# shortcut: 1 つ分しか動かさない。同じワークスペースに 3 枚以上あると端まで届かないことがある
move_app() {
    aerospace list-windows --monitor all --app-bundle-id "$1" --format '%{window-id}' | while read -r id; do
        aerospace move --window-id "$id" --boundaries-action stop "$2" || echo "並べ替えを飛ばした: $1 ($id)"
    done
}

if [ "$(aerospace list-monitors | wc -l)" -le 1 ]; then
    # 内蔵画面だけのときは分割すると狭いので、1 枚ずつ別のワークスペースに分ける。
    move_to_workspace com.stablyai.orca R
    move_to_workspace dev.zed.Zed Z
else
    move_app com.stablyai.orca left
    move_app com.brave.Browser up
    # 割り当てただけでは裏に隠れたままなので、一度切り替えて各モニターに表示する。
    aerospace workspace B
    aerospace workspace A
fi

if [ -n "$focused_window" ]; then
    aerospace focus --window-id "$focused_window"
else
    aerospace workspace "$original"
fi
echo "全ウィンドウを定位置へ戻した"
