# Windows audio

## About

[Equalizer APO](https://sourceforge.net/projects/equalizerapo/) applies the [shared profiles](../profiles/) to three physical endpoints. Windows keeps separate volume levels. Start low on both outputs. The monitor may remember a much higher volume than the PC.

| Device | Connection | Processing |
| --- | --- | --- |
| HD 599 SE | Rear analog Speakers, Realtek(R) Audio | AutoEq, −6.2 dB and ten filters |
| SADA V-196 | 3.5 mm jack on the AOC U27G4R, NVIDIA display audio | Three cuts measured at the desk |
| HyperX SoloCast | USB capture | +3 dB, 76 Hz high-pass, warm presence EQ and a narrow 323 Hz hum cut |

The microphone profile is for speech from 15–20 cm, slightly off axis. Check for a 323 Hz tone at your desk before using this room-specific cut. Windows runs EQ only. The expander and compressor used for recorded comparisons and Ubuntu's live RNNoise processing are outside this Windows chain.

## Install

Use 64-bit Python 3.10+ and PowerShell. Install Equalizer APO for Windows x64. Keep a private backup of the APO configuration folder, especially any Peace presets. Run the scripts as your normal user with write access to the APO config directory. The standard location is `%ProgramFiles%\EqualizerAPO\config`.

1. Connect the three devices. Open Equalizer APO Device Selector. Select analog Speakers, the U27G4R monitor and the SoloCast capture endpoint. Keep unrelated selections intact. Apply outside a call because the audio service restarts.
2. In Windows Sound settings, choose device default effects on all three endpoints and leave spatial audio off. On the reference PC, Voice Clarity replaced the microphone effects. Selecting device default effects restored APO processing. Recheck the device test and recording levels. Applications in exclusive mode can bypass the EQ.
3. From the repository root, review the active endpoints and generated filters. The preview prints machine-local GUIDs. Keep it private.

```powershell
cd audio/windows
python studio.py list
python studio.py preview
```

If a device has a localized name or multiple matches, supply `--headphones`, `--speakers` or `--mic` with a unique name substring or the quoted GUID from `list`. Repeat the same options on `install`. The program refuses ambiguous mappings. Use the analog playback endpoint rather than Realtek Digital Output.

**Installation replaces the entire active config.txt.** It saves the original bytes, generated configurations, device mapping and optional Peace presets under `%LOCALAPPDATA%\WorkstationAudio`. Existing includes are inactive until restoration. If you already have a working custom setup, use preview for comparison and skip installation. Close Peace and the Configuration Editor first.

```powershell
python studio.py install --replace-config
python studio.py status
```

The generated configuration works without Peace. Keep Peace closed while this configuration is active to prevent another writer from replacing it. The optional `HD 599 SE - AutoEq.peace` and `HD 599 SE - Flat.peace` files are for a separate [Peace](https://sourceforge.net/projects/peace-equalizer-apo-extension/) setup. Import them only after restoring a Peace-managed configuration. Both Peace presets retain −6.2 dB for comparison. The standalone `flat` command bypasses the headphone preamp too.

### Optional keyboard shortcut

Install [SoundVolumeView x64](https://www.nirsoft.net/utils/sound_volume_view.html) in a permanent directory. Example with a local copy in Tools:

```powershell
$sv = "$env:USERPROFILE\Tools\SoundVolumeView.exe"
.\hotkey.ps1 -SoundVolumeView $sv -Preview
.\hotkey.ps1 -SoundVolumeView $sv
```

Check for an existing Ctrl+Alt+F10 binding first. The desktop shortcut `Workstation Audio.lnk` switches the default console, multimedia and communications outputs together. It leaves capture and volume controls alone. Keep the shortcut on the desktop. Reconnect a sleeping monitor before switching. Applications pinned to another endpoint may require manual selection.

### Optional PhoneBox button

Install the [Windows home controls](../../phonebox/windows/README.md#home-controls) first. Back up the layout and shortcuts privately. Stop only the old microphone monitor, replace its `panel_mic.py` with the [repository version](../../phonebox/windows/panel_mic.py) and start it again with `panel-status`. Keep the existing microphone shortcuts. The monitor reads the local device mapping at startup. No output polling runs when the mapping is absent.

With PhoneBox running, use the same SoundVolumeView path as above. The hotkey itself is optional.

```powershell
python panel.py preview "$sv"
python panel.py apply "$sv"
```

The script uses the versioned settings API at `127.0.0.1:8765` to add `output-toggle` to `windows/win-controls`. It refuses an existing output button or unexpected widget structure. The monitor publishes `headphones`, `speakers`, `other` or `unavailable` under `windows-output`. The button follows the default multimedia endpoint, including changes outside PhoneBox. It does not report which application is playing. Ubuntu uses a separate key.

## Check

```powershell
python -m unittest discover -s tests -v
python studio.py status
python studio.py flat
python studio.py autoeq
```

Lower headphone volume before Flat. It removes 6.2 dB of attenuation. Status compares the active config file with the generated versions. Check APO activation separately in Device Selector. Listen on each output, verify separate levels and confirm the panel follows a switch in either direction. Test microphone mute and monitor sleep/wake on your own hardware.

For an optional 20-second level check, install `numpy` and `sounddevice` in a Python environment, then run `python voice_check.py`. Press Enter to start. The check uses shared-mode WASAPI and prints levels without saving audio. Compare normal speech with louder speech and listen for clipping or missing syllables in your recording app.

On 2026-12-10 the reference PC ran Windows 11 26H2 build 26300, Equalizer APO 1.4.2 and Peace 1.7.0.12. All 19 shared filters and both Peace presets were compared with local settings. The reference setup used Peace for headphones and separate speaker and microphone includes. Output switching, PhoneBox state changes and microphone response were checked on the PC. The portable setup was tested with temporary files, a read-only endpoint check and an in-memory PhoneBox round trip. A clean installation, live settings PUT, reconnect and reboot with the portable installer remain unverified.

## Uninstall

Undo only the options you enabled, before removing SoundVolumeView or the mapping. Close editors and keep PhoneBox running during undo.

```powershell
python panel.py undo "$sv"
.\hotkey.ps1 -SoundVolumeView $sv -Remove
python studio.py uninstall
```

The last command restores the original config byte for byte and archives the private state alongside its former directory. It stops if the active configuration has changed. Compare local edits with the saved files before resolving a conflict. Restart the microphone helper after removal. Device Selector registrations, Windows sound settings and third-party applications are separate. Restore previous selections manually if you changed them. To refresh after a driver or profile change, uninstall the managed setup, inspect `list` and `preview`, then install again.
