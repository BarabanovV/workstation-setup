# Send to Android

## About

Choose files or paste a link into a small GTK window. GNOME Bluetooth handles the transfer. Text arrives as a UTF-8 file. The temporary file lives in a private directory until the sender exits. The phone must support Bluetooth file reception. This tool sends from Ubuntu to the phone. For the other direction, use Android's sharing menu with a compatible receiver such as [Scotty](https://github.com/scottydev40/Scotty).

## Install

On Ubuntu with GNOME, turn on Bluetooth and pair the device in Settings. Install missing packages as administrator.

```sh
sudo apt install git gnome-bluetooth-sendto python3-gi gir1.2-gtk-3.0
```

As your regular user, clone once or enter the component directory in your checkout.

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/android-share
./install.sh
```

By default the sender asks you to choose the device. To target one paired phone, enter its Bluetooth address privately at the prompt in Bash. This is optional. Leave the device file outside Git.

```bash
device="$HOME/.config/workstation-setup/android-share/device"
mkdir -p "$(dirname "$device")"
read -rs -p "Paired device address " address
(umask 077; printf '%s\n' "$address" > "$device")
unset address
```

## Check

```sh
/usr/bin/python3 -m unittest discover -s tests
"$HOME/.local/libexec/workstation-setup/android-share" --text "Bluetooth check"
```

Open **Send to Android** from the app grid for interactive use. Accept on the phone and check the contents of `message.txt`. Repeat with a harmless file. Check `journalctl --user -b` locally for launcher errors. Avoid sharing logs containing device addresses.

The original fixed-device version transferred files, links and text on Ubuntu 26.04.1. The portable version was checked with a temporary home and a simulated sender, including cancellation and file removal. Confirm device selection and receipt on your phone.

## Uninstall

Close the transfer window and remove the two installed files as your regular user.

```sh
unlink "$HOME/.local/libexec/workstation-setup/android-share"
unlink "$HOME/.local/share/applications/workstation-android-share.desktop"
```

Pairing, transfers and the private device preference remain. To return to the chooser, remove only `~/.config/workstation-setup/android-share/device`.
