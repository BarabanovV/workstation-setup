# Setup for Windows

## About

**Setup version:** 1.3.0 · **Status:** Released · **Release date:** 6 December 2026 · **Reference device:** Xiaomi Mi A3 connected by USB.

The Windows panel runs on three pages: home, calendar and processes. The home page combines the four-tube clock, media player, Skydimo controls, application shortcuts and system metrics. Version 1.2.0 introduced [Android Mouse](#android-mouse-over-usb), a collapsible SkyDima menu, application toggles and a microphone status helper. The components can be installed separately on an existing Windows PhoneBox setup. The pointer bridge is experimental and adapts [Ubuntu revision 18](../../ubuntu/android-mouse/README.md) to Windows.

Version 1.3.0 updates the [home controls](#home-controls). SkyDima buttons find the running controller through the Windows TCP table. The microphone button uses Windows Core Audio and can show a tray indicator. The Chrome button follows an existing browser window across virtual desktops. The reference setup also disables session completion pop-ups.

Version 1.2.3 narrows the Android Mouse preview to the bottom 24 pixels and speeds up dismissal when the pointer leaves. The helper requests 1 ms Windows timer resolution and schedules a 2 ms position check only while aiming. It releases the timer request when the preview closes or Android takes control.

Version 1.2.2 restores access to the auto-hidden taskbar and Android Mouse when the invisible resize border of a maximized window covers the bottom edge. The helper checks the visible frame and sets the Windows `NonRudeHWND` property on matching maximized windows with a two-pixel gap. It removes its own mark when the frame stops matching or the helper exits normally. The taskbar shield reactivates as soon as the bar slides out of view.

Version 1.2.1 keeps the position scale visible during Android control and protects the entry strip from the auto-hidden Windows taskbar.

To upgrade Android Mouse from 1.2.0 through 1.2.2, return to Windows, stop the Android Mouse helper, back up `android_mouse.py`, replace it with [the updated file](android_mouse.py) and start the existing shortcut. To undo this update, stop the helper and restore the saved file before restarting it.

Version 1.1.1 adds a flowing amber background to the home and calendar pages. Three pools of light drift, stretch and merge in a 60-second loop. The animated WebP contains 1,200 frames at 20 fps. [Download the background](background/amber-flow.webp?raw=1)

Version 1.1 introduced the blinking colon in the four-tube clock. The two upper lamps light together for one second and go dark for one second. The lower lens stays dark. With reduced motion enabled, the colon stays lit. A separate canvas lets the browser animate the separator while the digits keep their existing minute timer. [Ubuntu clock implementation](https://github.com/BarabanovV/workstation-setup/blob/main/phonebox/linux/widgets/nixie-clock.html) · [Ubuntu setup](https://github.com/BarabanovV/workstation-setup/blob/main/phonebox/linux/README.md)

## Apply

### Page titles

In the Windows agent’s page editor, record the current titles and rename the three existing pages in place. Keep their IDs, widget bindings and order. Save and check the page list for the selected phone.

| Page ID | Title |
| --- | --- |
| `windows` | Windows Home |
| `windows-calendar` | Календарь |
| `procs` | Процессы |

### Android Mouse over USB

**8 December 2026 update.** Android Mouse now respects the Windows `NonRudeHWND` property on borderless desktop windows. With the updated [Ubuntu Desktops script](https://github.com/BarabanovV/ubuntu-desktops-ahk), the green ruler and USB handoff are available when ChatGPT fills the primary screen. Outside the marked strip, the bottom edge still reveals the auto-hidden taskbar.

Between the last pinned app and the system tray, USB preparation starts in the bottom 90 pixels. The preview appears only in the bottom 24 pixels. A scale with quarter marks and a green pointer previews the destination. Only the last pixel row activates the handoff after a 25 ms dwell. The Android icon turns from gray to green on capture. The scale stays visible and its arrow follows horizontal movement. The helper estimates the position immediately and corrects it using Android pointer coordinates after movement settles. Move through the top of the phone to return at the corresponding horizontal position, or press Esc to return at the entry position. The pointer also returns after two seconds without initial input or 30 seconds total.

1. Use an authorized USB connection to one awake phone. Confirm that the Windows agent has a working ADB path and USB device selected. The helper reads these locally from `%APPDATA%\PhoneBox\config.json`. It uses Android UHID and the Mi A3 pointer surface format. Use Python 3.11+ with Tk. Back up any previous helper files and startup shortcut before replacing them. Exit the previous helper while the pointer is on Windows.
2. Create `%LOCALAPPDATA%\PhoneBox\AndroidMouse` and save [android_mouse.py](android_mouse.py) and [android_usb.py](android_usb.py) there. Download [scrcpy-server-v5.0.1](https://github.com/Genymobile/scrcpy/releases/download/v5.0.1/scrcpy-server-v5.0.1) into the same folder. Check it with `Get-FileHash .\scrcpy-server-v5.0.1` from that directory. The expected SHA-256 is `764eb6f79811d5211fe9df341120882ba9994c7a61b897d7bf3fb662e53bc536`.
3. Check `entry_span()` before starting. The measured range is x = 2468–3327 on a 3840 × 2160 primary monitor at 150% scaling. The offsets are calibrated to the reference taskbar. Adjust them for other pinned apps and tray widths. The scale passes clicks through. When the primary taskbar is hidden, a separate two-pixel overlay receives hover inside the entry strip. Move to the bottom edge outside this strip to reveal the taskbar. An already open taskbar still allows entry.
4. Run `python -B android_mouse.py` in that folder. After testing, stop the foreground copy and create a shortcut in `shell:startup` targeting your Python installation’s `pythonw.exe` with arguments `-B "<absolute path to android_mouse.py>"`. Start it once. Check `status.txt` beside the helper for the latest state.

The helper prepares a control-only scrcpy connection at startup and releases it after five idle minutes. Reconnection can take longer. Video, audio and clipboard synchronization are disabled. The virtual mouse exists only during handoff and capture. A held mouse button blocks entry. Full-screen windows block entry unless marked with `NonRudeHWND`.

### Home controls

The optional [Windows audio button](../../audio/windows/README.md#optional-phonebox-button) goes beside the microphone. It switches the physical playback device and follows changes made with Ctrl+Alt+F10 or Windows Sound settings. The original widget and microphone monitor also work without the audio setup.

Back up the current controls HTML and shortcut definitions privately. Save [controls.html](controls.html) in the existing Custom HTML widget (`win-controls`, transparent, 10 × 2 cells). Keep the executable paths and arguments in the Windows agent. Use absolute, quoted script paths in place of the filenames below.

| Shortcut IDs | Executable | Arguments |
| --- | --- | --- |
| `panel-status`, `mic` | Python’s `pythonw.exe` | [panel_mic.py](panel_mic.py) followed by the shortcut ID |
| `chatgpt-window`, `chrome-window`, `spotify-window`, `telegram-window`, `netflix-window`, `display-toggle` | AutoHotkey v2 | [Toggle-AppWindow.ahk](Toggle-AppWindow.ahk) followed by the shortcut ID |
| `skydimo-off`, `skydimo-screen`, `skydimo-up`, `skydimo-right` | AutoHotkey v2 | [PanelButton.ahk](PanelButton.ahk), then `off`, `screen`, `music` or `sync` respectively, then [Switch-Skydimo.cjs](Switch-Skydimo.cjs) |

#### SkyDima

Keep both files in a stable folder. For example, the Sync arguments are `"<folder>\PanelButton.ahk" screen "<folder>\Switch-Skydimo.cjs"`. Replace both placeholders with the actual folder. Install SkyDimo Core in its default Program Files folder and use Node.js 22.4+ with built-in WebSocket. The launcher checks the `SKYDIMO_NODE` environment variable for the absolute path to node.exe, then the standard Node.js installation and the bundled runtime used on the reference PC. Restart the agent after changing its environment.

The launcher finds the loopback listener owned by SkyDimo Core. A missing port triggers the original PowerShell discovery and startup path. Existing direct Node.js bindings also work through that fallback. The published script selects a single SK0L27 on output `out1`. For multiple controllers, set `SKYDIMO_DEVICE_ID` privately in the agent environment. Tap the logo to expand or collapse Off, Sync, Music ↑ and Music →. The highlighted mode follows the controller’s confirmation.

#### Microphone

Stop the previous microphone monitor before replacing its files. Update both microphone bindings and the widget together. Run `pythonw.exe "<folder>\panel_mic.py" panel-status` once or open the widget and wait for it to request status. The button signals the resident monitor, which toggles the default Windows input and reads the resulting state. The monitor publishes changes to `windows-mic` on the local agent at port 8765 and refreshes the value every 20 seconds.

For the optional Windows tray icon, place [mic_tray.py](mic_tray.py) alongside the monitor and install Pillow in the same Python environment. Green means Windows has the input enabled, red means muted, and gray means unavailable. The widget labels are **Вкл** and **Выкл**. An amber **Нет сигн.** appears when an application is using the input and the meter stays at zero for about 0.8 seconds. The helper reads the Windows level meter without opening a recording stream.

The SoloCast touch sensor changed the microphone LED without changing the Windows mute flag during testing. Silence can have several causes. Use the physical LED to confirm a hardware mute.

#### Applications and notifications

Check the Store app IDs and Chrome Default profile in the AutoHotkey script against local installations. All five app buttons prefer a window on the current desktop, then look on other desktops. If no suitable window exists, the button launches the app. A second press minimizes the active window.

**Netflix and second display.** The dock starts with the microphone, second display and SkyDimo controls, followed by the app buttons. Use the same AutoHotkey command for both new shortcut IDs as for the other apps. The Netflix button opens Edge in app mode with its own data directory at `%LOCALAPPDATA%\PhoneBox\NetflixEdge`. Sign in to Netflix once. The Windows shortcut can target AutoHotkey v2 with the same quoted script path and `netflix-window` argument. The display button switches between the saved PC screen only and Extend layouts on this two-monitor desktop. To watch in 4K, select the AOC alone before starting playback, or refresh the player after switching. Press the display button again to restore the extended desktop. The Netflix button leaves the display layout unchanged.

**8 December 2026 update.** For independent monitor switching on Windows 11 build 26300, replace [Toggle-AppWindow.ahk](Toggle-AppWindow.ahk) at the path used by the buttons and restart the updated [Ubuntu-Desktops.ahk](https://github.com/BarabanovV/ubuntu-desktops-ahk#switch-apps-from-phonebox). Keep its filename unchanged. The buttons follow the target window’s monitor regardless of pointer position. Without the helper, Windows handles window activation and the other monitor may change.

To check the setup, leave a window visible on the secondary monitor. On the primary monitor, switch from ChatGPT on desktop 1 to Chrome on desktop 2 and back using the buttons. The secondary window should stay visible throughout.

In the Windows agent’s Display settings, turn off the session completion toast (`display.finishToast`) to suppress completion banners for all sessions. The reference configuration keeps `codexBar.codexLiveQuota` enabled for quota display.

### Animated background (1.1.1)

1. Download the WebP above and put it in a permanent folder of its own. In the Windows agent's Photo frame settings, note the current source and folder so you can restore them.
2. Choose the folder source, select the new folder and save. The agent shares this source across pages and photo-frame widgets. On the reference setup, the home and calendar pages both have **Photo background** enabled with **Dim** at **0%**.
3. Reopen PhoneBox on the phone to refresh its photo list. Watch the gap between the clock and the bottom buttons for several seconds, then open the calendar to see the same effect over a larger area.

### Blinking clock (1.1)

Use the Windows agent's page editor and Git for Windows. The [clock patch](clock-blink.patch) targets the existing Windows widget with embedded artwork.

1. Open the current home page in the editor and locate its HTML clock widget. In the reference layout the page ID is `windows` and the widget ID is `win-clock`. Select the full contents of the widget's HTML field and copy them.
2. Put `clock-blink.patch` in an empty, private working directory outside any Git checkout. Open PowerShell there. Save the original HTML before editing, then prepare a working copy:

   ```powershell
   $original = Get-Clipboard -Raw
   if (!$original -or !$original.Contains('drawLowerLens()')) { throw 'Copy the Windows clock HTML first.' }
   if (Test-Path clock.before.html) { throw 'Choose an empty working directory for this backup.' }
   $utf8 = [Text.UTF8Encoding]::new($false)
   [IO.File]::WriteAllText("$PWD/clock.before.html", $original, $utf8)
   [IO.File]::WriteAllText("$PWD/clock.html", $original.Replace("`r`n", "`n"), $utf8)
   git -c core.autocrlf=false apply --no-index --check clock-blink.patch
   if ($LASTEXITCODE) { throw 'The patch does not match this clock. Leave the editor unchanged.' }
   git -c core.autocrlf=false apply --no-index clock-blink.patch
   if ($LASTEXITCODE) { throw 'Patch failed.' }
   Set-Clipboard -Value ([IO.File]::ReadAllText("$PWD/clock.html"))
   ```

3. Paste into the same widget's HTML field and save. Open the home page on the phone.

## Check

**1.3.0 · 6 December 2026.** Test a lighting change, a microphone toggle and Chrome from another desktop. Restore the previous lighting and microphone states after testing.

- The Windows agent took 1,519–1,610 ms to receive SkyDima confirmation through the original shortcuts. The final warm run took 168 ms for Music ↑, 220 ms for Music → and 174 ms for Sync. The first run after installation took about 1.1 seconds. From a scripted click release on the Xiaomi Mi A3, confirmation took 218–246 ms. These measurements end at the agent’s receipt of controller status.
- Windows Core Audio and the published mute state agreed after toggling both ways. The phone showed the updated labels. The meter test distinguished an idle input from an active stream with zero signal. Physical sensor detection remains unverified.
- The Xiaomi shortcut switched from desktop one to the original Chrome window on desktop two. Further presses minimized and restored that window. The agent confirmed that completion toasts were off and quota display was enabled.


**1.2.3 · 5 December 2026.** On the reference PC, the scale appeared 24 pixels from the bottom and disappeared at 25. Across ten scripted exits including a cancelled handoff, the median time from cursor movement to the sampled screen pixel returning to its background color fell from about 21 ms to 8 ms. A USB handoff to the Xiaomi Mi A3 and return through the top succeeded with the taskbar hidden. The Windows agent returned all three saved titles. The phone’s accessibility view did not expose the titles for verification.

**1.2.2 · 5 December 2026.** With ChatGPT maximized and focused, the taskbar appeared one pixel outside each end of the strip and hid again. Moving back into the protected area after each reveal kept the taskbar hidden. Two USB handoffs to the Xiaomi Mi A3 returned at the original horizontal positions (2683 and 3112). We switched among three Windows virtual desktops and verified the handoffs on the first desktop. Full-screen games remain untested.

**1.2.1 · 5 December 2026.** On the Xiaomi Mi A3, five consecutive entries through the protected strip left the taskbar hidden. Windows revealed it one pixel outside each end. With the taskbar already open, entry and return also succeeded. In a follow-up test the marker moved from the first quarter to the midpoint while the Android icon stayed green. The cursor returned at x = 2898 and the scale disappeared.

**1.2.0 · 5 December 2026, Windows 11 and Xiaomi Mi A3 over USB.** Test both ends and the middle with the taskbar hidden and visible. The 860-pixel strip maps proportionally to all 1,560 phone pixels. The last Windows position before capture determines the landing point, 32 pixels below the top. The measured endpoints were 0 and 1559. Five prepared entries took 135–228 ms (median 162 ms) from synthetic edge motion to helper activation. Four top-edge returns took 78–108 ms. These timings measure software events. Esc also restored the entry position.

Check all four lighting modes, then collapse the menu. On the reference setup the controller confirmed all four modes using a locally configured ID. The portable automatic selection path has only been syntax-checked. Microphone state refreshed and the agent log showed no repeat shortcut failures for five minutes. Check the microphone against Windows Sound settings and test app toggles on the target PC. The startup shortcut launched successfully. A fresh login is untested.

Watch the separator through two full cycles. Both upper lamps should change together while the digits remain steady within the minute. With reduced motion enabled, the lamps should stay lit.

| Environment | Verified on 3 December 2026 |
| --- | --- |
| Physical Xiaomi Mi A3, animated background | The Windows agent served the original WebP byte for byte. Fifteen successive phone captures showed movement in the wallpaper between the home-page widgets. |
| Physical Xiaomi Mi A3, Windows agent over USB | Seven frames of the active clock showed both bright and dark phases. The lower lens had the same sampled color in all seven. |
| Desktop Chromium, isolated profiles | The normal mode selected the two-second animation. Emulated reduced motion selected no animation and full opacity. |
| Windows agent and local files | Readback matched the new clock HTML. All other settings matched the pre-change snapshot. Applying and reversing the patch reproduced the original widget byte for byte. |

## Roll back

**Page titles.** Restore the recorded titles in the page editor and save. The previous reference titles were Windows · Музыка, Календарь and Processes.

**Android Mouse.** Press Esc, stop the specific helper process identified by its script path and remove its startup shortcut. Restore any backed-up files and previous shortcut. If the helper was forcibly terminated, close and reopen any affected app after saving work to clear a lingering window property. Leave shared ADB and the PhoneBox agent running.

**Controls.** Restore the previous session completion setting if changed. Restore the saved widget HTML and shortcut definitions, remove any newly added bindings, and stop the specific `panel_mic.py` monitor process. Restore previous helper files if replaced.

**Background.** Restore the previous Photo frame source and folder in the agent, save and reopen PhoneBox on the phone.

**Clock.**

If the only edit since the backup was this update, run the following in the private working directory. Paste into the same clock widget and save:

```powershell
Set-Clipboard -Value ([IO.File]::ReadAllText("$PWD/clock.before.html"))
```

If the widget has since been edited, copy its current HTML into a fresh working directory as `clock.html` using the same UTF-8 and LF conventions above. Copy the patch there and run `git apply --no-index --reverse --check clock-blink.patch`. If the check succeeds, run `git apply --no-index --reverse clock-blink.patch` and paste that file back. Check that the two upper lamps remain steadily lit.

## Reproducing the setup on another PC

Installation on a second PC is untested. To check a new installation, record the Windows build, agent and Android app versions, page sources and restore commands. Verify microphone state from both the phone and Windows Sound settings. Test appending the pages to an existing layout and removing them again, including its shortcut bindings. [How the two agents share one phone](../README.md)

**Optional SceneLight companion.** See [setup and tests](SceneLight/README.md) for automatic SkyDimo lighting with the Netflix launcher.
