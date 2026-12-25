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

## Start the desktop session at sign-in

Use [Start-Desktop-Session.ahk](Start-Desktop-Session.ahk) to start the layout and optional helpers from one scheduled task. It launches independent programs without waiting for each to finish. The microphone helper waits for the local PhoneBox agent. Actual startup time depends on Explorer, the apps and the hardware.

### Configure

1. Keep this folder in a permanent location. Install AutoHotkey v2 and review both INI files before running anything. The default [Desktop-Session.ini](Desktop-Session.ini) enables only the [window layout](Desktop-Layout.ini) described above.
2. Set `Layout=0` to skip window restoration. With `Layout=1`, you can also enable the [desktop switcher](https://github.com/BarabanovV/ubuntu-desktops-ahk#get-started). Copy both `Ubuntu-Desktops.ahk` and `Atlas-Workspace-Wallpaper.ahk` next to `Restore-Desktop-Apps.ahk`. Keep both files together when updating, even if you don't use Wallpaper Atlas. The switcher includes the second file at startup.
3. For [PhoneBox](../../phonebox/windows/README.md), uncomment the relevant lines in `[PhoneBox]`. Point `Agent` and `Mouse` to your own shortcuts. For microphone status, set `Microphone` to the installed `panel_mic.py` and `Python` to its Python interpreter. If omitted, the interpreter defaults to the target of the Mouse shortcut. The agent must respond on `127.0.0.1:8765` within 60 seconds.
4. To start the desktop version of Wallpaper Atlas early, set `WallpaperAtlas=1`. This uses its enabled per-user Windows Run entry. Atlas handles the later regular launch with its single-instance check.
5. Under `[Shortcuts]`, add one `Label=path` per program. For example, copy your Skydimo screen shortcut to a `Shortcuts` subfolder and set `Skydimo=Shortcuts\Skydimo-screen.lnk`. Use a shortcut for commands with arguments. Paths can be relative to this folder or use Windows environment variables such as `%LOCALAPPDATA%`. Save non-ASCII INI files as UTF-16 LE with a BOM.

### Optional PhoneBox fixes

Set `Agent` first. Both options in `[PhoneBox]` default to `0`, including for existing INI files.

- Set `RecoverMiA3Usb=1` for a Xiaomi Mi A3 with USB ID `2717:FF08` and `adb.exe` on PATH. At sign-in, the helper checks whether Windows sees the phone while ADB repeatedly reports an empty device list. If so, it restarts the shared ADB server once. A listed device, including an offline or unauthorized one, prevents the restart.
- Set `StopAgentAtSignOut=1` to prevent repeated ADB launches during shutdown. Use the full path to `PhoneBoxAgent.exe` or a shortcut targeting it directly. A background AutoHotkey process forcibly stops the matching agent when Windows requests sign-out, shutdown or restart. If you cancel, it relaunches the agent and checks the optional microphone helper. The USB panel may take a minute to reconnect.

Check `phonebox-usb.log` and `phonebox-session.log` in `%LOCALAPPDATA%\WorkstationSetup`. Set either option back to `0` for the next sign-in. The shutdown handler has been tested with a simulated cancellation. A full shutdown and startup cycle still needs verification.

### Install and verify

Run these commands in PowerShell from this folder, signed in as the intended user.

```powershell
.\Set-Desktop-Session.ps1
$name = "Workstation Setup - Desktop Session - $([Security.Principal.WindowsIdentity]::GetCurrent().User.Value)"
Start-ScheduledTask -TaskName $name
```

The [installer](Set-Desktop-Session.ps1) validates the settings before registering a standard-privilege task for your own sign-in. Pass `-AutoHotkey 'D:\Tools\AutoHotkey64.exe'` for a custom installation. Run the installer again from the same folder to update the task. The launcher reads the INI files on each run.

Check `%LOCALAPPDATA%\WorkstationSetup\last-start.log` for elapsed milliseconds and `Get-ScheduledTaskInfo -TaskName $name` for the result. A launch entry records when Windows accepted the command. Apps may take longer to become usable. Exit codes are 0 for successful dispatch and layout, 1 for a launch, readiness or layout failure, and 2 for a configuration error.

After testing, disable any previous layout task and move duplicate shortcuts out of `shell:startup`. Keep the shortcuts referenced by your INI at their configured paths. The installer leaves existing tasks and Startup entries under your control.

### Roll back

Run `.\Set-Desktop-Session.ps1 -Remove` from the same folder before moving or deleting it. Re-enable the previous task and return any saved shortcuts to `shell:startup`. Running apps stay open.

## Start only the layout manually through Task Scheduler

In **Task Scheduler → Create Task**, choose your own account, **Run only when user is logged on**, and standard privileges. Add an **At log on** trigger for your account with no delay. Add a **Start a program** action.

| Field | Value |
| --- | --- |
| Program | Full path to `AutoHotkey64.exe` from your AutoHotkey v2 installation |
| Arguments | Full path to `Restore-Desktop-Apps.ahk` in double quotes, followed by a space and `--login` |
| Start in | Folder containing the script and INI file |

With `--login`, the script also starts `Ubuntu-Desktops.ahk` if present. Install both switcher files as described in [Configure](#configure). Run the task once to check the result, then move duplicate script shortcuts out of `shell:startup`. To undo automatic launch, disable the task and restore any previous shortcuts.
