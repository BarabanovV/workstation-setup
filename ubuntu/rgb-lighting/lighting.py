#!/usr/bin/python3
import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def plan(directory, options):
    profile = options.get("profile")
    if not isinstance(profile, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _-]*", profile):
        raise ValueError("Invalid local profile name")
    expected = options.get("devices")
    if not isinstance(expected, dict) or not expected or any(
        not key.strip() or type(n) is not int or n < 1 for key, n in expected.items()
    ):
        raise ValueError("Specify the expected device names and counts")
    detectors = options.get("detectors")
    if not isinstance(detectors, list) or not detectors or not all(
        isinstance(item, str) and item.strip() for item in detectors
    ):
        raise ValueError("Specify the allowed detectors")
    if type(options.get("kraken", False)) is not bool:
        raise ValueError("Invalid Kraken option")
    settings = json.loads((directory / "OpenRGB.json").read_text())
    enabled = {k for k, v in settings["Detectors"]["detectors"].items() if v}
    if enabled != set(detectors):
        raise ValueError("Enabled detectors differ from the approved list")
    if any(p.get("enabled") for p in settings.get("Plugins", {}).get("plugins", [])):
        raise ValueError("Disable OpenRGB plugins before using this setup")
    if settings.get("ENESMBusSettings", {}).get("enable_save", False):
        raise ValueError("Disable hardware save before applying a profile")
    for item in [directory / (profile + ".orp"), directory / "sizes.ors"]:
        if not item.is_file():
            raise ValueError("Missing local profile or size map")
    return ["/usr/bin/openrgb", "--noautoconnect", "--profile", profile, "--verbose"]


def apply(command, options):
    for entry in Path("/proc").glob("[0-9]*/comm"):
        try:
            if entry.read_text().strip().lower() in {"openrgb", "openkraken"}:
                raise RuntimeError("Close other lighting controllers first")
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    log = result.stdout + "\n" + result.stderr
    loaded = Counter(re.findall(r"Profile loading: Succeeded for (.+?) @", log))
    if result.returncode or loaded != options["devices"] or "Profile failed to load" in log:
        raise RuntimeError("OpenRGB did not confirm the requested devices. Check the lights manually")
    if options.get("kraken"):
        from kraken import apply_ring
        apply_ring()


def main():
    parser = argparse.ArgumentParser(description="Validate a private OpenRGB profile")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    base = Path.home() / ".config"
    config = base / "workstation-setup/rgb-lighting.json"
    options = json.loads(config.read_text())
    command = plan(base / "OpenRGB", options)
    if not Path(command[0]).is_file():
        raise ValueError("Install the OpenRGB CLI first")
    if not args.apply:
        print("Profile and detector checks passed. No device access requested")
        return
    lock = Path(os.environ["XDG_RUNTIME_DIR"]) / "workstation-lighting.lock"
    with lock.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        apply(command, options)
    print("Lighting commands completed. Check the physical result")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, ImportError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error))
