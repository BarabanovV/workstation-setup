# External monitor brightness

## About

Use the GNOME panel to adjust the actual backlight of each DDC/CI display. This recipe uses [ddcutil](https://www.ddcutil.com/) and the upstream [Brightness control using ddcutil extension](https://extensions.gnome.org/extension/2645/brightness-control-using-ddcutil/). No monitor serial, bus number, brightness preset or login job is required.

## Install

Enable DDC/CI in each display's hardware menu. Install the package as administrator if missing.

```sh
sudo apt install ddcutil
```

As your regular user, run `ddcutil detect --brief` locally. Keep detection output private. If access fails, check the package's device rules and reconnect the display before trying again. Install a release for your Shell version from the linked GNOME Extensions page using its Install button. After installation, run the following in a GNOME terminal.

```sh
id=display-brightness-ddcutil@themightydeity.github.com
gnome-extensions enable "$id"
gnome-extensions prefs "$id"
```

Enable value labels and individual display sliders. Keep a note of your previous options if the extension was already installed.

## Check

```sh
gnome-extensions info display-brightness-ddcutil@themightydeity.github.com
journalctl --user -b -t gnome-shell --no-pager | grep -i ddcutil
```

Expect ACTIVE. Note both starting values. Move each slider a few points, confirm only its display changes and restore the original value. A dock or adapter can block DDC even when video works. On Ubuntu 26.04.1 with GNOME Shell 50.1, ddcutil 2.2.5 and extension v59, both physical displays passed a small change and restore. Version 60 was later observed active. The hardware test was not repeated for v60.

## Uninstall

Restore brightness before disabling the controls. As your regular user, remove the extension only if you installed it for this setup.

```sh
id=display-brightness-ddcutil@themightydeity.github.com
gnome-extensions disable "$id"
gnome-extensions uninstall "$id"
```

If you had the extension before, keep it and restore its previous options instead. Removing the menu leaves the current hardware brightness intact. Keep the shared ddcutil package unless you know it is unused.
