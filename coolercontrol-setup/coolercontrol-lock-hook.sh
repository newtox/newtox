#!/bin/bash

CC="http://127.0.0.1:11987"
TOKEN_FILE="$HOME/.config/coolercontrol-token"
MODE_NORMAL="099397ff-8631-4466-a0c0-930927d48d19"
MODE_LOCKED="3f8af818-a03f-4682-8976-073582f48f6f"

# Switches CoolerControl to the given mode. Retries for about 30 seconds,
# because the daemon may not be up yet right after login.
activate() {
    curl -sf -X POST \
        --retry 15 --retry-connrefused --retry-delay 2 \
        -H "Authorization: Bearer $(cat "$TOKEN_FILE")" \
        "$CC/modes-active/$1" > /dev/null
}

activate "$MODE_NORMAL"

gdbus monitor -y -d org.freedesktop.login1 | while read -r line; do
    if echo "$line" | grep -q "LockedHint': <true>"; then
        activate "$MODE_LOCKED"
        sudo -n /usr/local/bin/hdd-standby
    elif echo "$line" | grep -q "LockedHint': <false>"; then
        activate "$MODE_NORMAL"
    fi
done
