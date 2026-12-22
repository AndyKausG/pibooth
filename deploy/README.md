# Installation on a Raspberry Pi

For a fresh Raspberry Pi OS (Bookworm or newer, 64-bit), as the user who will
run pibooth:

```
git clone https://github.com/AndyKausG/pibooth.git
cd pibooth
git checkout <branch>
./deploy/install.sh --kiosk     # without --kiosk: pibooth started from the desktop
sudo reboot
```

`install.sh` installs the system packages (gPhoto2, CUPS with Gutenprint, the
distribution pygame), creates the virtual environment `~/.venvs/pibooth`
holding pibooth from the checkout, gives access to the printers and the USB
camera, disables the automatic updates and, with `--kiosk`, sets up the
[kiosk mode](kiosk/README.md).

Run it again after a `git pull` to update the installation.

The exact versions of a working installation are saved in
`~/.config/pibooth/requirements.lock`. To reproduce them on another box, copy
the file and run, after `install.sh`:

```
~/.venvs/pibooth/bin/pip install -r requirements.lock
```

Check the camera, the printer and the screen with `~/.venvs/pibooth/bin/pibooth-diag`.
