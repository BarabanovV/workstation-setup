# Setup for Windows

## About

**Setup version:** 1.1.1 · **Status:** Released · **Release date:** 3 December 2026 · **Reference device:** Xiaomi Mi A3 connected by USB.

The Windows panel runs on three pages: home, calendar and processes. The home page combines the four-tube clock, media player, Skydimo controls, application shortcuts and system metrics. This release includes the clock patch below for an existing Windows installation.

Version 1.1.1 adds a flowing amber background to the home and calendar pages. Three pools of light drift, stretch and merge in a 60-second loop. The animated WebP contains 1,200 frames at 20 fps. [Download the background](background/amber-flow.webp?raw=1)

Version 1.1 introduced the blinking colon in the four-tube clock. The two upper lamps light together for one second and go dark for one second. The lower lens stays dark. With reduced motion enabled, the colon stays lit. A separate canvas lets the browser animate the separator while the digits keep their existing minute timer. [Ubuntu clock implementation](https://github.com/BarabanovV/workstation-setup/blob/main/phonebox/linux/widgets/nixie-clock.html) · [Ubuntu setup](https://github.com/BarabanovV/workstation-setup/blob/main/phonebox/linux/README.md)

## Apply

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

Watch the separator through two full cycles. Both upper lamps should change together while the digits remain steady within the minute. With reduced motion enabled, the lamps should stay lit.

| Environment | Verified on 3 December 2026 |
| --- | --- |
| Physical Xiaomi Mi A3, animated background | The Windows agent served the original WebP byte for byte. Fifteen successive phone captures showed movement in the wallpaper between the home-page widgets. |
| Physical Xiaomi Mi A3, Windows agent over USB | Seven frames of the active clock showed both bright and dark phases. The lower lens had the same sampled color in all seven. |
| Desktop Chromium, isolated profiles | The normal mode selected the two-second animation. Emulated reduced motion selected no animation and full opacity. |
| Windows agent and local files | Readback matched the new clock HTML. All other settings matched the pre-change snapshot. Applying and reversing the patch reproduced the original widget byte for byte. |

## Roll back

**Background.** Restore the previous Photo frame source and folder in the agent, save and reopen PhoneBox on the phone.

**Clock.**

If the only edit since the backup was this update, run the following in the private working directory. Paste into the same clock widget and save:

```powershell
Set-Clipboard -Value ([IO.File]::ReadAllText("$PWD/clock.before.html"))
```

If the widget has since been edited, copy its current HTML into a fresh working directory as `clock.html` using the same UTF-8 and LF conventions above. Copy the patch there and run `git apply --no-index --reverse --check clock-blink.patch`. If the check succeeds, run `git apply --no-index --reverse clock-blink.patch` and paste that file back. Check that the two upper lamps remain steadily lit.

## Reproducing the setup on another PC

Installation on a second PC is untested. To check a new installation, record the Windows build, agent and Android app versions, page sources and restore commands. Verify microphone state from both the phone and Windows Sound settings. Test appending the pages to an existing layout and removing them again, including its shortcut bindings. [How the two agents share one phone](../README.md)
