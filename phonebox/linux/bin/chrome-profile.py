#!/usr/bin/python3
"""Open or activate a regular Google Chrome window in the requested profile."""

import argparse
import fcntl
import json
import os
import subprocess
import time
from pathlib import Path

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib

from ubuntu_dock import DockKeyboard, screen_locked


def profile_directory(role):
    path = Path.home() / ".config/workstation-setup/phonebox/local.json"
    mapping = json.loads(path.read_text())["chrome_profiles"]
    directory = mapping[role]
    if not isinstance(directory, str) or not directory or Path(directory).name != directory or directory in (".", ".."):
        raise ValueError("Expected a Chrome profile directory name in local.json")
    return directory


def windows(profile_name):
    """Inspect only browser frames. The profile badge follows the page title."""
    loop = GLib.MainContext.default()
    while loop.pending():
        loop.iteration(False)
    result = []
    for app in Atspi.get_desktop(0):
        if app.get_name() != "Google Chrome":
            continue
        app.clear_cache()
        for frame in app:
            if frame is None or frame.get_role() != Atspi.Role.FRAME:
                continue
            frame.clear_cache()
            title = frame.get_name() or ""
            _, separator, profile = title.rpartition(" - Google Chrome")
            if separator:
                match = profile == f" ({profile_name})" or profile.endswith(f" ({profile_name}))")
                active = frame.get_state_set().contains(Atspi.StateType.ACTIVE)
                result.append((match, active))
    return result


def wait_for(profile, predicate, timeout):
    deadline = time.monotonic() + timeout
    while True:
        current = windows(profile)
        if predicate(current) or time.monotonic() >= deadline:
            return current
        time.sleep(0.07)


def activate(directory):
    if screen_locked():
        return
    state_path = Path.home() / ".config/google-chrome/Local State"
    profile = json.loads(state_path.read_bytes())["profile"]["info_cache"][directory]["name"]
    current = windows(profile)
    if not any(match for match, _ in current):
        subprocess.Popen(["/usr/bin/google-chrome-stable", f"--profile-directory={directory}"],
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        current = wait_for(profile, lambda rows: any(m for m, _ in rows), 12)
        if not any(match for match, _ in current):
            raise RuntimeError("Chrome did not expose a window for the requested profile")
    if (True, True) in current or screen_locked():
        return

    keyboard = DockKeyboard("PhoneBox Chrome")
    if not any(active for _, active in current):
        keyboard.activate_app("google-chrome.desktop")
        current = wait_for(profile, lambda rows: any(a for _, a in rows), 2)
    # The switcher orders windows by last activation. After visiting offset N
    # the first N+1 are visited, so the next offset reaches an unvisited window.
    for offset in range(1, len(current)):
        if (True, True) in current:
            return
        if not any(active for _, active in current):
            break
        keyboard.select_group_window(offset)
        current = wait_for(profile, lambda rows: (True, True) in rows, 0.55)
    if (True, True) not in current:
        raise RuntimeError("GNOME could not activate the requested Chrome profile")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("work", "personal"))
    args = parser.parse_args()
    # Serialize quick successive phone taps, including the first Chrome launch.
    lock = Path(os.environ["XDG_RUNTIME_DIR"]) / "phonebox-chrome.lock"
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        activate(profile_directory(args.profile))
