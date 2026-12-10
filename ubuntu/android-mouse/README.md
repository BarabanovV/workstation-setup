# Android mouse from the Ubuntu screen edge

## About

**Experimental 0.1, controller revision 20.** Move the PC mouse to the bottom-right edge of the primary monitor, in the gap after Ubuntu Dock. The pointer is handed to Android over authorized USB. This is independent of PhoneBox and works at the Android mouse-input level.

A ruler appears in the bottom 24 logical pixels to the right of Ubuntu Dock. Its line sits 13 logical pixels above the bottom and has five ticks. A green arrow previews the landing position and tracks outgoing motion immediately. After 100 ms without horizontal motion, the service corrects the arrow using the measured Android position. Upward motion triggers a separate top-edge check. The Android icon above the right endpoint changes from gray to green when Android takes control. Both disappear on return.

Entry geometry is refreshed when GNOME startup finishes and when Ubuntu Dock becomes active, including when the dock loads after this extension. Destroyed dock actors are detached before later cleanup or rebinding.

The entry region is twelve logical pixels high and starts six pixels after the dock. The right margin is 341 logical pixels (about 512 physical pixels at 150% scale), capped at half the available gap on narrower screens. After a 55 ms dwell, the service prepares USB while the desktop still controls the mouse. Leaving the strip cancels entry. The horizontal position within the strip maps to the same fraction of the Android display, 32 pixels below its top. Monitor and dock geometry account for scaling. Dragging, the GNOME overview, the locked session or a missing target monitor prevent entry.

**Return by moving to the top of the Android screen, or press Escape.** The desktop pointer returns just above the entry strip at the horizontal fraction where it left Android. Escape restores the entry position instead. Re-entry is suppressed for 300 ms. Escape is registered independently with Mutter, outside the modal event handler. If no input is forwarded for two seconds after startup, the session is released. Heartbeats cannot extend the hard capture deadline: explicit tests last three seconds, normal experimental sessions default to thirty seconds, with a configurable maximum of sixty. These limits are retained while the feature is experimental. Only mouse input is forwarded; keyboard typing is held during the handoff until return.

Tested components: Ubuntu 26.04.1, GNOME Shell 50.1 on Wayland, Ubuntu Dock, Python 3.14.4, scrcpy 5.0.1, and a Xiaomi Mi A3 with Android 11. The owner found the current handoff satisfactory in initial use. A fresh login with revision 17 remains untested. The previous prototype blocked input; it was disabled and the owner confirmed recovery. Its global cursor-visibility inhibition removed pointer focus. The current controller uses a native GNOME modal container and an invisible cursor style, preserving pointer event delivery.

The user service starts the installed scrcpy server only on demand. Video, audio and clipboard synchronization are disabled. The virtual mouse is removed on return; an idle server is closed after five minutes. Only this component's Android process, temporary file and ADB forward are removed. A shared ADB server is retained. No root privileges or access to the physical mouse's input node are needed.

The first relative report assumes a newly created mouse starts at the center with unit gain. The service reads the logical size from the internal display viewport and tracks the unique translated Sprite surface from SurfaceFlinger's diagnostic output. The arrow hotspot offset of ten pixels on both axes was measured on the Mi A3 at the default pointer speed. Different pointer themes, scaling, another connected mouse or a different Android build may affect placement. At top-edge return the service releases buttons and sends a short downward motion before removing the mouse. This cancels the pending Android system bar hover on the tested phone. Return positioning uses the measured Android coordinates, including acceleration. Unknown or ambiguous pointer surfaces fail closed and return to Ubuntu. It is an internal Android format, verified only on the stated phone/version. The handler retains only pointer coordinates; full dumps, application contents and keyboard input are not logged.

