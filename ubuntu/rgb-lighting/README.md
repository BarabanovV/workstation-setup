# Apply a private OpenRGB profile at login

## About

Use one saved OpenRGB profile for case lighting, graphics and memory. The helper validates the local detector list, rejects enabled plugins and hardware save, checks for running controllers and serializes its own runs. After OpenRGB runs, it checks the exact device counts in the output. A failed result can mean a partial change. It cannot undo a write already made by OpenRGB.

An optional OpenKraken adapter sets one supported ring to a warm static color. It checks the controller family and accessory layout before writing the frame. Leave it disabled on other equipment. Cooling, the LCD and motherboard power-off effects are outside this helper.

## Install

Use Ubuntu with a working user installation of [OpenRGB](https://openrgb.org/) providing `/usr/bin/openrgb`. Preserve the existing profile and startup settings first. Create and test your own profile in OpenRGB, save the zone sizes, restrict detection to verified controllers, disable plugins and leave hardware save off. Close OpenRGB after configuring it. Use the vendor or distribution setup for device access.

Install missing utilities as administrator.

```sh
sudo apt install git python3
```

As a regular user, clone once or start from your existing checkout.

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/rgb-lighting
dest="$HOME/.local/libexec/workstation-setup/rgb-lighting"
cfg="$HOME/.config/workstation-setup/rgb-lighting.json"
if [ ! -e "$dest" ]; then
    install -d "$dest"
    install -m644 lighting.py kraken.py "$dest/"
fi
if [ ! -e "$cfg" ]; then install -Dm600 profile.example.json "$cfg"; fi
```

Edit only the private JSON. Set `profile` to the saved name without its `.orp` suffix. List exactly the enabled keys under `Detectors.detectors` from your local `~/.config/OpenRGB/OpenRGB.json`. Set `devices` to the names and counts shown by the verbose profile loader. If you have two identical devices, use a count of 2. Keep the profile, `sizes.ors`, controller identifiers and logs on the machine.

A starting palette for static light is RGB (26, 18, 1) for a board logo, (13, 9, 0) for fans, (20, 13, 0) for graphics and (10, 7, 0) for memory. Adjust each zone independently. The optional `kraken` flag requires a compatible controller, the OpenKraken Python backend in `/usr/lib/openkraken` and working system liquidctl dependencies. Use it only with a single compatible device and no other owner of that channel.

## Check

Run the validation without touching the hardware.

```sh
/usr/bin/python3 -m unittest discover -s tests
/usr/bin/python3 "$HOME/.local/libexec/workstation-setup/rgb-lighting/lighting.py"
```

After validation succeeds, apply once as your regular user.

```sh
/usr/bin/python3 "$HOME/.local/libexec/workstation-setup/rgb-lighting/lighting.py" --apply
```

Confirm each zone visually. For automatic application, add the same command with the full absolute path in Startup Applications. Disable the previous OpenRGB startup entry first. At the next login check the lights and inspect `journalctl --user -b` locally for errors. Avoid sharing raw logs.

The original setup used Ubuntu 26.04.1, OpenRGB 1.0rc3.1 and OpenKraken 0.5.1. The portable version was checked with synthetic profiles, simulated lighting controllers and a local preflight. There was no live lighting write during packaging.

## Uninstall

Remove the startup entry you added, restore the previous one and load your previous color profile in OpenRGB. No background service is installed. Remove just these files as your regular user if you created them here.

```sh
dest="$HOME/.local/libexec/workstation-setup/rgb-lighting"
unlink "$dest/lighting.py"
unlink "$dest/kraken.py"
```

Keep your private JSON, OpenRGB files and logs for recovery.
