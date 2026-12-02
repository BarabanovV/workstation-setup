#!/usr/bin/python3
"""Publish changes to GNOME's default microphone on the local PhoneBox agent."""

import time
import urllib.error
import urllib.request

import gi

gi.require_version("Gvc", "1.0")
from gi.repository import GLib, Gvc


class Microphone:
    def __init__(self):
        self.mixer = Gvc.MixerControl(name="PhoneBox microphone status")
        self.source = None
        self.handler = None
        self.last_sent = None
        self.sent_at = 0
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.mixer.connect("state-changed", self.bind_source)
        self.mixer.connect("default-source-changed", self.bind_source)
        self.mixer.open()

    def bind_source(self, *_):
        ready = self.mixer.get_state() == Gvc.MixerControlState.READY
        current = self.mixer.get_default_source() if ready else None
        if current != self.source:
            if self.source is not None:
                self.source.disconnect(self.handler)
            self.source = current
            if current is not None:
                self.handler = current.connect("notify::is-muted", self.publish)
        self.publish()

    def publish(self, *_):
        state = "unavailable"
        if self.source is not None:
            state = "muted" if self.source.get_is_muted() else "live"
        if state == self.last_sent and time.monotonic() - self.sent_at < 45:
            return
        request = urllib.request.Request(
            "http://127.0.0.1:8765/api/push/ubuntu-mic?ttl=90",
            data=state.encode("ascii"),
            headers={"Content-Type": "text/plain"},
        )
        try:
            with self.http.open(request, timeout=0.5):
                self.last_sent = state
                self.sent_at = time.monotonic()
        except (OSError, urllib.error.URLError):
            self.last_sent = None

    def maintain(self):
        if self.mixer.get_state() == Gvc.MixerControlState.FAILED:
            self.mixer.close()
            self.mixer.open()
        self.bind_source()
        return GLib.SOURCE_CONTINUE


if __name__ == "__main__":
    microphone = Microphone()
    GLib.timeout_add_seconds(2, microphone.maintain)
    GLib.MainLoop().run()
