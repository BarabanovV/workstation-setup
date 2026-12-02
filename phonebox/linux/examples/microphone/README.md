# Microphone button for Ubuntu

## About

This button toggles Ubuntu’s default recording input. Green means the input is live. Red means it is muted. The button becomes unavailable when it loses contact with the PC. GNOME supplies the state, so changing mute on the PC updates the phone too. [Button HTML](widget.html) · [GNOME status handler](../../bin/mic-sync.py)

## Install

1. Set up the Ubuntu agent and connect the phone. From `phonebox/linux/`, run `python3 build.py`. [Ubuntu setup and dependencies](../../README.md#install)
2. Install `bin/mic-sync.py` into `~/.local/share/workstation-setup/phonebox/bin/` and `systemd/ws-phonebox-mic-sync.service` into `~/.config/systemd/user/`. Run `systemctl --user daemon-reload` and `systemctl --user enable --now ws-phonebox-mic-sync.service`. If a compatible service already publishes `ubuntu-mic`, use the existing service.
3. Preview the binding with `python3 bindings.py --mic-only`, then apply it with `python3 bindings.py --mic-only --apply`. The `ws11-mic` shortcut runs `wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle`.
4. In the page editor, import `build/microphone.page.json`. Choose **OK** to keep the HTML. If asked whether to replace all pages, choose **Cancel** to append the example. Save the changes.

## Check

Compare `wpctl get-volume @DEFAULT_AUDIO_SOURCE@` with the color and label on the phone. Mute and unmute from the phone, then do the same in Ubuntu Sound settings. Check both displays after each change and restore the initial state. [Test results](../../README.md#check)

## Uninstall

Delete the example page in the editor. The full panel shares the shortcut and status service. If you use the full panel, keep both. Otherwise, run `python3 bindings.py --mic-only --remove --apply` and disable the service you added with `systemctl --user disable --now ws-phonebox-mic-sync.service`.
