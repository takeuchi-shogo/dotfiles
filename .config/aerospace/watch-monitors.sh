#!/bin/bash
# AeroSpace has no event for plugging or unplugging a monitor, so poll the
# monitor names and apply the layout whenever they change. The first pass always
# applies it, which covers logging in with the monitors already connected.
# Started from after-startup-command; ends when AeroSpace quits.

previous=""
# The PID is part of the state, so a quick AeroSpace restart also counts as a change.
while pid=$(pgrep -x AeroSpace); do
    # Empty while AeroSpace is starting or disabled: keep waiting.
    current=$(aerospace list-monitors --format '%{monitor-name}' 2>/dev/null)
    if [ -n "$current" ] && [ "$pid $current" != "$previous" ]; then
        previous="$pid $current"
        "$HOME/dotfiles/.config/aerospace/flatten-on-single-monitor.sh"
    fi
    sleep 2
done
