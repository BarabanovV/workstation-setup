#!/usr/bin/python3
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

DEVICE = Path.home() / ".config/workstation-setup/android-share/device"


def send_files(paths):
    args = ["/usr/bin/bluetooth-sendto"]
    if DEVICE.exists():
        address = DEVICE.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"(?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}", address):
            raise ValueError("Check the Bluetooth address in your private device file")
        args.extend([f"--device={address}", "--name=Android"])
    for path in paths:
        file = Path(path).resolve(strict=True)
        if not file.is_file():
            raise ValueError("Choose regular files only")
        args.append(str(file))
    subprocess.run(args, check=True)


def send_text(text):
    with tempfile.TemporaryDirectory(prefix="android-share-") as directory:
        path = Path(directory) / "message.txt"
        path.write_text(text, encoding="utf-8")
        send_files([path])


def choose():
    dialog = Gtk.Dialog(title="Send to Android")
    dialog.set_default_size(440, 230)
    dialog.add_button("Close", Gtk.ResponseType.CANCEL)
    dialog.add_button("Choose files…", 1)
    submit = dialog.add_button("Send text", Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_border_width(14)
    box.set_spacing(8)
    box.pack_start(Gtk.Label(label="Text or link", xalign=0), False, False, 0)
    scroll = Gtk.ScrolledWindow()
    editor = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
    scroll.add(editor)
    box.pack_start(scroll, True, True, 0)
    buffer = editor.get_buffer()
    submit.set_sensitive(False)
    buffer.connect("changed", lambda b: submit.set_sensitive(b.get_char_count() > 0))
    dialog.show_all()
    editor.grab_focus()
    response = dialog.run()
    value = buffer.get_text(*buffer.get_bounds(), False)
    dialog.hide()
    if response == Gtk.ResponseType.OK and value:
        dialog.destroy()
        send_text(value)
        return
    if response == 1:
        picker = Gtk.FileChooserDialog(
            title="Select files for Android", transient_for=dialog,
            action=Gtk.FileChooserAction.OPEN,
        )
        picker.add_button("Cancel", Gtk.ResponseType.CANCEL)
        picker.add_button("Send", Gtk.ResponseType.OK)
        picker.set_select_multiple(True)
        paths = picker.get_filenames() if picker.run() == Gtk.ResponseType.OK else []
        picker.destroy()
        dialog.destroy()
        if paths:
            send_files(paths)
        return
    dialog.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bluetooth transfer to an Android device")
    parser.add_argument("--text")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    if args.text is not None and args.files:
        parser.error("Choose either text or files")
    try:
        if args.text is not None:
            send_text(args.text)
        elif args.files:
            send_files(args.files)
        else:
            choose()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        if not args.files and args.text is None:
            dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,
                                       buttons=Gtk.ButtonsType.CLOSE, text="Transfer could not start")
            dialog.format_secondary_text("Check Bluetooth, your device setting and the selected files.")
            dialog.run()
            dialog.destroy()
        raise SystemExit("Bluetooth transfer failed") from error
