#!/bin/bash

APPIMAGE_PATH="$HOME/.local/bin/OpenRGB.AppImage"

# The running AppImage shows up as "AppRun.wrapped", so pkill can't find it by name.
openrgb_pids() {
    grep -lzxF "APPIMAGE=$APPIMAGE_PATH" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3
}

pkill -f openrgb-lock-hook.sh
openrgb_pids | xargs -r kill 2>/dev/null

for _ in {1..10}; do
    [ -z "$(openrgb_pids)" ] && break
    sleep 0.5
done

openrgb_pids | xargs -r kill -9 2>/dev/null
sleep 1

if [ -n "$(openrgb_pids)" ]; then
    notify-send "OpenRGB" "The old instance could not be stopped." 2>/dev/null
    exit 1
fi

QT_QPA_PLATFORM=xcb "$APPIMAGE_PATH" --server > /dev/null 2>&1 &
disown
sleep 3

~/.local/bin/openrgb-lock-hook.sh > /dev/null 2>&1 &
disown

notify-send "OpenRGB" "Script has been restarted." 2>/dev/null
