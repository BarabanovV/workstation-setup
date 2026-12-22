# Перерывы · GNOME break timer

## About

When a movement break falls due, the timer shows its full duration even if you
keep typing. A three-minute break starts at **03:00**. The countdown appears
in the center of the first secondary display, or on the primary display when
there is only one. The menu and timer labels are in Russian.

GNOME sets the schedule. The extension measures each movement countdown with
a monotonic clock. At zero it shows a check mark and requests one sound if
movement sounds are enabled. It acknowledges the same break if GNOME still
lists it as due. **Skip** and **Delay** cancel the countdown. Eye breaks use
GNOME's remaining time and sound settings.

Use **Перерывы** in the top bar to pause reminders for 15, 30 or 60 minutes.
A pause temporarily clears GNOME's selected reminders and saves the previous
selection. **Возобновить напоминания** restores it early. Selecting a new set
in GNOME Settings during a pause takes precedence.

This is the v4 implementation of `break-panel@local`. Its original metadata
version is 1. It uses internal GNOME Shell 50 break manager and sound methods.
Check compatibility before moving to another Shell version. Tested on Ubuntu
26.04.1 LTS with GNOME Shell 50.1.

## Install

Use a GNOME Shell 50 desktop. On Ubuntu, install any missing dependencies
with administrator privileges.

```sh
sudo apt install git gnome-shell libglib2.0-bin gsettings-desktop-schemas
```

Run the rest as your regular user. If you already have this checkout, start
in `ubuntu/break-panel` and skip the clone.

```sh
git clone https://github.com/BarabanovV/workstation-setup.git
cd workstation-setup/ubuntu/break-panel
```

For a fresh install, run the block below. It stops if the extension already
exists. Save any local edits before replacing a previous installation.

```sh
(
    set -eu
    out=$(mktemp -d)
    gnome-extensions pack --out-dir="$out" \
        --extra-source=implementation-scheduled-v4.js \
        --extra-source=position-secondary.js extension
    gnome-extensions install "$out/break-panel@local.shell-extension.zip"
    rm "$out/break-panel@local.shell-extension.zip"
    rmdir "$out"
)
```

Save your work, sign out and sign back in so GNOME discovers the new files.
Enable the extension once. GNOME loads it on subsequent sign-ins.

```sh
gnome-extensions enable break-panel@local
```

In GNOME Settings, open **Wellbeing → Break Reminders**
and enable the reminders you want. Installation leaves your schedule intact.
The original setup used these values.

| Reminder | Interval | Duration | Completion sound |
| --- | --- | --- | --- |
| Movement | 30 minutes | 3 minutes | On |
| Eyesight | 20 minutes | 20 seconds | Off |

GNOME has a shared sound switch. To reproduce the separate sound preferences
above, first note the current values, then run the two optional changes.

```sh
gsettings get org.gnome.desktop.break-reminders.movement play-sound
gsettings get org.gnome.desktop.break-reminders.eyesight play-sound
gsettings set org.gnome.desktop.break-reminders.movement play-sound true
gsettings set org.gnome.desktop.break-reminders.eyesight play-sound false
```

## Check

```sh
gnome-extensions info break-panel@local
gsettings get org.gnome.desktop.break-reminders selected-breaks
journalctl --user -b -g 'break-panel' -n 10 --no-pager
```

Expect `ACTIVE` and your chosen reminder types. Only scheduled movement
breaks write the `started` and `completed` events. An empty journal before
the first break is normal.

1. With reminders running, choose **Перерывы → Проверить таймер — 10 секунд**.
   Look for **00:10** on the expected display, then **✓**. This preview
   requests a sound even when movement sounds are off. A real movement break
   takes priority.
2. Keep typing as the next movement break falls due. Check that the full
   countdown appears and the check mark and optional sound arrive together.
3. Choose **Отложить на 15 мин**, then **Возобновить напоминания**. Repeat the
   `gsettings` command to confirm the same reminders are selected.

For development, run these checks from `ubuntu/break-panel` with Node.js
(tested with 24.20.0). They use the files in this checkout.

```sh
glib-compile-schemas --strict --dry-run extension/schemas
node tests/check-break-countdown.cjs
```

Expect 11 passing checks with simulated GNOME objects and clocks.
On 2026-12-22, a separate GNOME Shell 50.1 session with two virtual displays
also loaded the installed bundle at startup. Both the preview and a scheduled
10-second movement break counted down on the secondary display and showed
the check mark. Disabling and uninstalling preserved the selected reminders.
These checks did not measure audio latency or test a physical display.

## Uninstall

If paused, choose **Возобновить напоминания** first. Verify the selected
reminders, then disable and remove the extension as your regular user.

```sh
gsettings get org.gnome.desktop.break-reminders selected-breaks
gnome-extensions disable break-panel@local
gnome-extensions uninstall break-panel@local
```

The uninstall command removes the entire installed `break-panel@local`
directory. Save any local edits first. The checkout, settings and journal
remain. If you changed the schedule, restore it in **Wellbeing**. For the
optional sound changes, repeat the two `gsettings set` commands with the
values you recorded.
