#!/bin/bash
#
# Run pibooth in kiosk mode: no desktop, started at boot, restarted when it
# stops. To be run with sudo on the Raspberry Pi (Raspberry Pi OS Bookworm or
# newer, KMS graphics driver).
#
#   sudo ./install-kiosk.sh [USER] [PIBOOTH_COMMAND]
#
# USER defaults to the user running sudo, PIBOOTH_COMMAND to the 'pibooth'
# found in the PATH of that user. Undo with 'uninstall-kiosk.sh'.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIOSK_USER="${1:-${SUDO_USER:-}}"

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script with sudo" >&2
    exit 1
fi
if [ -z "$KIOSK_USER" ] || ! id "$KIOSK_USER" >/dev/null 2>&1; then
    echo "Unknown user '$KIOSK_USER': give the user running pibooth as first argument" >&2
    exit 1
fi

KIOSK_HOME="$(getent passwd "$KIOSK_USER" | cut -d: -f6)"
COMMAND="${2:-$(sudo -u "$KIOSK_USER" -i bash -c 'command -v pibooth' || true)}"
if [ -z "$COMMAND" ] || [ ! -x "$COMMAND" ]; then
    echo "pibooth not found for '$KIOSK_USER': give its absolute path as second argument" >&2
    exit 1
fi
case "$COMMAND" in
    *[!A-Za-z0-9/._-]*) echo "Unsupported characters in '$COMMAND'" >&2; exit 1 ;;
esac

echo "User    : $KIOSK_USER ($KIOSK_HOME)"
echo "Command : $COMMAND"

# Access to the screen, the touchscreen, the USB camera and the printers
for group in video render input plugdev lpadmin; do
    if getent group "$group" >/dev/null; then
        usermod -aG "$group" "$KIOSK_USER"
    fi
done

# pibooth may switch the box off from its settings menu (and nothing else)
cat > /etc/sudoers.d/pibooth-shutdown <<SUDOERS
$KIOSK_USER ALL=(root) NOPASSWD: /sbin/shutdown -h now, /usr/sbin/shutdown -h now
SUDOERS
chmod 440 /etc/sudoers.d/pibooth-shutdown
visudo -cf /etc/sudoers.d/pibooth-shutdown >/dev/null

# The desktop would hold the screen: boot to the console instead
systemctl set-default multi-user.target

# The desktop auto-start of pibooth is useless without desktop
rm -f "$KIOSK_HOME/.config/autostart/pibooth.desktop"

# Never blank the screen of the console
for cmdline in /boot/firmware/cmdline.txt /boot/cmdline.txt; do
    if [ -f "$cmdline" ]; then
        if ! grep -q 'consoleblank=0' "$cmdline"; then
            cp "$cmdline" "$cmdline.before-kiosk"
            sed -i '1 s/$/ consoleblank=0/' "$cmdline"
        fi
        break
    fi
done

sed -e "s|@USER@|$KIOSK_USER|g" -e "s|@HOME@|$KIOSK_HOME|g" -e "s|@COMMAND@|$COMMAND|g" \
    "$HERE/pibooth.service" > /etc/systemd/system/pibooth.service
systemctl daemon-reload
systemctl enable pibooth.service

cat <<DONE

Kiosk mode installed (pibooth is always in full screen without desktop).
Reboot to start it: sudo reboot

Useful commands (also over VPN/SSH):
    journalctl -u pibooth -f          follow the logs
    sudo systemctl restart pibooth    restart pibooth
    sudo systemctl stop pibooth       stop it (to use the console)
DONE
