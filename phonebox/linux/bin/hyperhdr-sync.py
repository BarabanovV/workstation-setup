#!/usr/bin/python3
"""Forward the strip's actual output state and selected source to PhoneBox."""

import json
import signal
import time
import urllib.request

import gi

gi.require_version("Soup", "3.0")
from gi.repository import GLib, GLibUnix, Soup

MUSIC = "Music: stereo for LED strip (MULTI COLOR)"


class Strip:
    def __init__(self):
        self.components = {}
        self.priorities = []
        self.ws = None
        self.last_sent = None
        self.sent_at = 0
        self.received_at = time.monotonic()
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def mode(self):
        if not self.ws or "LEDDEVICE" not in self.components:
            return "unavailable"
        if not self.components["LEDDEVICE"] or self.components.get("ALL") is False:
            return "off"
        active = next((p for p in self.priorities if p.get("visible")), {})
        if active.get("componentId") == "SYSTEMGRABBER":
            return "screen"
        if active.get("componentId") == "EFFECT" and active.get("owner") == MUSIC:
            return "music"
        return "other"

    def publish(self):
        mode = self.mode()
        if mode != self.last_sent or time.monotonic() - self.sent_at >= 20:
            request = urllib.request.Request(
                "http://127.0.0.1:8765/api/push/skydimo-mode?ttl=45",
                data=mode.encode("ascii"), headers={"Content-Type": "text/plain"},
            )
            try:
                with self.http.open(request, timeout=0.6):
                    self.last_sent = mode
                    self.sent_at = time.monotonic()
            except OSError:
                self.last_sent = None
        return GLib.SOURCE_CONTINUE

    def message(self, ws, kind, payload):
        packet = json.loads(payload.get_data())
        command = packet.get("command")
        if command == "serverinfo":
            info = packet.get("info", {})
            self.components = {c["name"]: c["enabled"] for c in info.get("components", [])}
            self.priorities = info.get("priorities", [])
        elif command == "components-update":
            c = packet["data"]
            self.components[c["name"]] = c["enabled"]
        elif command == "priorities-update":
            self.priorities = packet["data"]["priorities"]
        else:
            return
        self.received_at = time.monotonic()
        self.publish()

    def refresh(self):
        if time.monotonic() - self.received_at > 35:
            loop.quit()
            return GLib.SOURCE_REMOVE
        if self.ws:
            self.ws.send_text(json.dumps({"command": "serverinfo", "subscribe": [
                "components-update", "priorities-update"], "tan": 1}))
        return GLib.SOURCE_CONTINUE

    def connect(self, session, result):
        try:
            self.ws = session.websocket_connect_finish(result)
        except GLib.Error:
            loop.quit()
            return
        self.ws.connect("message", self.message)
        self.ws.connect("closed", lambda *_: loop.quit())
        self.refresh()


if __name__ == "__main__":
    loop = GLib.MainLoop()
    strip = Strip()
    session = Soup.Session(timeout=4)
    message = Soup.Message.new("GET", "ws://127.0.0.1:8090/")
    session.websocket_connect_async(message, "http://127.0.0.1:8090", None, 0, None, strip.connect)
    GLib.timeout_add_seconds(2, strip.publish)
    GLib.timeout_add_seconds(15, strip.refresh)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, loop.quit)
    loop.run()
    strip.ws = None
    strip.publish()