The existing [scrcpy 5.0.1 server](https://github.com/Genymobile/scrcpy/tree/v5.0.1) is licensed upstream under [Apache 2.0](https://github.com/Genymobile/scrcpy/blob/v5.0.1/LICENSE); its binary is not redistributed here. [Mouse support](https://github.com/Genymobile/scrcpy/blob/v5.0.1/doc/mouse.md) · [Control protocol](https://github.com/Genymobile/scrcpy/blob/v5.0.1/app/src/control_msg.c)

## Install

Use the current Ubuntu GNOME desktop session. Enable Android USB debugging and accept this computer's authorization on the unlocked phone. The handler requires working `/dev/uhid` access for the Android shell. Pairing state and USB serials belong only in the local configuration.

Obtain this repository and run the component's commands from its directory:

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/android-mouse
```

If Python's `gi.repository.Gio` is unavailable, install the Ubuntu dependency using sudo:

```sh
sudo apt install python3-gi
```

Use a permanent copy of the official scrcpy **5.0.1** Linux x86-64 bundle. If you already have that version, reuse its `adb` and `scrcpy-server` files. For a new copy, these commands run as your regular user:

```sh
curl --fail --location --output /tmp/scrcpy-linux-x86_64-v5.0.1.tar.gz https://github.com/Genymobile/scrcpy/releases/download/v5.0.1/scrcpy-linux-x86_64-v5.0.1.tar.gz
printf '%s\n' '9f969d30cc574816077edecda65719c1c70b0aee1df1ba5fa00779ac07b8fd6e  /tmp/scrcpy-linux-x86_64-v5.0.1.tar.gz' | sha256sum --check
install -d "$HOME/.local/share"
tar -xzf /tmp/scrcpy-linux-x86_64-v5.0.1.tar.gz -C "$HOME/.local/share"
```

If you use another architecture, obtain its compatible 5.0.1 build from upstream and verify it separately. The control protocol is pinned to 5.0.1. Use the same ADB server as your existing phone integration; do not kill that server to install this component. [Official release](https://github.com/Genymobile/scrcpy/releases/tag/v5.0.1)

Install the files as your regular user. For an upgrade, return to Ubuntu with Escape and back up this component's existing files first. Install both the service code and extension together. The restart below loads the new service methods. Use the activation step below to load revision 20 in the current desktop session.

```sh
install -d "$HOME/.local/share/workstation-setup/android-mouse/bin" "$HOME/.config/systemd/user" "$HOME/.config/workstation-setup" "$HOME/.local/share/gnome-shell/extensions/android-mouse@workstation-setup"
install -m 0755 bin/android_mouse.py "$HOME/.local/share/workstation-setup/android-mouse/bin/"
install -m 0644 extension/*.js extension/metadata.json "$HOME/.local/share/gnome-shell/extensions/android-mouse@workstation-setup/"
install -m 0644 activate.js "$HOME/.local/share/gnome-shell/apply-android-mouse-v20.js"
install -m 0644 systemd/ws-android-mouse.service "$HOME/.config/systemd/user/"
if [ ! -e "$HOME/.config/workstation-setup/android-mouse.json" ]; then
    install -m 0600 local.example.json "$HOME/.config/workstation-setup/android-mouse.json"
fi
```

Edit `~/.config/workstation-setup/android-mouse.json`. Set `adb` and `server` to the permanent absolute paths of `adb` and `scrcpy-server`, and set `serial` to your authorized USB phone from `adb devices -l`. A corresponding row must show `device` and `usb:`. Set `monitor_connector` to the intended primary monitor's connector. The example uses `DP-2`; adapt it locally. `speed` scales mouse motion, with 1 as the default. Keep the file private and outside Git.

```sh
systemctl --user daemon-reload
systemctl --user restart ws-android-mouse.service
```

For the first activation without logging out, open **Alt+F2 → lg → Enter** and run this in Looking Glass, then press Escape to close the console:

```js
await (await import('file://' + (await import('gi://GLib')).default.get_user_data_dir() + '/gnome-shell/apply-android-mouse-v20.js')).apply()
```

The apply helper enables only this extension and preserves the other enabled extensions. With the example configuration, automatic entry stays off until you enable it explicitly. Normal GNOME extension loading is used on subsequent logins. Replacing JavaScript files does not hot-reload an already imported module; use a new module revision or a later login when updating a loaded experimental build.

## Check

Run from this component directory:

```sh
python3 -m unittest discover -s tests -v
node tests/check_shell.cjs
python3 "$HOME/.local/share/workstation-setup/android-mouse/bin/android_mouse.py" status
journalctl --user -u ws-android-mouse.service -n 30 --no-pager
```

Node.js is a test dependency only. Read the GNOME state separately:

```sh
gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell/Extensions/AndroidMouse --method org.gnome.Shell.Extensions.AndroidMouse.GetStatus
```

The initial `armed` and `active` fields should be false. `region` should occupy the last twelve logical rows of the configured primary monitor, to the right of the dock. With automatic entry off, hovering there does nothing.

First probe Escape without a modal input grab:

```sh
gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell/Extensions/AndroidMouse --method org.gnome.Shell.Extensions.AndroidMouse.ProbeEscape
```

Press Escape within three seconds. GetStatus must show an increased `escapes` count and `active: false`. If this fails, do not test capture.

For a bounded live test, install the external release timer before calling Test. It disables only this extension after three seconds, independently of the event handler and the two internal deadlines:

```sh
task_release_unit="ws-android-mouse-test-release-$(date +%s%N)"
systemd-run --user --collect --unit="$task_release_unit" --on-active=3s --timer-property=AccuracySec=100ms --timer-property=RemainAfterElapse=no /usr/bin/gnome-extensions disable android-mouse@workstation-setup
gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell/Extensions/AndroidMouse --method org.gnome.Shell.Extensions.AndroidMouse.Test
```

Verify motion, a harmless left click, wheel scrolling and Escape. In another bounded test, move down on Android and then to its top: both service and GNOME must report `active: false`, with no Escape needed. Confirm normal PC input after every test. Service state alone does not establish a working handoff.

After those checks, re-enable the passive extension and enable entry for the current session:

```sh
gnome-extensions enable android-mouse@workstation-setup
gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell/Extensions/AndroidMouse --method org.gnome.Shell.Extensions.AndroidMouse.SetEnabled true
```

Approach the marked strip from above. Check that the arrow follows horizontal motion before capture and that the far right corner stays available to Ubuntu. Move into the bottom twelve rows inside the marked span. Confirm the full cycle with the physical mouse and check that dock interaction, ordinary applications and PhoneBox remain usable. SetEnabled changes only the current session. Use the same command with `false` to disable entry immediately.

### Start automatically after login

After accepting the behavior, edit `~/.config/workstation-setup/android-mouse.json` and set `auto_enter` to `true`, preserving the other fields. Enable the installed service and extension as your regular user:

```sh
systemctl --user enable --now ws-android-mouse.service
gnome-extensions enable android-mouse@workstation-setup
```

Both the private flag and enabled service are needed. Changing the JSON takes effect when the controller is recreated or at the next login. After the next normal login, `systemctl --user is-enabled ws-android-mouse.service` should print `enabled`, and `is-active` should print `active`. The GNOME GetStatus command above should report `version: 20`, `armed: true` and a populated `region` after Ubuntu Dock appears. Repeat the physical entry and return checks; these status fields alone do not prove the full cycle. `capture_seconds` defaults to 30 and is limited to 3–60.

For emergency release from a separate terminal:

```sh
gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell/Extensions/AndroidMouse --method org.gnome.Shell.Extensions.AndroidMouse.Leave
gnome-extensions disable android-mouse@workstation-setup
systemctl --user stop ws-android-mouse.service
```

**Revision 20, 10 December 2026.** Motion is sent without the previous 8 ms batching timer. Fractional remainders are retained. The phone filters the diagnostic output to pointer layers. A simulated stream of 120 events spaced 7.99 ms apart produced 120 reports instead of 60 with the same total displacement. A direct service test on the Mi A3 verified horizontal movement and top-edge release without grabbing desktop input. Perceived smoothness and a new login remain unverified.

**Revision 19, 10 December 2026.** On Ubuntu 26.04.1 with GNOME Shell 50.1, synthetic motion showed and dismissed the preview without capture. A separate three-second bounded test with the Mi A3 confirmed horizontal marker updates and release through the phone top. Physical mouse entry and a new login remain unverified.

**Revision 18, 4 December 2026.** A bounded GNOME test reported the same 36 × 36 icon bounds during connection and active control. Escape released the mouse on both sides and cleared the icon. No fresh login was tested.

**Revision 17, 4 December 2026.** Test entry from both sides of the strip, move horizontally across Android, then return through the top. Check the corresponding desktop position and watch for transient system bars for two seconds. Verify Escape separately. Thirteen Python tests and the Node checks passed. Two of three bounded GNOME runs with synthetic motion and a physical Mi A3 returned at the expected horizontal position. In the third, the sampled position was 19 logical pixels left of the expected point. Neither system bar appeared in the three post-return compositor samples. The owner reported satisfactory initial use. A fresh login is still untested.

**Recorded checks, 3 December 2026:** eleven Python checks and the JavaScript lifecycle/geometry checks passed. On the real GNOME desktop, the independent Escape probe and Escape during capture succeeded. Mouse movement, left down/up and wheel events reached Android; Android's input reader reported left-button state 1 while held. Moving to the phone top released both sides without Escape. A complete automatic entry through the right-hand strip and return through the phone top succeeded using synthetic host mouse events, with the desktop pointer restored above the strip. Each desktop test had an external three-second disable timer. On isolated D-Bus with the real phone, continuous heartbeats could not prevent the hard deadline at 3.04 seconds or the no-input release at 2.03 seconds. Revision 13 placed the hint at (2207, 1374), size 337 × 38, above the actual entry strip at y=1428 on the reference display. The native test confirmed the new text and Escape release on both sides. An isolated installation/removal preserved private settings and unrelated PhoneBox files. The owner then accepted the core behavior with the physical mouse. Revision 11 preserves fractional motion across events instead of rounding each scaled event separately: twenty diagonal movements of (0.4, 0.8) now total (8, 16), rather than losing horizontal motion. A bounded native desktop measurement recorded a median D-Bus round trip of 1.48 ms, a 95th percentile of 2.28 ms and no accumulated command backlog. These timings do not measure display latency. Fine-motion acceptance, long-term responsiveness and fresh-login behavior remain pending.

**Startup correction, 4 December 2026:** a real post-reboot session exposed a missing entry region when the extension loaded before Ubuntu Dock. Regression checks now cover late dock availability, startup completion and cleanup after dock destruction. They failed before the correction and passed afterward. Re-enabling the installed extension restored the armed state and region from the private configuration. A bounded native cycle with a prewarmed USB transport completed entry, motion and top-edge return. The reference user's service and private `auto_enter` setting were enabled; the portable example still defaults to manual acceptance. A further full login or reboot after this correction remains untested.

## Uninstall

Return with Escape first, then disable only this component:

```sh
gnome-extensions disable android-mouse@workstation-setup
systemctl --user disable --now ws-android-mouse.service
rm -f "$HOME/.config/systemd/user/ws-android-mouse.service"
systemctl --user daemon-reload
rm -rf "$HOME/.local/share/gnome-shell/extensions/android-mouse@workstation-setup"
rm -f "$HOME/.local/share/gnome-shell/apply-android-mouse-v20.js"
rm -f "$HOME/.local/share/gnome-shell/apply-android-mouse-v19.js"
rm -f "$HOME/.local/share/gnome-shell/apply-android-mouse-v18.js"
rm -f "$HOME/.local/share/gnome-shell/apply-android-mouse-v17.js"
rm -f "$HOME/.local/share/gnome-shell/apply-android-mouse-v15.js"
rm -rf "$HOME/.local/share/workstation-setup/android-mouse"
```

Keep `~/.config/workstation-setup/android-mouse.json` and the user journal by default. Delete that JSON separately only to discard the private USB settings. Retain the scrcpy/ADB bundle if other integrations use it. PhoneBox and its configuration are independent.
