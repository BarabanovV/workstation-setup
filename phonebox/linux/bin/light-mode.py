#!/usr/bin/python3
"""Switch the Skydimo strip using HyperHDR's tray priority."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request


MUSIC = "Music: stereo for LED strip (MULTI COLOR)"
COMMANDS = {
    "music": {"command": "effect", "effect": {"name": MUSIC}, "origin": "Skydimo"},
    "screen": {"command": "clear"},
}
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def rpc(payload):
    request = urllib.request.Request(
        "http://127.0.0.1:8090/json-rpc",
        data=json.dumps({**payload, "tan": 1}).encode(),
        headers={"Content-Type": "application/json"},
    )
    deadline = time.monotonic() + 6
    while True:
        try:
            with HTTP.open(request, timeout=2) as response:
                result = json.load(response)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.25)
    if not result.get("success"):
        raise RuntimeError(result.get("error", "HyperHDR отклонил команду"))
    return result.get("info")


def component(name, enabled):
    rpc({"command": "componentstate", "componentstate": {"component": name, "state": enabled}})


def switch(mode):
    # Desktop actions and PhoneBox may arrive together. Keep source selection and power in order.
    lock = Path(os.environ["XDG_RUNTIME_DIR"]) / "skydimo-mode.lock"
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        if mode == "off":
            component("LEDDEVICE", False)
            return
        components = {c["name"]: c["enabled"] for c in rpc({"command": "serverinfo"})["components"]}
        if components.get("ALL") is False:
            component("ALL", True)
        rpc({**COMMANDS[mode], "priority": 1})
        if not components.get("LEDDEVICE"):
            component("LEDDEVICE", True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in (*COMMANDS, "off"):
        sys.exit("skydimo-mode off | screen | music")
    try:
        switch(sys.argv[1])
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        subprocess.run(["notify-send", "Подсветка Skydimo", f"Ошибка переключения режима: {exc}"], check=False)
        sys.exit(str(exc))
