import json
import sys
from pathlib import Path

from gi.repository import Gio, GLib

schema = "org.gnome.settings-daemon.plugins.media-keys"
m = Gio.Settings.new(schema)
path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/studio-audio/"
s = Gio.Settings.new_with_path(schema + ".custom-keybinding", path)
wm = Gio.Settings.new("org.gnome.mutter.wayland.keybindings")
key = "custom-keybindings"
vt = "switch-to-session-10"
backup = Path(__file__).with_name("original-key.json")
keys = m.get_strv(key)
command = GLib.shell_quote(str(Path.home() / ".local/bin/studio-audio")) + " toggle"
if sys.argv[1] == "apply":
    if (
        path in keys
        or backup.exists()
        or any(s.get_user_value(k) is not None for k in ("binding", "name", "command"))
    ):
        raise SystemExit("Existing studio-audio binding. Refusing to overwrite.")
    original = wm.get_user_value(vt)
    backup.write_text(json.dumps(original.unpack() if original is not None else None))
    s.set_string("name", "HD 599 ↔ SADA")
    s.set_string("command", command)
    s.set_string("binding", "<Control><Alt>F10")
    wm.set_strv(vt, [])
    m.set_strv(key, keys + [path])
elif sys.argv[1] == "undo" and backup.exists():
    original = json.loads(backup.read_text())
    if not wm.get_strv(vt):
        if original is None:
            wm.reset(vt)
        else:
            wm.set_strv(vt, original)
    if s.get_string("command") == command:
        m.set_strv(key, [p for p in keys if p != path])
        for k in ("command", "name", "binding"):
            s.reset(k)
    backup.unlink()
else:
    raise SystemExit("apply | undo")
Gio.Settings.sync()
