# Restore windows at Windows sign-in

This AutoHotkey v2 script restores a layout once per sign-in, then exits. You can move windows freely afterwards. The example uses the Microsoft Store editions of Telegram Desktop and Spotify on virtual desktop 4.

| App | Position on the primary display | Bounds |
| --- | --- | --- |
| Telegram | Left half | `0,0,50,100` |
| Spotify | Upper-right quarter | `50,0,100,50` |

## Install and test

1. Install [AutoHotkey v2](https://www.autohotkey.com/). Moving windows between desktops and creating missing desktops use a private Explorer interface tested and enabled only on Windows 11 build 26300. Run `winver` to check your build.
2. Save [Restore-Desktop-Apps.ahk](Restore-Desktop-Apps.ahk) and [Desktop-Layout.ini](Desktop-Layout.ini) in the same permanent folder. Edit the INI file before running the script.
3. Double-click the script to apply the layout. It waits for the taskbar, launches missing Store apps with a configured AppID and checks their windows every 150 ms. It allows Explorer five seconds to restore desktops before creating missing ones. It exits after five successful checks or a two-minute timeout.

## Customize the layout

Each section names one executable. The script selects a single matching main window per section. Delete a section to leave that app alone.

- **Desktop** is the desktop number from left to right, starting at 1. The accepted range is 1–32.
- **Bounds** gives the left, top, right and bottom edges as whole percentages of the primary monitor's work area. For the lower-right quarter, use `50,50,100,100`.
- **AppID** is optional. Find the installed package's ID with `Get-StartApps` in PowerShell. Omit this field for an app that starts independently.
- **ClassPattern** is an optional regular expression for the window class. Use AutoHotkey Window Spy to identify it. Without a pattern the script looks for a visible, unowned application window.

To check the configuration without launching or moving apps, run the script with `--check`. Exit codes are 0 for success, 1 for timeout and 2 for invalid configuration.

## Start at sign-in

In **Task Scheduler → Create Task**, choose your own account, **Run only when user is logged on**, and standard privileges. Add an **At log on** trigger for your account with no delay. Add a **Start a program** action.

| Field | Value |
| --- | --- |
| Program | Full path to `AutoHotkey64.exe` from your AutoHotkey v2 installation |
| Arguments | Full path to `Restore-Desktop-Apps.ahk` in double quotes, followed by a space and `--login` |
| Start in | Folder containing the script and INI file |

With `--login`, the script also starts [Ubuntu-Desktops.ahk](https://github.com/BarabanovV/ubuntu-desktops-ahk) if you put it in the same folder. Run the task once to check the result, then move duplicate script shortcuts out of `shell:startup`. To undo automatic launch, disable the task and restore any previous shortcuts.
