# Workspace Islands for GNOME Shell 50

## About

Keep both monitors’ workspace positions visible in the Activities button. The primary display comes first. Each additional display has its own label and dots. Moving focus to another application leaves all positions visible. With one display, the original single indicator returns.

![Primary monitor on workspace one of five and secondary monitor on workspace four of four](panel.png)

The screenshot uses two virtual monitors with example vendor labels. Real labels come from the monitors. Displays of the same brand can have identical labels.

| Control | Result |
| --- | --- |
| Hold Ctrl+Alt | Show live thumbnails near the bottom of the display under the pointer. Moving the pointer between screens moves the strip. |
| Press Left or Right while holding Ctrl+Alt | Switch only that display. The cycle includes GNOME’s last empty workspace when dynamic workspaces are on. |
| Release either modifier | Hide the strip. |
| Press arrows rapidly | Continue from the pending slide target. An active touchpad gesture keeps control of its own transition. |

The primary display uses GNOME’s native workspaces. Secondary displays use four virtual workspaces by default. The strip keeps the current and last workspaces visible, showing at most seven thumbnails. It checks the pointer and modifier state every 32 ms while unlocked and outside the overview. It does not save window images. The panel stays wherever GNOME or your panel extension puts it. Application placement and autostart rules are outside this package.

Thanks to @danielbernalo and the contributors to [Workspace Islands](https://github.com/danielbernalo/gnome-workspace-islands). This directory contains a [patch](extension.patch), [additional modules](src/) and [tests](tests/) for [v0.1.2](https://github.com/danielbernalo/gnome-workspace-islands/tree/8d99a01815ac345dfccc75361e766f23e66f5361). The thumbnail layout builds on the upstream window previews. This component uses [GPL-2.0-or-later](LICENSE).

## Install

Use Ubuntu with GNOME Shell 50 on Wayland, two displays and PaperWM disabled. These steps assume a fresh installation. The package shares the upstream extension ID. If Workspace Islands is already installed, preserve that installation and any local changes before deciding whether to replace it. The commands below refuse to overwrite it. An upstream update can replace the customization.

Check your session and keyboard settings as your regular user.

```sh
gnome-shell --version
echo "$XDG_SESSION_TYPE"
gsettings get org.gnome.mutter workspaces-only-on-primary
gsettings get org.gnome.mutter dynamic-workspaces
gsettings get org.gnome.desktop.wm.keybindings switch-to-workspace-left
gsettings get org.gnome.desktop.wm.keybindings switch-to-workspace-right
```

Record any settings you change. Workspace Islands requires **Workspaces on primary display only** in Settings → Multitasking. Choose **Dynamic workspaces** for the trailing empty desktop. The existing left and right workspace bindings should include Ctrl+Alt+Left and Ctrl+Alt+Right. If missing, assign them under Settings → Keyboard → View and Customize Shortcuts → Navigation. Other accelerators assigned to those same two actions also follow the pointer.

Install missing build dependencies with sudo on Ubuntu.

```sh
sudo apt install git libglib2.0-bin nodejs zip
```

Build and install as your regular user. The build downloads and checks the pinned upstream revision, applies the patch to a temporary copy, compiles the settings schema and runs the tests. The tests use Node.js with its built-in modules. No npm packages are needed.

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/workspace-islands
./build.sh && gnome-extensions install --print-uuid build/workspace-islands.zip
```

Expect `Ready: build/workspace-islands.zip` followed by `workspace-islands@danielbernalo.github.io`. The user installation goes under `~/.local/share/gnome-shell/extensions/` by default. Save your work, sign out, then sign back in so GNOME discovers the extension. Enable it once for this and future sessions.

```sh
gnome-extensions enable workspace-islands@danielbernalo.github.io
```

## Check

```sh
gnome-extensions info workspace-islands@danielbernalo.github.io
journalctl -b _COMM=gnome-shell -g 'workspace-islands:|workspace-previews:|workspace-panel:' -n 20 --no-pager
```

Look for `State: ACTIVE` and `workspace-previews: enabled`. The build deliberately reproduces two old failures before checking the fixes. A failed assertion stops the build.

1. Select different workspaces on the two screens. Move focus between windows. Both indicators should keep their positions.
2. Hold Ctrl+Alt on each display. Check that the strip follows the pointer, arrows change only the selected monitor and releasing either modifier closes the strip.
3. Switch left from the first primary workspace to the empty last one. Open a window there. Only the primary group should gain a dot.
4. Try several quick presses on the secondary screen. Its highlighted thumbnail and panel position should agree when the slide ends.

To inspect the secondary workspace count and popup setting, run `gnome-extensions prefs workspace-islands@danielbernalo.github.io`. Leave the workspace popup enabled for secondary thumbnails.

On 22 December 2026 the package was built on Ubuntu 26.04.1 with GNOME Shell 50.1 and Node.js 24.20.0. An isolated Wayland session with two virtual displays covered installation, activation, focus notification, workspace changes, a change in primary workspace count, thumbnail placement on both screens, disable, re-enable and removal. Pointer and modifier input for that test was simulated. The packaged build still needs a physical keyboard and multi-monitor login check. The tests use internal APIs from the pinned version.

## Uninstall

Disable this installation and remove it as your regular user.

```sh
gnome-extensions disable workspace-islands@danielbernalo.github.io
gnome-extensions uninstall workspace-islands@danielbernalo.github.io
```

The regular GNOME indicator and workspace shortcuts return. Restore any Multitasking or keyboard settings you changed during installation. If you kept a previous extension, reinstall your saved copy, sign out and back in, then enable it. These commands leave the source checkout, build output, settings and journal in place.
