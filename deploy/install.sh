#!/bin/bash
#
# Install pibooth on a fresh Raspberry Pi OS (Bookworm or newer, 64-bit):
# system packages, a virtual environment holding pibooth from this checkout,
# printers and camera access, optionally the kiosk mode.
#
#   cd <this checkout>
#   ./deploy/install.sh            # pibooth started from the desktop
#   ./deploy/install.sh --kiosk    # pibooth started at boot without desktop
#
# Run it as the user who will run pibooth (not root): sudo is asked when needed.
# It can be run again after a 'git pull' to update the installation.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="${PIBOOTH_VENV:-$HOME/.venvs/pibooth}"
KIOSK=false

for arg in "$@"; do
    case "$arg" in
        --kiosk) KIOSK=true ;;
        -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
        *) echo "Unknown option '$arg' (see --help)" >&2; exit 1 ;;
    esac
done

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this script as the user running pibooth, not as root" >&2
    exit 1
fi

step() { printf '\n==> %s\n' "$*"; }

if [ "$(uname -m)" != "aarch64" ]; then
    echo "Warning: this script is made for a 64-bit Raspberry Pi OS ($(uname -m) found)"
fi

step "System packages"
sudo apt-get update
# python3-pygame comes from the distribution: its SDL is built with the KMSDRM
# driver needed by the kiosk mode (the SDL bundled in the pip wheels may not be)
sudo apt-get install -y --no-install-recommends \
    git python3-venv python3-dev python3-pygame python3-opencv build-essential pkg-config \
    gphoto2 libgphoto2-dev \
    cups libcups2-dev printer-driver-gutenprint \
    libjpeg-dev zlib1g-dev

step "Printers and USB camera access"
sudo systemctl enable --now cups
for group in lpadmin plugdev video render input; do
    if getent group "$group" >/dev/null; then
        sudo usermod -aG "$group" "$USER"
    fi
done

step "Virtual environment in $VENV"
# The system site packages give access to the distribution pygame
if [ ! -d "$VENV" ]; then
    python3 -m venv --system-site-packages "$VENV"
fi
"$VENV/bin/pip" install --upgrade pip setuptools wheel
"$VENV/bin/pip" install --editable "$REPO[dslr,printer]"
# Keep the exact versions of a working installation: it can be reproduced
# on another box with 'pip install -r' (see deploy/README.md)
mkdir -p "$HOME/.config/pibooth"
"$VENV/bin/pip" freeze --exclude-editable > "$HOME/.config/pibooth/requirements.lock"

step "No automatic update between two events"
if systemctl list-unit-files unattended-upgrades.service >/dev/null 2>&1; then
    sudo systemctl disable --now unattended-upgrades.service || true
fi

if $KIOSK; then
    step "Kiosk mode"
    sudo "$REPO/deploy/kiosk/install-kiosk.sh" "$USER" "$VENV/bin/pibooth"
else
    step "Desktop auto-start"
    echo "Set '[GENERAL] autostart = True' and 'autostart_restart = True' in"
    echo "~/.config/pibooth/pibooth.cfg to start pibooth with the desktop."
fi

cat <<DONE

pibooth installed: $VENV/bin/pibooth
Versions of this installation: ~/.config/pibooth/requirements.lock
Check the hardware with: $VENV/bin/pibooth-diag
Log out and in again (or reboot) for the new groups to be taken into account.
DONE
