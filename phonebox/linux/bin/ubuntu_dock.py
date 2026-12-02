"""Send the configured GNOME application shortcuts in the unlocked user session."""

import subprocess
import time

from gi.repository import Gio, GioUnix

import libevdev


def screen_locked():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    locked, = bus.call_sync("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver",
                            "org.gnome.ScreenSaver", "GetActive", None, None,
                            Gio.DBusCallFlags.NONE, 2000, None).unpack()
    return locked


def dock_key(desktop_id):
    dock = Gio.Settings.new("org.gnome.shell.extensions.dash-to-dock")
    favorites = Gio.Settings.new("org.gnome.shell").get_strv("favorite-apps")
    visible = []
    for app in favorites:
        try:
            if GioUnix.DesktopAppInfo.new(app):
                visible.append(app)
        except TypeError:  # A removed favorite no longer has a desktop entry.
            continue
    if desktop_id not in visible[:10]:
        raise RuntimeError(f"Pin {desktop_id} in the first ten Ubuntu Dock positions")
    slot = visible.index(desktop_id) + 1
    digit = slot % 10
    if not (dock.get_boolean("hot-keys") and dock.get_boolean("show-favorites")
            and f"<Super>{digit}" in dock.get_strv(f"app-hotkey-{slot}")):
        raise RuntimeError("Ubuntu Dock's Super+number shortcut is unavailable")
    return getattr(libevdev.EV_KEY, f"KEY_{digit}")


class DockKeyboard:
    def __init__(self, name):
        descriptor = libevdev.Device()
        descriptor.name = name
        # udev recognizes keyboards by this first block of alphanumeric key codes.
        for code in range(1, 32):
            descriptor.enable(libevdev.evbit("EV_KEY", code))
        descriptor.enable(libevdev.EV_KEY.KEY_LEFTMETA)
        descriptor.enable(libevdev.EV_KEY.KEY_GRAVE)
        self.device = descriptor.create_uinput_device()
        subprocess.run(["udevadm", "wait", "--timeout=3", self.device.devnode], check=True)
        time.sleep(0.15)

    def _key(self, key, pressed):
        event = libevdev.InputEvent
        self.device.send_events([event(key, pressed), event(libevdev.EV_SYN.SYN_REPORT, 0)])

    def _super(self, key, count=1):
        if screen_locked():
            raise RuntimeError("GNOME session is locked")
        modifier = libevdev.EV_KEY.KEY_LEFTMETA
        self._key(modifier, 1)
        try:
            for _ in range(count):
                self._key(key, 1)
                self._key(key, 0)
                if count > 1:
                    time.sleep(0.05)
        finally:
            self._key(modifier, 0)
        time.sleep(0.06)

    def activate_app(self, desktop_id):
        self._super(dock_key(desktop_id))

    def select_group_window(self, offset):
        keys = Gio.Settings.new("org.gnome.desktop.wm.keybindings")
        if "<Super>Above_Tab" not in keys.get_strv("switch-group"):
            raise RuntimeError("GNOME's Super+Above_Tab window switcher is unavailable")
        self._super(libevdev.EV_KEY.KEY_GRAVE, offset)
