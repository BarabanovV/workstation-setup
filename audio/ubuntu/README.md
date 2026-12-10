# Ubuntu audio

## About

PipeWire and WirePlumber attach one [smart filter](https://pipewire.pages.freedesktop.org/wireplumber/policies/smart_filters.html) to each physical endpoint. Choose the analog stereo output for HD 599 SE, the monitor for SADA V-196 and the USB SoloCast for voice. Applications following the default output can move with it. Applications using direct ALSA or a pinned endpoint may behave differently. Avoid stacking another EQ or noise suppressor.

The reference workstation ran Ubuntu 26.04.1 x86-64, GNOME Wayland, PipeWire 1.6.2, WirePlumber 0.5.13 and PhoneBox 0.9.32. The installer targets that setup with a 48 kHz graph. It expects one analog stereo sink, a mono SoloCast and an available HDMI/DisplayPort audio route to the selected monitor. It downloads [Xiph RNNoise 0.2](https://github.com/xiph/rnnoise/releases/tag/v0.2), verifies the release archive with SHA-256, builds it locally and saves its license with the library.

The [shared EQ](../profiles/) comes first. The microphone uses a 1.65:1 RMS expander at −54 dBFS with 2/190 ms attack/release and about 12 dB maximum reduction. A soft-knee 3.1:1 compressor at −38 dBFS uses 6/110 ms attack/release, +7 dB makeup and a −1 dBFS peak limiter. Strong mixes 72% cleaned audio with 28% time-aligned input. Gentle reduces the cleaned share to 38% during confident speech. Both add 30 ms at 48 kHz, including block buffering. The warm mode skips RNNoise.

## Install

Use a regular GNOME account. Connect the monitor, select analog stereo and enable the mono SoloCast input first. Keep a private backup of any existing audio settings and PhoneBox configuration. The installer refuses to overwrite an existing studio-audio setup. Installation takes over Ctrl+Alt+F10 from GNOME session switching and saves that binding. Check for other custom uses of the same keys.

Install dependencies with administrator privileges on Ubuntu Desktop.

```bash
sudo apt update
sudo apt install git build-essential curl ca-certificates ladspa-sdk pipewire pipewire-bin pipewire-pulse wireplumber python3-gi python3-numpy gir1.2-gtk-4.0
```

Run the rest as your regular user. GNOME Shell supplies the Gvc typelib. The installer places the runtime and a copy of the profiles under `~/.config/studio-audio`, commands in `~/.local/bin`, units in `~/.config/systemd/user` and a launcher in `~/.local/share/applications`. It enables both user units for future sign-ins.

```bash
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/audio/ubuntu
wpctl status -n
./install.sh
```

The default monitor model is `U27G4R`. For another model or multiple devices, set the relevant environment variables before installation. Use the monitor's exact route product name for `MONITOR_NAME`, the ALSA card name for `MONITOR_CARD` and the node names for `HEADPHONE_NODE` and `MIC_NODE`. Inspect `wpctl status -n` and `pw-dump` locally. Keep the generated `devices.json` private. Installation leaves the current physical defaults and volumes alone. Select SoloCast in GNOME and start at low volume.

### Optional PhoneBox button

Thanks to the authors of [PhoneBox](https://github.com/ersinkoc/phonebox) for the panel and local API. First set up the [Linux 1.4 layout](../../phonebox/linux/README.md). With the agent running, apply the button to the first page's microphone and SkyDimo widget.

```bash
python3 ~/.config/studio-audio/panel.py apply
systemctl --user restart studio-output
```

This uses version-checked settings on loopback port 8765. It adds shortcut `output-toggle` and enables status updates under `linux-output`. The unmodified layout works without this extension. If the widget has changed, compare it with the original before retrying.

## Check

From `audio/ubuntu`, run the following commands.

```bash
python3 -m unittest discover -s tests -v
systemctl --user is-enabled studio-filters studio-output
systemctl --user is-active studio-filters studio-output
journalctl --user -u studio-filters -u studio-output -b -n 25
~/.local/bin/studio-audio status
~/.local/bin/solo-noise status
wpctl status -n
pw-link -l
```

Expect both services enabled and active, `strong` on first install and three filter pairs named `studio.hd599`, `studio.sada` and `studio.solo`. Check the physical links and listen at low volume. Use Ctrl+Alt+F10 or `~/.local/bin/studio-audio toggle` during playback. Confirm that volume is remembered separately, both channels follow the selected output and the optional panel shows HD 599 or SADA. Check monitor sleep and wake on the actual desk. WirePlumber handles ordinary stream moves. The watcher attempts to restore an active monitor after a disconnect.

Lower the volume before `~/.local/bin/studio-audio flat`, which also bypasses the −6.2 dB preamp. Restore with `~/.local/bin/studio-audio autoeq`. Explicit output commands are `headphones` and `speakers`.

Open **SoloCast Voice Check** from Applications. The Russian-language window records only after you click **Начать**. Follow the countdown and compare raw and processed audio through headphones. Audio stays in memory until a new take or closing the window. To compare all three modes, close the window, run `~/.local/bin/solo-noise off` and reopen it. Choose **Тёплый** (warm), **Мягкий** (gentle) or **Сильнее** (strong) for playback. Apply the preferred live mode with `~/.local/bin/solo-noise strong`, `gentle` or `off` between calls. Mode changes restart the filters. Reopen the window after a change.

On 2026-12-10 the reference setup was checked with physical routes, a moving silent stream, voice comparisons, Chromium microphone routing and a PhoneBox panel. The portable installer and uninstaller were tested in a disposable home with synthetic devices, isolated GNOME settings and simulated systemd commands. A separate PipeWire server loaded all six nodes. The generated DSP controls and coefficients matched the reference. Reboot, physical monitor sleep and a clean desktop login with this installer remain unverified.

## Uninstall

Keep the PhoneBox agent running if you applied the optional button. Close the voice window and end calls first. From `audio/ubuntu` run the following as your regular user.

```bash
./uninstall.sh
systemctl --user is-active studio-filters studio-output
wpctl status -n
```

The script reverses its PhoneBox patch, stops and disables both units, removes the managed shortcut and restores the previous GNOME session binding if still unused. It removes its command links and moves the installed files to a printed directory under `~/.local/state/studio-audio/`. Expect inactive or missing units. Logs and saved files are retained. Review each saved directory before deleting it manually. Packages and physical endpoint preferences are left in place.

To remove just the button, run `python3 ~/.config/studio-audio/panel.py undo` before uninstalling. A conflicting widget or shortcut edit stops automatic removal so you can reconcile it in the local editor.
