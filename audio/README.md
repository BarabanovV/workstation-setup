# Workstation audio

## About

The [profiles](profiles/) directory holds the EQ settings shared by operating systems. [Ubuntu](ubuntu/README.md) uses PipeWire and WirePlumber with optional RNNoise. [Windows](windows/README.md) generates device-specific Equalizer APO filters. Both platforms support Ctrl+Alt+F10 and an optional PhoneBox output button.

| Profile | Preamp | Purpose |
| --- | ---: | --- |
| [Sennheiser HD 599 SE](profiles/sennheiser-hd599-se.json) | −6.2 dB | Ten AutoEq filters based on oratory1990 measurements. Flat bypasses both preamp and EQ. |
| [SADA V-196](profiles/sada-v196.json) | 0 dB | Three cuts at 335, 810 and 8400 Hz from a desk measurement. No deep bass boost. |
| [HyperX SoloCast](profiles/hyperx-solocast.json) | +3 dB | Warm speech at 15–20 cm, including a narrow 323 Hz hum cut. |

The speaker corrections and the microphone hum cut depend on the room. Listen before adopting them elsewhere. Thanks to [AutoEq](https://github.com/jaakkopasanen/AutoEq) and [oratory1990](https://www.reddit.com/r/oratory1990/wiki/index/) for the headphone reference.

### Profile format

Version 1 uses UTF-8 JSON. Match `id` to the file stem. Apply `preamp_db` once, followed by every entry in `filters` in array order. Each entry has `type`, `frequency_hz`, `gain_db` and `q`. Allowed types are `peaking`, `lowshelf`, `highshelf` and second-order `highpass`. Shelves use Q. The high-pass has zero gain in the file. Preserve fractional Q and the full Q of 24 at 323 Hz. Dynamics and denoising follow the EQ and belong to the platform implementation. Keep endpoint names, calibration recordings and local state outside this directory.

## Install

Follow the [Ubuntu instructions](ubuntu/README.md#install) or [Windows instructions](windows/README.md#install). The files in this directory are data. Updating a checkout does not change a running audio graph.

## Check

From the repository root, run `python3 -m json.tool audio/profiles/hyperx-solocast.json` to inspect a profile. Use the [Ubuntu checks](ubuntu/README.md#check) or [Windows checks](windows/README.md#check) for the corresponding setup.

## Uninstall

Use the [Ubuntu](ubuntu/README.md#uninstall) or [Windows](windows/README.md#uninstall) removal steps before deleting the checkout. The shared profiles have no background process.
