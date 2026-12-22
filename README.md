# workstation-setup

## About

Reproducible components for a personal workstation. The PhoneBox setup turns a spare Android phone into a desk panel: a clock, media controls, microphone status and system metrics, with a calendar and process list on separate pages. Each operating system keeps its own layout and shortcuts. An independent experimental Ubuntu component hands the mouse to Android from the screen edge.

Thank you to the creator and contributors of **PhoneBox** for the Android app, desktop agent, editor and widget system. This repository supplies the layouts, artwork, action handlers and setup instructions. Each operating system has its own setup version and test record. [Original PhoneBox project](https://github.com/ersinkoc/phonebox)

The [MIT license](LICENSE) covers this project’s original scripts, layouts and documentation except for [Workspace Islands](ubuntu/workspace-islands/LICENSE) and the [secondary desktop layout](ubuntu/desktop-layout/LICENSE), which use GPL-2.0-or-later. Third-party product names and logos, including the icons shown in the preview, belong to their respective owners. PhoneBox has its own [upstream license](https://github.com/ersinkoc/phonebox/blob/v0.9.32/LICENSE).

| Setup | Status |
| --- | --- |
| [Restore Ubuntu](ubuntu/README.md) | Installation order and checks for GNOME, audio, lighting and Android. |
| [Secondary desktop layout](ubuntu/desktop-layout/) | Move the panel, place apps by workspace and switch from Ubuntu Dock or PhoneBox. |
| [Audio profiles](audio/README.md) | HD 599 SE, SADA V-196 and SoloCast on [Ubuntu](audio/ubuntu/README.md) and [Windows](audio/windows/README.md). Both support device-specific EQ, output switching and an optional PhoneBox button. |
| [Setup for Linux](phonebox/linux/README.md) | Linux 1.4 adds [SkyDimo on GNOME Wayland](phonebox/linux/skydimo/README.md) with screen sync and two music modes. Three pages, 25 actions and Russian labels. |
| [Windows desktop session](windows/desktop-layout/README.md) | Restore window positions and start optional PhoneBox, Wallpaper Atlas and Skydimo helpers from one sign-in task. Includes a Telegram and Spotify layout. |
| [Setup for Windows](phonebox/windows/README.md) | Windows 1.3.0 speeds up SkyDima switching, adds microphone status in the tray and finds Chrome across virtual desktops. |
| [Microphone button for Ubuntu](phonebox/linux/examples/microphone/README.md) | A single-page example that also reflects changes made on the PC. |
| [Перерывы · GNOME break timer](ubuntu/break-panel/README.md) | GNOME Shell 50 extension with a full movement countdown on the secondary display, eye breaks and timed pauses. Russian interface. |
| [Workspace Islands for GNOME](ubuntu/workspace-islands/README.md) | Separate workspace indicators for each monitor, Ctrl+Alt thumbnails and circular switching under the pointer. Tested on Ubuntu 26.04.1 with GNOME Shell 50.1. |
| [Android mouse from Ubuntu](ubuntu/android-mouse/README.md) | Experimental: bottom-right entry to Android, top-edge/Escape return. Bounded live input and release checks passed; the owner accepted the core handoff. Fine-motion tuning and fresh-login acceptance remain separate checks. |

## Install

For a fresh Ubuntu desktop, start with the [Ubuntu restoration guide](ubuntu/README.md#install). The steps below install the PhoneBox panel.

1. **Connect the phone.** If it already displays a panel from your Ubuntu PhoneBox 0.9.32 agent, continue with step 2. For a new setup, enable USB debugging on Android, connect a USB data cable and authorize the PC on the phone. Download the official `setup.sh` and run `bash ./setup.sh --version 0.9.32` from its download directory as your regular user. Choose to install the Android app and start the agent at login. Open `http://127.0.0.1:8765` on the PC. [PhoneBox 0.9.32 installer](https://raw.githubusercontent.com/ersinkoc/phonebox/v0.9.32/setup.sh) · [Upstream setup guide, including Wi-Fi pairing](https://github.com/ersinkoc/phonebox/blob/v0.9.32/docs/SETUP.md)

2. **Build the pages.** Open a terminal in the root of your downloaded or cloned copy of this repository. You need Python 3. Run the remaining commands from `phonebox/linux/`.

   ```sh
   cd phonebox/linux
   python3 build.py
   ```

3. **Import the layout.** Select landscape orientation in the editor. Under **Pages → Import**, choose `build/linux.pages.json`. The first prompt asks whether to keep the custom HTML. Choose **OK**. If a second prompt asks whether to replace all existing pages, choose **Cancel** to append the new ones. If you already use a personal photo library, turn off photo backgrounds on the two added pages before saving. Review the page list and choose **Save**. [Page import and amber background](phonebox/linux/README.md#import-the-pages)

4. **Connect the controls.** On a fresh Ubuntu GNOME setup, install the handlers and start the user services for the microphone and media card. If you already have handlers publishing PhoneBox status, check which services to reuse first. [Dependencies, Chrome profiles and optional SkyDimo lighting](phonebox/linux/README.md#desktop-actions)

   ```sh
   install -d "$HOME/.local/share/workstation-setup/phonebox/bin" "$HOME/.config/systemd/user"
   install -m 0755 bin/*.py "$HOME/.local/share/workstation-setup/phonebox/bin/"
   install -m 0644 systemd/*.service "$HOME/.config/systemd/user/"
   systemctl --user daemon-reload
   systemctl --user enable --now ws-phonebox-mic-sync.service ws-phonebox-media-sync.service
   python3 bindings.py
   ```

   The last command previews the shortcuts to add. A fresh installation shows 25. Review the list, then run `python3 bindings.py --apply`. Set your two Chrome profile directories and any custom app bindings using the Ubuntu guide above.

## Check

- Open the first imported page on the phone. The clock should show the phone’s local time. On the calendar page, move forward one month and tap the lamps to return to the current month.
- Tap the microphone button and check the default input in Ubuntu Sound settings. Change mute in Ubuntu and confirm that the button’s color and label update on the phone. Restore the microphone to its original state. [What was tested](phonebox/linux/README.md#check)

## Uninstall

Remove the imported pages in the editor. From `phonebox/linux/`, preview shortcut removal with `python3 bindings.py --remove`, then run `python3 bindings.py --remove --apply`. Follow the Ubuntu guide to remove the services you added or retain the standalone microphone example. [Ubuntu cleanup instructions](phonebox/linux/README.md#uninstall)

[How the phone and agents work together](phonebox/README.md) · [Machine-readable Ubuntu layout](phonebox/linux/layout.json)
