# Setup for Linux

## About

**Setup version:** 1.4 · **Tested on:** Ubuntu 26.04.1 LTS · **PhoneBox:** 0.9.32 · **Verified:** 2026-12-04

This landscape layout has three pages. The first puts the clock, player and everyday controls within reach. The second shows a calendar. The third shows which processes are using the PC. The reference setup used a Xiaomi Mi A3 running Android 11 and GNOME Shell 50.1 on Wayland.

![Home page with a four-tube clock, media card, application shortcuts and system metrics](preview.webp)

The preview renders the 1.2 widgets with sample data; version 1.3 also adds a bookmark button beside the YouTube transport controls. The clock and calendar share the tube artwork and its silhouette mask. The supplied widgets use Russian labels. The Spotify shortcut uses the official white icon on the dark control strip. [Spotify brand assets](https://developer.spotify.com/documentation/design#using-our-logo)

The home and calendar pages can use the same flowing amber background as Windows 1.1.1: three pools of light drift and merge over a 60-second loop at 20 fps. It is an animated WebP played by the phone’s existing photo background, with no background process or widget changes. A static amber wallpaper can fill the page while PhoneBox loads the animation on first entry. [Animated background](background/amber-flow.webp) · [Static fallback](background/amber.png)

| Block | What it does |
| --- | --- |
| [Clock](widgets/nixie-clock.html) | Four tubes show hours and minutes in the phone’s local time, in 24-hour format. A canvas draws the digits over the tube artwork. The colon lights for one second and goes dark for one second. With reduced motion enabled, it stays lit. |
| [Media card](widgets/media.html) | Remembers your choice of Spotify or YouTube. Shows the title, artist or channel, artwork, position and application volume. YouTube has backward/forward buttons for five-second jumps; rapid taps accumulate, and jumps are disabled when seeking is unavailable. Spotify metadata comes from PhoneBox. The YouTube card accepts Chrome media only when its page URL identifies YouTube or its title matches a YouTube window in the same Chrome process. Unverified media is hidden and all YouTube controls are disabled. The volume control targets the application’s audio stream and becomes unavailable when the stream closes. The [media handler](bin/media_bridge.py) executes playback commands. |
| [Controls](widgets/controls.html) | The microphone shows the actual state of GNOME’s default input. Tap the SkyDimo logo for **Off**, **Sync**, **Music ↑** and **Music →**. The music bars grow upward or to the right with playback volume. The remaining buttons open Codex, two Chrome profiles, PyCharm, Telegram, Spotify and YouTube. |
| [Metrics](widgets/metrics.html) | PhoneBox supplies CPU and GPU load, RAM usage and inbound network traffic. Temperatures and remaining Codex quotas appear when the agent provides them. Missing readings appear as a dash. The portable layout shows quota reset times in the panel’s time zone. |
| [Calendar](widgets/calendar.html) | The tubes show today’s day and month. Use the arrows to browse months and tap the tubes to return to the current month. The calendar runs on the phone and requires no calendar account. |
| Processes | PhoneBox’s built-in process widget occupies the third page. The running OS supplies the process list. Tap the CPU or RAM sort control to change the order. |

The home page uses a 12 × 6 grid. The clock occupies 7 × 4 cells and the player 5 × 4. Below them, controls occupy 10 × 2 cells and metrics 2 × 2. [Widget positions and types](layout.json) · [All 25 shortcuts and their arguments](shortcuts.json)

**Remember a YouTube moment.** The bookmark button saves the current video and playback second to a private Markdown note. One file per video contains its title, channel and timestamped links; repeated taps at the same second do not duplicate the entry. `index.md` lists the saved videos. Notes are ordinary files you can annotate or use with a notes application. This first version saves links, not transcripts. It requires the dedicated YouTube process described below. [Bookmark setup and limits](#optional-youtube-moment-bookmarks)

## Install

### Import the pages

1. Install PhoneBox 0.9.32 on the PC and phone, pair them locally, and open the Ubuntu agent’s editor. Choose landscape orientation and six rows. The reference layout uses navigation dots at the bottom. [PhoneBox release](https://github.com/ersinkoc/phonebox/releases/tag/v0.9.32) · [Step-by-step installation](../../README.md#install)
2. From `phonebox/linux/`, run `python3 build.py`. The script uses the Python standard library to embed the supplied artwork and HTML. It writes `build/linux.pages.json` and `build/microphone.page.json`. You can build them before installing the agent.
3. In **Pages → Import**, select the three-page JSON file. In PhoneBox 0.9.32, **OK** in the first prompt keeps the custom HTML. In the second prompt, **Cancel** appends the pages. **OK** in that second prompt replaces every existing page. Check that the old pages and the three additions are listed. Importing the file twice appends a second copy. [Upstream import behavior](https://github.com/ersinkoc/phonebox/blob/v0.9.32/agent/PhoneBox.Agent/settings.html#L2606-L2634)
4. The home and calendar pages use the photo-frame background. For the supplied flowing amber background, put `background/amber-flow.webp` in a permanent folder of its own. Note the previous photo source and folder, then select the new folder in the agent and save. Both pages use **Photo background** with **Dim** at **0%**. Reopen PhoneBox on the phone to refresh its photo list. The agent shares its photo source across pages and photo widgets. To keep an existing photo library private and preserve its configuration, turn off the photo background on the two **new** pages before saving. [Animated background](background/amber-flow.webp) · [Static alternative](background/amber.png)
5. To avoid a blank background while a page's animation loads, first save any existing global wallpaper. Under **Display → Wallpaper**, upload `background/amber.png`, set **Dim** to **0%** and **Blur** to **0**. Keep the animated photo backgrounds enabled on the home and calendar pages. The static wallpaper stays behind all pages, including the process list. It does not replace the animation. This is optional if you already use another wallpaper.
6. Save and open the new home page on the phone. The clock and calendar work as soon as the pages are loaded. Set up the desktop handlers below to enable the controls.

### Update the lighting controls from 1.3 to 1.4

Keep the existing pages and media handlers. Back up the controls HTML and the old light handler. Follow the [SkyDimo guide](skydimo/README.md) first. Disable the old lighting publisher if installed. From the Linux setup directory, rebuild the pages and copy the new handler.

```sh
python3 build.py
install -m 0755 bin/light-mode.py "$HOME/.local/share/workstation-setup/phonebox/bin/"
python3 bindings.py
```

A stock 1.3 installation should show two new actions, `ws11-skydimo-vertical` and `ws11-skydimo-horizontal`. Apply with `python3 bindings.py --apply`. In the editor, replace the controls widget HTML with the **embedded** HTML from the newly built Ubuntu Home page. The source widget contains asset placeholders. Remove the obsolete `ws11-skydimo-music` shortcut after checking both music buttons. Revert by restoring the backed-up widget and handler, the 1.3 music binding and your previous lighting service.

### Update the media card from Linux 1.1 or 1.2

Keep the current pages, shortcut IDs, local settings and private browser data. Back up the current media HTML and handlers. Copy `bin/media_bridge.py`, `bin/youtube-app.py`, `bin/youtube_bookmarks.py` and `bin/youtube_sessions.py` to the handler directory used by your existing media service. Preserve a customized state path consistently in all media commands and the publisher. In the page editor, replace only the existing media widget’s HTML with `widgets/media.html`; its existing `ws11-` bindings are unchanged. Run `python3 bindings.py` and review the one new bookmark action, then `python3 bindings.py --apply`. Reopen PhoneBox on the phone and check the five-second and bookmark buttons. Restart only your existing media publisher if you updated its Python handler; keep one publisher running. Do not import a second copy of the complete pages just to update this card.

The animated background and dedicated YouTube process can be enabled separately using the steps below. Before changing the photo source or a desktop entry, preserve its previous value for rollback.

### Connection and display

Use `display.json` as a reference when setting the Display options. Page navigation is manual: set **Idle return** to **Never** (`idleReturnSec: 0`) and leave per-page idle timers disabled. The selected calendar or process page stays open without the “Nobody around” countdown or an automatic return to Home. The page files to import are in `build/`. In the reference setup, USB opens the panel at desktop login. Paired Wi-Fi keeps an open panel connected when USB drops, and the app returns to USB when the cable comes back. If both connections disappear, PhoneBox releases the screen after 30 seconds. Android then applies its own screen timeout. On the tested phone the timeout was one minute and also applied after leaving the panel. Select your device and authorize the connection locally. Unlock a PIN-protected phone as usual. [Portable display settings](display.json)

For example, install the animation as your regular user and select its containing folder in the agent:

```sh
install -D -m 0644 background/amber-flow.webp "$HOME/.local/share/workstation-setup/phonebox/backgrounds/amber-flow/amber-flow.webp"
```

Keep that folder limited to the animation so the photo frame does not rotate between different pictures. For a stationary background, use `amber.png` in another folder instead.

### Desktop actions

The commands below assume a fresh workstation with a user-level `phonebox.service`. Microphone status requires the system Python, PyGObject and GNOME Shell’s Gvc library. Toggling mute uses WirePlumber’s `wpctl`. The media card uses Gio, PipeWire’s `pw-dump` and `pw-cli`, MPRIS and the agent’s Spotify integration. With a browser and Spotify both open, check that the built-in media widget can see Spotify.

**YouTube filtering without a browser extension.** Chrome shares its active MPRIS session across tabs and profiles. If Duolingo or another site takes over, the card displays “YouTube неактивен” and disables playback, seeking and volume. Start the YouTube video again to restore the card. When Chrome omits the page URL, the handler reads only top-level window titles through the existing desktop accessibility bus and checks the Chrome process owner. An inaccessible or unmatched window is rejected. This is a conservative filter rather than an independent connection to the YouTube player: different sites with identical media and YouTube window titles cannot be distinguished without browser integration. Application volume still controls the Chrome audio stream, not the website’s internal volume.

**Dedicated YouTube process.** To keep Duolingo in your normal browser from taking over the card, launch the YouTube app with a separate Chrome user data directory. The media handler can then require the browser process that owns that directory. It does not fall back to another Chrome instance if the YouTube app is closed. The URL or window-title check still applies within the selected process. An external site opened inside the dedicated instance can still take its media session, so use that instance for YouTube only. [Chrome user data directories](https://chromium.googlesource.com/chromium/src/+/main/docs/user_data_dir.md)

For optional lighting, follow the [SkyDimo Wayland setup](skydimo/README.md). It replaces the previous HyperHDR shortcuts. Keep the earlier handler and unit disabled when using SkyDimo. The reference preview predates the new icons.

From `phonebox/linux/`, install the handlers and user services:

```sh
install -d "$HOME/.local/share/workstation-setup/phonebox/bin" "$HOME/.config/systemd/user"
install -m 0755 bin/*.py "$HOME/.local/share/workstation-setup/phonebox/bin/"
install -m 0644 systemd/*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now ws-phonebox-mic-sync.service ws-phonebox-media-sync.service
```

If existing services already publish compatible `ubuntu-mic`, `media-cards` or `skydimo-mode` values, keep one publisher per value. Media commands and their background service must use the same handler version and state directory so their seek tokens match.

**Spotify when two players are open.** The PhoneBox 0.9.32 Linux agent finds `playerctl` through its PATH. If its built-in card shows Chrome while Spotify is open, install Ubuntu’s `playerctl` package and use the supplied wrapper. It selects Spotify first and forwards the arguments to the system program. [Spotify-first wrapper](player-tools/playerctl) · [Upstream media reader](https://github.com/ersinkoc/phonebox/blob/v0.9.32/agent/PhoneBox.Agent/Unix/MediaMonitor.cs)

Run `install -D -m 0755 player-tools/playerctl "$HOME/.local/share/workstation-setup/phonebox/player-tools/playerctl"`. Prepend that directory to the **existing PATH of the user-level PhoneBox service**. For a fresh installation using a standard PATH, the following line can go in the `[Service]` section of a systemd user drop-in:

```ini
Environment="PATH=%h/.local/share/workstation-setup/phonebox/player-tools:/usr/local/bin:/usr/bin:/bin"
```

Reload the user units and restart the agent after editing the drop-in. With both players open, check the track title in the built-in card. Skip this step if Spotify already takes priority. To undo the change, remove the PATH override you added.

**Application buttons.** Codex and PyCharm use their pinned Ubuntu Dock icons when available. Other apps launch by their installed desktop IDs. YouTube opens the website by default and can be bound to an installed PWA. The reference workstation used a local window handler to switch to dedicated Telegram, Spotify and YouTube workspaces with an animation. Set `window_commands` to your own window handler to use a similar setup. For GNOME 50 with Ubuntu Dock, the optional [secondary desktop layout](../../ubuntu/desktop-layout/README.md#install) provides a handler. Keep monitor and placement rules on each workstation.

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

### Optional dedicated YouTube app

The handler installation above includes `bin/youtube-app.py`. To enable it, set this field in your existing `~/.config/workstation-setup/phonebox/local.json`, preserving its other fields:

```json
"youtube_data_dir": "~/.config/workstation-setup/youtube-chrome"
```

Back up your existing user-level YouTube `.desktop` file before editing it. Keep its desktop ID, icon and workstation window rules. Replace its `Exec` line with the absolute path to the installed `youtube-app.py`, enclosed in double quotes if the path contains spaces. For the standard installation, generate the line with:

```sh
printf 'Exec="%s"\n' "$HOME/.local/share/workstation-setup/phonebox/bin/youtube-app.py"
```

Validate the edited entry with `desktop-file-validate /absolute/path/to/your-youtube.desktop` and run `update-desktop-database "$HOME/.local/share/applications"`. Keep `desktop_ids.youtube-window` or your existing workstation window handler bound to that same entry. Close the old YouTube window and launch the edited icon. The launcher creates the private data directory, opens YouTube in app mode and suppresses first-run/default-browser prompts. Sign in to your existing Google account once in this new window. No cookies or account data are copied from regular Chrome; browser sync is optional. No extra service or browser extension is needed.

**Register shortcuts.** Run `python3 bindings.py` to preview the changes. A fresh agent should show 25 additions prefixed with `ws11-`. Run `python3 bindings.py --apply` to add them. The script checks the agent’s settings version when saving, skips matching shortcuts on subsequent runs, and stops on an ID conflict. To try one shortcut first, follow the [microphone example](examples/microphone/README.md).

### Optional YouTube moment bookmarks

Enable the dedicated YouTube app above and install all four media handlers in the same directory. With the standard installation, these commands run as your regular user from `phonebox/linux/`:

```sh
install -m 0755 bin/media_bridge.py bin/youtube-app.py bin/youtube_bookmarks.py bin/youtube_sessions.py "$HOME/.local/share/workstation-setup/phonebox/bin/"
python3 bindings.py
python3 bindings.py --apply
systemctl --user restart ws-phonebox-media-sync.service
```

Use the name of your existing publisher if you retained a local service. The page must contain the updated `widgets/media.html`. No additional service, browser extension, developer mode or remote debugging is needed. The bookmark handler runs only on a tap.

By default, the first save creates `YouTube/` inside your XDG Documents directory, including localized directory names. To choose another location, set `youtube_bookmarks_dir` in the existing `~/.config/workstation-setup/phonebox/local.json`, preserving its other fields. Use an absolute path or a path beginning with `~/`. Leave the value empty for the default. The folder and new files are created for the current user only. These notes and the browser profile are private data: keep them outside this public checkout and do not add them to Git.

Chrome's MPRIS data does not always contain the page URL. On a tap, [the resolver](bin/youtube_sessions.py) reads the current app-session file already open in the dedicated browser process and checks the selected YouTube page against the media title. It never writes to the browser profile. Multiple matching video IDs, an incomplete file or an unsupported format cause a visible error instead of a guessed link. After a video change the button waits three seconds before becoming available. Retrying can be necessary while Chrome is updating its session. Closed or unrelated app windows are excluded.

The resolver was checked with **Google Chrome 158.0.8127.107**, its **SNSS version 3** app-session format, and **Python 3.14.4**. Chrome session files are an internal format: a future change, including encrypted session files, can disable saving until the resolver is updated. Other Chrome builds and live streams without a seekable duration have not been verified. [Chromium session commands](https://github.com/chromium/chromium/blob/main/components/sessions/core/session_service_commands.cc) · [Navigation serialization](https://github.com/chromium/chromium/blob/main/components/sessions/core/serialized_navigation_entry.cc) · [Session storage format](https://github.com/chromium/chromium/blob/main/components/sessions/core/command_storage_backend.cc)

## Check

On the phone, open all three pages. Check the clock, browse to another month and tap the tubes to return, then sort the process list. Mute and unmute from the phone while watching the default Ubuntu input. Change mute from the PC and watch the button. Restore the original state.

For the animated background, watch the gap between the clock and the app buttons for at least ten seconds. The light pools should move smoothly. Open the calendar to see the same background over a larger area. If the old image remains, reopen PhoneBox on the phone.

For the YouTube card, play a video in the dedicated YouTube window, then play audio on another site. The card must hide the other site’s metadata and disable its controls. Resume YouTube and check that its card returns. Spotify should keep its own metadata and controls. Run `python3 -m unittest discover -s tests -v` from `phonebox/linux/` to check media filtering, command rejection, seek revisions and application volume.

In YouTube, tap each circular **5** button: left rewinds five seconds and right advances five seconds. Three quick forward taps should add fifteen seconds. Near the start or end the target stays within the video. Spotify keeps its previous/next-track buttons. The jumps use the existing guarded seek shortcut, so no additional agent actions are needed.

For bookmarks, keep one dedicated YouTube app window open on a seekable video. Wait three seconds after a video change and tap the bookmark icon. A green message should show the saved time. Open `YouTube/index.md` in your Documents directory, then its video note: the link must identify the current video and include `&t=SECONDSs`. Playback, position and focus should remain unchanged. On a paused video, tapping again at the same second should say the moment is already saved. Add a personal annotation and save a different moment to check that your text remains. Spotify must not show the bookmark button. Unit checks also cover stale card tokens, ambiguous pages, truncated sessions, file collisions, symlinks, duplicate moments and private file permissions.

For publisher diagnostics, use `systemctl --user status ws-phonebox-media-sync.service` and `journalctl --user -u ws-phonebox-media-sync.service -n 30 --no-pager`, substituting your retained service name if needed. Bookmark errors appear on the card. Notes, video URLs and browser session contents are not copied to the diagnostic journal.

With `youtube_data_dir` enabled, play YouTube in the dedicated app and play audio on another site in regular Chrome. The card must stay on YouTube. Pause and resume from the phone and check that regular Chrome is unaffected. Close and reopen the dedicated app from its icon; verify your workstation’s placement and focus rules separately. Run `python3 tests/check_chrome_isolation.py` for an isolated test with two temporary, muted, headless Chrome processes. It exercises real MPRIS selection and playback commands using synthetic media; window-title confirmation is stubbed for the headless fixtures. It does not send controls to your regular players.

Optional browser checks require Node.js and Playwright; these are test dependencies, not runtime requirements:

```sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node tests/check_media_ui.cjs
```

| Environment | Verification |
| --- | --- |
| Physical Mi A3 and Ubuntu, 2 December 2026 | In the active layout, phone taps muted and unmuted the input. Changing mute and unmute in Ubuntu changed the phone icon. WirePlumber and the phone display agreed at each step. The original state was restored. The final button order and both phases of the clock colon were also checked on the phone. |
| Reference Ubuntu panel, 30 November and 2 December 2026 | The phone displayed the process page and supported calendar navigation and return to the current month. Tests covered both media players, seeking and independent per-app volume. The workstation’s custom workspace rules focused Telegram, Spotify and YouTube. |
| Portable kit 1.1, 2 December 2026 | Both JSON files built successfully. The 0.9.32 importer appended the pages. An isolated instance of the actual agent saved the three pages and the sample alongside an existing page. HTML, types and coordinates survived readback. The first registration added 23 shortcuts and the second added zero. Removing the additions restored the original test configuration. Chromium checks covered the clock, calendar navigation, shortcuts, microphone status and media card. Seven media handler tests and player UI checks at three sizes passed. |
| YouTube filter, 2 December 2026 | Ten media handler tests passed, including rejection of foreign URLs, unmatched titles and commands for unavailable YouTube. UI checks at three sizes passed. The running workstation recognized its YouTube PWA through the accessibility bus in 6 ms. On the physical panel, the owner confirmed that Duolingo hides the card and pressing Play in YouTube restores it. Ending Duolingo alone does not restore Chrome’s previous session. The existing media service was updated and restarted; no additional service or browser extension was installed. |
| Dedicated YouTube process, 2 December 2026 | Fourteen unit checks passed. Two temporary, muted Chrome instances exposed independent MPRIS sessions; real pause/play controls and process selection remained independent. In the live panel, PhoneBox play/pause and mute affected only the dedicated YouTube process; other media, audio streams and sinks were unchanged, and the original playback/audio state was restored. The owner confirmed that Duolingo no longer replaces the card and reopening YouTube from the dock preserves sign-in and the assigned Acer workspace. Fresh Ubuntu login and Windows were not tested. |
| Animated amber background, 3 December 2026 | The Ubuntu agent served the 4,674,136-byte WebP unchanged as `image/webp`. Six successive captures from the physical Mi A3 showed changes in the background between widgets; calendar captures also showed movement. The settings readback differed only in the photo folder; widgets, shortcuts and page background options were retained. |
| Wallpaper fallback, 3 December 2026 | The agent served the 192,998-byte PNG unchanged as `image/png`, with revision-based caching. Repeated home/calendar switches on the physical Mi A3 showed an amber background on entry. Only the global wallpaper and its dim setting changed; page photo backgrounds, shortcuts and widgets were preserved. Fresh-login and long-duration behavior were not tested. |
| Five-second YouTube jumps, 3 December 2026 | Browser checks covered rapid taps with the SDK’s numeric-command throttle, both video boundaries, cancellation on source/video changes and three widget sizes. The existing guarded seek command is reused. Real taps on the Mi A3 moved the YouTube position by +5,001 ms, −5,000 ms and +14,999 ms for three rapid taps; the original playback position/state was restored. The seek value is quantized to the agent’s configured numeric step, including slider seeks. |
| YouTube moment bookmarks, 3 December 2026 | Twenty-five Python checks passed, including eleven bookmark/session checks. Browser checks covered the bookmark action/token, a video changing during a press, feedback and controls at three sizes. A real Mi A3 tap saved the current video at 59:40 to a private Markdown note and index. A repeated tap produced the already-saved message without duplicating the moment. The paused playback state and position stayed unchanged. Settings readback confirmed only the media HTML and one new action changed; the existing publisher was reused. |
| Portable bookmark update, 3 December 2026 | Handler installation and bookmark-only file removal were checked in a temporary directory. A fresh registration planned 24 actions; a normalized second registration added zero. Upgrading the previous 23 definitions added only the bookmark action. Removal preserved an unrelated action, and the built page contained the new button. No live service was stopped for this installation/removal check. |
| SkyDimo, 4 December 2026 | The physical phone switched all four modes. USB checks covered black output, edge placement, both music directions and the native brightness setting. [Details and limitations](skydimo/README.md#check) |
| Pending verification | A full installation on a second physical PC, another user’s machine-specific bindings and a fresh Ubuntu login require separate tests. Windows has its own setup and verification record. |

## Uninstall

Delete the imported pages in the editor. Preview `python3 bindings.py --remove`, then run `python3 bindings.py --remove --apply`. If you keep the standalone microphone page, restore its binding with `python3 bindings.py --mic-only --apply`.

To undo only the animated background, restore the previous photo source and folder in the agent, save and reopen PhoneBox on the phone. Keep the existing widgets and shortcuts. After restoring the source, the dedicated animation file and its otherwise empty folder can be removed. The supplied static `amber.png` remains available as an alternative. To remove the fallback, remove only the wallpaper under **Display → Wallpaper**, or restore your previous wallpaper and its dim/blur settings. The photo source and animated page backgrounds are independent of this wallpaper.

To remove only bookmarks, restore the media HTML backed up before the update, remove only `ws11-media-youtube-bookmark` in the agent's shortcut editor, and reopen PhoneBox on the phone. Remove `youtube_bookmarks.py` and `youtube_sessions.py` from your installed handler directory. Remove only `youtube_bookmarks_dir` from `local.json` if you added it. The updated media publisher and other controls can remain. Keep the `YouTube/` notes folder by default. Delete that folder separately only if you intend to discard your saved links and annotations.

For each service you added, run `systemctl --user disable --now NAME.service` with its installed unit name. Remove the corresponding unit files from your user systemd directory and run `systemctl --user daemon-reload`. The handlers are under `~/.local/share/workstation-setup/phonebox/bin/`, app bindings are under `~/.config/workstation-setup/phonebox/`, and media state is under `~/.local/state/workstation-setup/phonebox/media/`. Keep the microphone handler and service if you continue to use the single-page example.

To undo only the dedicated YouTube mode, close its window, restore the previous `Exec` line from your desktop-entry backup and remove only `youtube_data_dir` from `local.json`. Keep the rest of the settings and the media service. The handler then returns to the shared-session filter. The dedicated browser directory contains your sign-in and history; keep it by default. Delete that directory separately only if you intend to discard those local browser data.
