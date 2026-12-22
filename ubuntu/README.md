# Restore an Ubuntu workstation

## About

Start here for Ubuntu 26.04 with GNOME Shell 50 on Wayland. Choose the parts you use. Each guide has its own dependencies, installation, checks and removal steps. The collection covers desktop controls, audio, lighting and Android integration. It does not contain personal profiles, paired devices, account data or a system image.

## Install

Install Git as administrator if needed.

```sh
sudo apt install git
```

Clone once as a regular user. Use the current main branch for SkyDimo output switching. Older PhoneBox tags predate it.

```sh
git clone --branch main https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup
gnome-shell --version
echo "$XDG_SESSION_TYPE"
```

Set monitor positions, scale and the primary display in Settings first. Follow the links in order, skipping features you do not need. Start each guide in its component directory if you already have this checkout. Finish one component's checks before adding the next.

| Step | Guide | What to set locally |
| --- | --- | --- |
| 1 | [Monitor brightness](monitor-controls/) | Check DDC/CI support and each panel slider. |
| 2 | [Workspace Islands](workspace-islands/) | Set secondary workspaces and check the per-display indicators, thumbnails and shortcuts. |
| 3 | [Secondary desktop layout](desktop-layout/) | Choose the panel display, app assignments and optional startup entries. |
| 4 | [Break timer](break-panel/) | Check the scheduled movement break and countdown display. |
| 5 | [PhoneBox for Linux](../phonebox/linux/) | Pair your device privately. Import the layout and connect shortcuts. The desktop layout guide has optional window commands. |
| 6 | [Audio and microphone](../audio/ubuntu/) | Detect devices locally. Add the optional output switch after the PhoneBox layout is installed. |
| 7 | [SkyDimo](../phonebox/linux/skydimo/) | Set the local display and confirm both music modes follow the selected playback output. |
| 8 | [Case lighting](rgb-lighting/) | Supply a local OpenRGB profile, verified detector list and device counts. |
| 9 | [Android mouse](android-mouse/) | Configure USB access locally and verify return to the desktop before enabling automatic handoff. |
| 10 | [Send to Android](android-share/) | Pair over Bluetooth and optionally select one device privately. |

Separate projects include [Atlas of Images](https://github.com/BarabanovV/atlas-of-images) for wallpapers and [Chrome Volume Guard](https://github.com/BarabanovV/chrome-volume-guard) for residual volume attenuation after dictation. The latter is a workaround. Check whether the issue still occurs before installing it.

## Check

At your next normal login verify that the panel is on the intended monitor and that moving focus leaves both workspace positions visible. Try the application shortcuts with the second display connected and disconnected. Check a real file transfer, microphone mute and playback from each output you use. Inspect failed user services with `systemctl --user --failed`. Keep diagnostics private.

The Ubuntu checks can also run from the repository root with `bash ubuntu/check.sh`. They need the [workflow dependencies](../.github/workflows/ubuntu.yml) and network access to the pinned Workspace Islands source. These tests run without installing extensions, writing lighting settings or sending files to a phone. An end-to-end restoration on a second physical computer remains unverified.

## Uninstall

Follow each component's Uninstall section in reverse order. Remove the audio button and application shortcut bindings before removing PhoneBox. Disable the desktop layout before Workspace Islands. Restore any replaced startup entries, keyboard settings and screen brightness. Keep private settings and logs unless you separately decide to remove them.
