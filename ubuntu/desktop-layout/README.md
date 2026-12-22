# Secondary desktop layout

## About

Keep the primary display for work and move the GNOME panel to a second display. The optional [Workspace Islands package](../workspace-islands/) adds placement and switching for selected apps. Use Ubuntu 26.04 with GNOME Shell 50 on Wayland and Ubuntu Dock installed at its standard system path. The extension relies on internal Shell, Dock and Workspace Islands APIs. Recheck it after updates. This directory uses [GPL-2.0-or-later](LICENSE).

The example puts Telegram on the left and Slack on the right of workspace 1, maximizes Spotify on 2 and a YouTube web app on 3. Other apps keep their usual behavior. A normal Dock click or an optional PhoneBox shortcut selects the workspace before focusing the window. Modified clicks retain the normal Dock action. The layout uses window frames, so dragging a window later is fine. It does not create permanent tiling groups.

## Install

For app placement, first install and enable [Workspace Islands](../workspace-islands/README.md#install). Use at least three fixed secondary workspaces for the example. Disable any other extension that moves the panel or manages these windows. Save its previous settings. Existing custom installations should be reviewed separately.

Install missing dependencies as administrator.

```sh
sudo apt install git nodejs zip gnome-shell-ubuntu-extensions python3-gi
```

As your regular user, clone once or start in your existing checkout.

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/desktop-layout
config="$HOME/.config/workstation-setup/desktop-layout.json"
if [ ! -e "$config" ]; then install -Dm600 layout.example.json "$config"; fi
./build.sh && gnome-extensions install --print-uuid build/desktop-layout.zip
```

Edit the private copy in your home directory. With one secondary display, leave `connector` at `null`. With more, provide a connector from GNOME's Displays settings or `gdctl show`. An ambiguous or missing target returns the panel to the primary display and skips placement. Set `movePanel` to false to leave it alone. Use an empty `apps` object for the panel alone. Each app has a unique lowercase key, exact desktop IDs, optional window classes in the `classes` array, a one-based workspace and a position of `left`, `right` or `maximized`. Replace the example web app identifiers with yours. Keep private desktop IDs and profile names outside the repository.

After a fresh installation, sign out and back in when convenient. Enable the extension as yourself.

```sh
gnome-extensions enable desktop-layout@workstation-setup
```

To open the two chat apps at login, enable launch at login in each app or add their installed launchers in Ubuntu Startup Applications. Use one entry per application. The extension places windows when they appear. Reload the extension after changing its configuration.

For [PhoneBox](../../phonebox/linux/README.md#install), install the optional local command once. Check the destination first if you already use a custom handler.

```sh
install -Dm755 activate "$HOME/.local/libexec/workstation-setup/activate"
```

Merge the following entries into `window_commands` in your private PhoneBox `local.json`. The shortcut accepts only a configured app key in an unlocked session.

```json
{
  "telegram-window": ["~/.local/libexec/workstation-setup/activate", "telegram"],
  "spotify-window": ["~/.local/libexec/workstation-setup/activate", "spotify"],
  "youtube-window": ["~/.local/libexec/workstation-setup/activate", "youtube"]
}
```

## Check

```sh
gnome-extensions info desktop-layout@workstation-setup
journalctl --user -b -t gnome-shell --no-pager | grep -i desktop-layout
./activate telegram
./activate spotify
```

Expect ACTIVE and no extension errors. Confirm the panel appears on the chosen screen, both chat windows share the first workspace and the second command focuses Spotify after the slide. Check a normal Dock click, a modified click, the PhoneBox controls and disconnecting the display. Without a matching display or rule, activation fails and Dock keeps its normal behavior.

On Ubuntu 26.04.1 with GNOME Shell 50.1, an isolated Wayland session with two virtual displays and four synthetic GTK windows exercised panel placement, both halves, maximized windows, D-Bus switching and focus, disable, re-enable and removal. Node tests cover target selection and stale activation. Physical displays, login with real apps and taps on the phone still need verification on your setup.

## Uninstall

Remove only the shortcut mappings and login entries you added. As your regular user run the following, skipping the last line if you did not install the optional command.

```sh
gnome-extensions disable desktop-layout@workstation-setup
gnome-extensions uninstall desktop-layout@workstation-setup
unlink "$HOME/.local/libexec/workstation-setup/activate"
```

The panel returns to the primary display. Existing windows keep their positions. Restore any replaced extension or startup settings. The private configuration and logs remain. Workspace Islands has its own removal procedure.
