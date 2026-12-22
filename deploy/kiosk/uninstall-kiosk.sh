#!/bin/bash
#
# Undo 'install-kiosk.sh': back to the desktop at boot.
#
#   sudo ./uninstall-kiosk.sh

set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script with sudo" >&2
    exit 1
fi

systemctl disable --now pibooth.service 2>/dev/null || true
rm -f /etc/systemd/system/pibooth.service /etc/sudoers.d/pibooth-shutdown
systemctl daemon-reload
systemctl set-default graphical.target

for cmdline in /boot/firmware/cmdline.txt /boot/cmdline.txt; do
    if [ -f "$cmdline.before-kiosk" ]; then
        mv "$cmdline.before-kiosk" "$cmdline"
        break
    fi
done

echo "Kiosk mode removed: set [GENERAL] autostart = True again if needed, then reboot."
