# SkyDimo on GNOME Wayland

## About

Tested on Ubuntu 26.04.1 x86-64 with GNOME Wayland, SkyDimo Linux 3.0.3-rc9.16 beta, a 96-LED SK0L27 and [PhoneBox](https://github.com/ersinkoc/phonebox) 0.9.32. Thanks to the PhoneBox authors. This is an optional local workaround. On this desktop the vendor's ScreenMirror repeatedly requested screenshots. Retire the bridge once native Wayland capture works continuously without screenshot calls and music works from playback.

The service feeds a private 320×180 Xvfb display to SkyDimo Core. Sync uses GNOME Mutter and PipeWire, flips the picture for a strip starting on the left, and applies gamma 1.5 and RGB gains of 100/72/36%. The native SkyDimo output slider controls brightness for Sync and both music modes. Initial output brightness is 55%. The two custom music effects grow upward or rightward with the default output level. Off sends black and keeps USB open. The widget reports the bridge mode, without feedback from the LEDs. Use the SkyDimo desktop entry below. The service shares its private network with the native desktop window. Online sign-in and remote artwork are unavailable. Direct launches outside this service can start a second core.

Both music modes follow the GNOME default output via Gvc from GNOME Shell. Changing the output reopens only the playback monitor. With no default output the bridge waits on black. Applications pinned to another device may be inaudible to this effect.

## Install

Use the current main branch as your regular user. The older phonebox-linux-v1.4 tag predates automatic music output switching.

```sh
git clone --branch main https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/phonebox/linux/skydimo
```

Use an existing user session with read/write access to the controller. Check the [vendor Linux instructions](https://skydimo.com/en/download/linux) for USB permissions. Save your old lighting commands and widget first. Stop any other lighting controller and disable its autostart and PhoneBox status publisher before continuing.

If dependencies are missing, install them as administrator.

```sh
sudo apt install bubblewrap xauth x11-utils zenity gir1.2-gtk-3.0 xvfb libxdo3 libwebkit2gtk-4.1-0 libayatana-appindicator3-1 libgbm1 libasound2t64 libudev1 libpipewire-0.3-0t64 python3-gi python3-dbus python3-numpy gir1.2-gstreamer-1.0 gstreamer1.0-pipewire gstreamer1.0-pulseaudio gstreamer1.0-plugins-base gstreamer1.0-x
```

As your regular user, download the [Linux .deb](https://skydimo.com/en/download/linux) from the vendor to the current directory. Check the hash against the [vendor checksums](https://skydimo.com/preview/linux/SHA256SUMS-linux.txt). Use a fresh destination.

```sh
deb=Skydimo_3.0.3-rc9.16_linux_amd64-beta.deb
echo "18baaad946b373c21d5576a97ee7b6920fd7b17fa2883249b615225312fa6957  $deb" | sha256sum -c - || exit 1
base="$HOME/.local/opt/skydimo-3.0.3-rc9.16"
mkdir -p "$HOME/.local/opt" "$HOME/.local/bin" "$HOME/.config/systemd/user"
mkdir "$base" || exit 1
work=$(mktemp -d)
dpkg-deb -x "$deb" "$work"
cp -a "$work/usr/." "$base/"
install -m 755 /usr/bin/Xvfb "$base/bin/"
install -m 755 run "$base/"
install -m 644 bridge.py session.py "$base/"
install -m 755 open-window choose "$base/"
mkdir -p "$HOME/.local/share/applications"
sed "s|@HOME@|$HOME|g" skydimo-display.desktop.in > "$HOME/.local/share/applications/skydimo-display.desktop"
install -m 755 skydimo-mode "$HOME/.local/bin/"
install -m 644 skydimo-display.service "$HOME/.config/systemd/user/"
```

For a new device with no existing SkyDimo profile, run `"$base/run" skydimo-core` once until the strip lights up, then press Ctrl+C. With the core stopped, run `python3 prepare.py` to select ScreenMirror for the single unsegmented SK0L27 profile. This keeps a local .before-display backup. Display :187 must be free. Find the connector of the monitor carrying the strip. Run the following commands in the same terminal and enter that connector when prompted. The setting stays in a local systemd override.

```sh
for status in /sys/class/drm/card*-*/status; do
    if grep -qx connected "$status"; then basename "$(dirname "$status")" | cut -d- -f2-; fi
done
read -r -p "Monitor connector: " monitor
test -n "$monitor" || exit 1
unitdir="$HOME/.config/systemd/user/skydimo-display.service.d"
mkdir -p "$unitdir"
printf '[Service]\nEnvironment=SKYDIMO_MONITOR=%s\n' "$monitor" > "$unitdir/monitor.conf"
systemctl --user daemon-reload
systemctl --user enable --now skydimo-display.service
```

Install the [Linux PhoneBox controls and bindings](../README.md). For upgrades, remove only the obsolete ws11-skydimo-music binding and replace the old controls widget. The previous HyperHDR service must stay disabled.

## Check

Switch between headphones and speakers without leaving Music ↑, then repeat in Music →. Run `pw-link -l` after each switch. Both SkyDimo inputs should link to the current playback monitor, which may be the corresponding EQ filter. Compare `systemctl --user show skydimo-display -p MainPID` before and after. On 10 December 2026 both directions passed in each mode with a silent playback stream and an unchanged bridge PID. This checks routing only. Confirm the light response with music separately.

Open SkyDimo from the desktop menu. Select SK0L27 under My Devices. The window runs on XWayland while the core reads the virtual display. Right-click the launcher for quick modes. When a different effect is saved for the single output, the next PhoneBox mode restores ScreenMirror and restarts the core and any open window. The reference machine passed a Rainbow profile to Sync test and a second launch with only one core. Segmented layouts and linked devices are outside this test.

Run `systemctl --user status skydimo-display` and `journalctl --user -u skydimo-display -n 20`. Tap the logo. Check black output with Off, all four edges with Sync, then play audio and check Music ↑ and Music →. Return to Sync and confirm the highlight follows. On 4 December 2026 the reference PC sent 96-LED USB frames with the expected four edge colors, black and distinct directional patterns. The physical phone switched modes. No screenshot calls occurred in the bridged test. A fresh login, second PC, wall appearance and exact parity with Windows effects remain unverified.

## Uninstall

Stop and remove only the files you installed. Keep the vendor profile and logs. For an existing profile, restore the corresponding .before-display backup after stopping the service. Restore your previous widget, commands and lighting autostart.

```sh
systemctl --user disable --now skydimo-display.service
unlink "$HOME/.config/systemd/user/skydimo-display.service.d/monitor.conf"
unlink "$HOME/.local/share/applications/skydimo-display.desktop"
rm -f "$HOME/.config/systemd/user/skydimo-display.service" "$HOME/.local/bin/skydimo-mode"
systemctl --user daemon-reload
mv "$HOME/.local/opt/skydimo-3.0.3-rc9.16" "$HOME/.local/opt/skydimo-3.0.3-rc9.16.disabled"
```

Keep the renamed directory until rollback is confirmed. Remove it only if it contains solely the files installed above.
