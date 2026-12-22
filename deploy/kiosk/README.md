# Kiosk mode

pibooth started at boot **without desktop**: it draws directly on the screen
(SDL KMSDRM), the desktop, its updates and its compositor are out of the way.
systemd starts pibooth again whatever the reason it stopped, the logs go to
the journal.

Requirements: Raspberry Pi OS Bookworm or newer (KMS graphics driver), pibooth
installed for the user running it (in a virtual environment for instance).

```
sudo deploy/kiosk/install-kiosk.sh            # user running sudo, 'pibooth' of its PATH
sudo deploy/kiosk/install-kiosk.sh pi /home/pi/venv/bin/pibooth
sudo reboot
```

What the script does:

- adds the user to the groups giving access to the screen, the touchscreen,
  the USB camera and the printers (`video`, `render`, `input`, `plugdev`, `lpadmin`);
- allows the user to run `shutdown -h now` with sudo, for the *Shutdown* entry
  of the settings menu (and nothing else);
- boots to the console instead of the desktop (`multi-user.target`) and removes
  the desktop auto-start file of pibooth;
- disables the blanking of the console (`consoleblank=0` in `cmdline.txt`,
  the original is kept as `cmdline.txt.before-kiosk`);
- installs and enables `/etc/systemd/system/pibooth.service`.

Remote operation (SSH, VPN):

```
journalctl -u pibooth -f          # follow the logs
sudo systemctl restart pibooth    # restart pibooth
sudo systemctl stop pibooth       # stop it, to use the console
```

`sudo deploy/kiosk/uninstall-kiosk.sh` restores the desktop at boot.
