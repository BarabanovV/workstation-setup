"""Read and toggle the default input via PhoneBox's loopback controls API."""
import ctypes
import json
import sys
import time
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

http = build_opener(ProxyHandler({}))


def request(path, body=None):
    with http.open("http://127.0.0.1:8765/api/" + path, body, timeout=3) as response:
        return response.read()


def microphone():
    audio = json.loads(request("controls/state")).get("audio") or {}
    return next((d for d in audio.get("devices", [])
                 if d["direction"] == "input" and d.get("default") and d.get("canControl")), None)


def publish(status):
    request("push/windows-mic?ttl=90", status.encode("ascii"))


def watch():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, "Local\\PhoneBoxDefaultInputStatus")
    if not mutex or ctypes.get_last_error() == 183:
        return
    last, sent_at, failures = None, 0, 0
    while failures < 5:
        try:
            mic = microphone()
            status = "unavailable" if mic is None else "muted" if mic["muted"] else "live"
            if status != last or time.monotonic() - sent_at >= 20:
                publish(status)
                last, sent_at = status, time.monotonic()
            failures = 0
        except (OSError, ValueError, KeyError):
            failures += 1
        time.sleep(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["panel-status"]:
        watch()
    elif sys.argv[1:] == ["mic"]:
        mic = microphone()
        if mic:
            query = urlencode({"id": mic["id"], "muted": str(not mic["muted"]).lower()})
            request("controls/command/device?" + query, b"")
