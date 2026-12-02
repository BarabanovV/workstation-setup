#!/usr/bin/python3
"""Open the application bound to a known panel key in the unlocked GNOME session."""
import argparse
import json
import os
import subprocess
from pathlib import Path

from gi.repository import Gio, GioUnix, GLib

ROOT = Path(__file__).resolve().parent
LOCAL = Path.home() / ".config/workstation-setup/phonebox/local.json"
DESKTOP = {
    "codex-window": ("chatgpt.desktop",),
    "pycharm-window": ("pycharm_pycharm.desktop", "jetbrains-pycharm.desktop"),
    "telegram-window": ("org.telegram.desktop.desktop", "telegram-desktop_telegram-desktop.desktop"),
    "spotify-window": ("spotify.desktop", "spotify_spotify.desktop"),
    "youtube-window": (),
}
KEYS = (*DESKTOP, "chrome-work", "chrome-personal")


def activate(key):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    locked, = bus.call_sync("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver",
                            "GetActive", None, None, Gio.DBusCallFlags.NONE, 2000, None).unpack()
    if locked:
        return
    settings = json.loads(LOCAL.read_text()) if LOCAL.exists() else {}
    command = settings.get("window_commands", {}).get(key)
    if command is not None:
        if not isinstance(command, list) or not command or not all(isinstance(v, str) for v in command):
            raise ValueError("window_commands requires an array of arguments")
        executable = Path(command[0]).expanduser()
        if not executable.is_absolute():
            raise ValueError("Use an absolute executable path in window_commands")
        subprocess.run([executable, *command[1:]], check=True)
        return
    if key.startswith("chrome-"):
        subprocess.run([ROOT / "chrome-profile.py", key.removeprefix("chrome-")], check=True)
        return
    chosen = settings.get("desktop_ids", {}).get(key)
    for name in ([chosen] if chosen else DESKTOP[key]):
        try:
            app = GioUnix.DesktopAppInfo.new(name)
        except TypeError:  # PyGObject represents a missing desktop file as a null constructor.
            continue
        if app:
            if key in ("codex-window", "pycharm-window") and os.access("/dev/uinput", os.W_OK):
                try:
                    from ubuntu_dock import DockKeyboard, dock_key
                    dock_key(name)
                except (ImportError, RuntimeError):
                    pass
                else:
                    DockKeyboard("PhoneBox desktop shortcut").activate_app(name)
                    return
            app.launch([], None)
            return
    if key == "youtube-window" and not chosen:
        Gio.AppInfo.launch_default_for_uri("https://www.youtube.com/", None)
        return
    raise ValueError("Set this application's desktop ID or window command in local.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=KEYS)
    try:
        activate(parser.parse_args().key)
    except (OSError, ValueError, RuntimeError, GLib.Error, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
