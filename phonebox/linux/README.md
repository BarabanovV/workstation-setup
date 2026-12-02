# Setup for Linux

## About

**Setup version:** 1.1 · **Tested on:** Ubuntu 26.04.1 LTS · **PhoneBox:** 0.9.32 · **Verified:** 2026-12-02

This landscape layout has three pages. The first puts the clock, player and everyday controls within reach. The second shows a calendar. The third shows which processes are using the PC. The reference setup used a Xiaomi Mi A3 running Android 11 and GNOME Shell 50.1 on Wayland.

![Home page with a four-tube clock, media card, application shortcuts and system metrics](preview.webp)

The preview renders the 1.1 widgets with sample data. The clock and calendar share the tube artwork and its silhouette mask. The supplied widgets use Russian labels. The Spotify shortcut uses the official white icon on the dark control strip. [Spotify brand assets](https://developer.spotify.com/documentation/design#using-our-logo)

| Block | What it does |
| --- | --- |
| [Clock](widgets/nixie-clock.html) | Four tubes show hours and minutes in the phone’s local time, in 24-hour format. A canvas draws the digits over the tube artwork. The colon lights for one second and goes dark for one second. With reduced motion enabled, it stays lit. |
| [Media card](widgets/media.html) | Remembers your choice of Spotify or YouTube. Shows the title, artist or channel, artwork, position and application volume. Spotify metadata comes from PhoneBox. Chrome exposes its active MPRIS session, which can switch to another open video. The volume control targets the application’s audio stream and becomes unavailable when the stream closes. The [media handler](bin/media_bridge.py) executes playback commands. |
| [Controls](widgets/controls.html) | The microphone shows the actual state of GNOME’s default input. Tap **H** to expand the HyperHDR modes. **Off** disables strip output, **Sync** returns to screen capture, and **Music** selects the music effect. The remaining buttons open Codex, two Chrome profiles, PyCharm, Telegram, Spotify and YouTube. |
| [Metrics](widgets/metrics.html) | PhoneBox supplies CPU and GPU load, RAM usage and inbound network traffic. Temperatures and remaining Codex quotas appear when the agent provides them. Missing readings appear as a dash. The portable layout shows quota reset times in the panel’s time zone. |
| [Calendar](widgets/calendar.html) | The tubes show today’s day and month. Use the arrows to browse months and tap the tubes to return to the current month. The calendar runs on the phone and requires no calendar account. |
| Processes | PhoneBox’s built-in process widget occupies the third page. The running OS supplies the process list. Tap the CPU or RAM sort control to change the order. |

The home page uses a 12 × 6 grid. The clock occupies 7 × 4 cells and the player 5 × 4. Below them, controls occupy 10 × 2 cells and metrics 2 × 2. [Widget positions and types](layout.json) · [All 23 shortcuts and their arguments](shortcuts.json)

## Install

### Import the pages

1. Install PhoneBox 0.9.32 on the PC and phone, pair them locally, and open the Ubuntu agent’s editor. Choose landscape orientation and six rows. The reference layout uses navigation dots at the bottom. [PhoneBox release](https://github.com/ersinkoc/phonebox/releases/tag/v0.9.32) · [Step-by-step installation](../../README.md#install)
2. From `phonebox/linux/`, run `python3 build.py`. The script uses the Python standard library to embed the supplied artwork and HTML. It writes `build/linux.pages.json` and `build/microphone.page.json`. You can build them before installing the agent.
3. In **Pages → Import**, select the three-page JSON file. In PhoneBox 0.9.32, **OK** in the first prompt keeps the custom HTML. In the second prompt, **Cancel** appends the pages. **OK** in that second prompt replaces every existing page. Check that the old pages and the three additions are listed. Importing the file twice appends a second copy. [Upstream import behavior](https://github.com/ersinkoc/phonebox/blob/v0.9.32/agent/PhoneBox.Agent/settings.html#L2606-L2634)
4. The home and calendar pages use the photo-frame background. For the supplied amber background, choose the folder source and a directory containing only the amber image. The agent shares its photo source across pages. To keep an existing photo library private and preserve its configuration, turn off the photo background on the two **new** pages before saving. [Amber background image](background/amber.png)
5. Save and open the new home page on the phone. The clock and calendar work as soon as the pages are loaded. Set up the desktop handlers below to enable the controls.

### Connection and display

Use `display.json` as a reference when setting the Display options. The page files to import are in `build/`. In the reference setup, USB opens the panel at desktop login. Paired Wi-Fi keeps an open panel connected when USB drops, and the app returns to USB when the cable comes back. If both connections disappear, PhoneBox releases the screen after 30 seconds. Android then applies its own screen timeout. On the tested phone the timeout was one minute and also applied after leaving the panel. Select your device and authorize the connection locally. Unlock a PIN-protected phone as usual. [Portable display settings](display.json)

### Desktop actions

The commands below assume a fresh workstation with a user-level `phonebox.service`. Microphone status requires the system Python, PyGObject and GNOME Shell’s Gvc library. Toggling mute uses WirePlumber’s `wpctl`. The media card uses Gio, PipeWire’s `pw-dump` and `pw-cli`, MPRIS and the agent’s Spotify integration. With a browser and Spotify both open, check that the built-in media widget can see Spotify.

For optional lighting, configure a local HyperHDR instance with screen capture and a music effect. The status handler needs the Soup 3.0 typelib. These handlers use the default PhoneBox and HyperHDR loopback addresses. Keep your local access policy in place and adapt the handler locally if your HyperHDR instance requires a different authorization method.

From `phonebox/linux/`, install the handlers and user services:

```sh
install -d "$HOME/.local/share/workstation-setup/phonebox/bin" "$HOME/.config/systemd/user"
install -m 0755 bin/*.py "$HOME/.local/share/workstation-setup/phonebox/bin/"
install -m 0644 systemd/*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now ws-phonebox-mic-sync.service ws-phonebox-media-sync.service
```

For a connected light strip, also run `systemctl --user enable --now ws-phonebox-hyperhdr-sync.service`. If existing services already publish compatible `ubuntu-mic`, `media-cards` or `skydimo-mode` values, keep one publisher per value. Media commands and their background service must use the same handler version and state directory so their seek tokens match.

**Spotify when two players are open.** The PhoneBox 0.9.32 Linux agent finds `playerctl` through its PATH. If its built-in card shows Chrome while Spotify is open, install Ubuntu’s `playerctl` package and use the supplied wrapper. It selects Spotify first and forwards the arguments to the system program. [Spotify-first wrapper](player-tools/playerctl) · [Upstream media reader](https://github.com/ersinkoc/phonebox/blob/v0.9.32/agent/PhoneBox.Agent/Unix/MediaMonitor.cs)

Run `install -D -m 0755 player-tools/playerctl "$HOME/.local/share/workstation-setup/phonebox/player-tools/playerctl"`. Prepend that directory to the **existing PATH of the user-level PhoneBox service**. For a fresh installation using a standard PATH, the following line can go in the `[Service]` section of a systemd user drop-in:

```ini
Environment="PATH=%h/.local/share/workstation-setup/phonebox/player-tools:/usr/local/bin:/usr/bin:/bin"
```

Reload the user units and restart the agent after editing the drop-in. With both players open, check the track title in the built-in card. Skip this step if Spotify already takes priority. To undo the change, remove the PATH override you added.

**Application buttons.** Codex and PyCharm use their pinned Ubuntu Dock icons when available. Other apps launch by their installed desktop IDs. YouTube opens the website by default and can be bound to an installed PWA. The reference workstation used a local window handler to switch to dedicated Telegram, Spotify and YouTube workspaces with an animation. Set `window_commands` to your own window handler to use a similar setup. Monitor selection and window placement rules live on each workstation.

Copy `local.example.json` to `~/.config/workstation-setup/phonebox/local.json`. On first installation, run `install -D -m 0600 local.example.json "$HOME/.config/workstation-setup/phonebox/local.json"`. If that file already exists, edit it in place. In `chrome_profiles`, enter the **directory names** of your Chrome profiles, taken from the last component of each profile path in `chrome://version`. [Local settings template](local.example.json)

To switch between open Chrome windows, the handler uses AT-SPI, Ubuntu Dock, the system `python3-libevdev` module and existing access to `/dev/uinput`. Pin Chrome among the first ten dock favorites. The handler uses the standard Super + number and Super + key-above-Tab shortcuts. If your workstation uses a different input policy, supply your own handler through `window_commands`.

```json
{
  "chrome_profiles": {"work": "YOUR_WORK_PROFILE_DIRECTORY", "personal": "YOUR_PERSONAL_PROFILE_DIRECTORY"},
  "desktop_ids": {"youtube-window": "YOUR_YOUTUBE_PWA.desktop"},
  "window_commands": {"telegram-window": ["/absolute/path/to/your-window-handler", "telegram"]}
}
```

Each `window_commands` entry contains a local executable and its arguments. The phone sends a registered shortcut ID. The agent uses a configured local command first, then the desktop ID. Focus behavior for an app opened by desktop ID depends on the app and window manager.

**Register shortcuts.** Run `python3 bindings.py` to preview the changes. A fresh agent should show 23 additions prefixed with `ws11-`. Run `python3 bindings.py --apply` to add them. The script checks the agent’s settings version when saving, skips matching shortcuts on subsequent runs, and stops on an ID conflict. To try one shortcut first, follow the [microphone example](examples/microphone/README.md).

## Check

On the phone, open all three pages. Check the clock, browse to another month and tap the tubes to return, then sort the process list. Mute and unmute from the phone while watching the default Ubuntu input. Change mute from the PC and watch the button. Restore the original state.

| Environment | Verification |
| --- | --- |
| Physical Mi A3 and Ubuntu, 2 December 2026 | In the active layout, phone taps muted and unmuted the input. Changing mute and unmute in Ubuntu changed the phone icon. WirePlumber and the phone display agreed at each step. The original state was restored. The final button order and both phases of the clock colon were also checked on the phone. |
| Reference Ubuntu panel, 30 November and 2 December 2026 | The phone displayed the process page and supported calendar navigation and return to the current month. Tests covered both media players, seeking and independent per-app volume. The workstation’s custom workspace rules focused Telegram, Spotify and YouTube. |
| Portable kit 1.1, 2 December 2026 | Both JSON files built successfully. The 0.9.32 importer appended the pages. An isolated instance of the actual agent saved the three pages and the sample alongside an existing page. HTML, types and coordinates survived readback. The first registration added 23 shortcuts and the second added zero. Removing the additions restored the original test configuration. Chromium checks covered the clock, calendar navigation, shortcuts, microphone status and media card. Seven media handler tests and player UI checks at three sizes passed. |
| Pending verification | A full installation on a second physical PC, another user’s machine-specific bindings, and the Windows layout each require separate tests. |

## Uninstall

Delete the imported pages in the editor. Preview `python3 bindings.py --remove`, then run `python3 bindings.py --remove --apply`. If you keep the standalone microphone page, restore its binding with `python3 bindings.py --mic-only --apply`.

For each service you added, run `systemctl --user disable --now NAME.service` with its installed unit name. Remove the corresponding unit files from your user systemd directory and run `systemctl --user daemon-reload`. The handlers are under `~/.local/share/workstation-setup/phonebox/bin/`, app bindings are under `~/.config/workstation-setup/phonebox/`, and media state is under `~/.local/state/workstation-setup/phonebox/media/`. Keep the microphone handler and service if you continue to use the single-page example.
