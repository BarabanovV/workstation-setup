#!/usr/bin/env python3
"""Preview, add or remove only this kit's fixed shortcut definitions on the local agent."""
import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

API = "http://127.0.0.1:8765/api/settings"
BIN = Path.home() / ".local/share/workstation-setup/phonebox/bin"
RECIPE = Path(__file__).with_name("shortcuts.json")
FIELDS = ("cmd", "args", "value", "toggle")


class LocalRequests(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def definitions(mic_only):
    desired = json.loads(RECIPE.read_text(encoding="utf-8"))
    for item in desired:
        if item["cmd"].startswith("@bin/"):
            item["cmd"] = str(BIN / item["cmd"].removeprefix("@bin/"))
    return [s for s in desired if not mic_only or s["id"] == "ws11-mic"]


def plan(settings, desired, remove):
    existing = settings["shortcuts"]
    selected = {s["id"]: s for s in desired}
    found = set()
    changes = []
    for s in existing:
        key = s.get("id")
        if key not in selected:
            continue
        # Extra execution fields (cwd, environment, macros, etc.) belong to the owner.
        extra = set(s) - set(selected[key]) - {"icon", "color"}
        if key in found or extra or any(s.get(k) != selected[key].get(k) for k in FIELDS):
            raise ValueError(f"Existing shortcut differs: {key}. Resolve it in the editor first.")
        found.add(key)
        if remove:
            changes.append(key)
    if remove:
        return [s for s in existing if s.get("id") not in found], changes
    additions = [s for s in desired if s["id"] not in found]
    return existing + additions, [s["id"] for s in additions]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mic-only", action="store_true")
    parser.add_argument("--remove", action="store_true", help="plan removal instead of insertion")
    parser.add_argument("--apply", action="store_true", help="save this plan to the agent")
    args = parser.parse_args()
    client = build_opener(ProxyHandler({}), LocalRequests())
    with client.open(API, timeout=4) as response:
        version = response.headers.get("X-Config-Version")
        settings = json.load(response)
    shortcuts, changes = plan(settings, definitions(args.mic_only), args.remove)
    print("Remove" if args.remove else "Add", len(changes), "shortcut(s)", *changes, sep="\n")
    if not changes or not args.apply:
        return
    if not version:
        raise ValueError("Agent did not supply X-Config-Version. No changes saved.")
    settings["shortcuts"] = shortcuts
    req = Request(API, data=json.dumps(settings).encode(), method="PUT",
                  headers={"Content-Type": "application/json", "X-Config-Version": version})
    with client.open(req, timeout=10) as response:
        print("Agent response:", response.status)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        sys.exit(f"PhoneBox returned HTTP {exc.code}. Refresh the editor and run the preview again.")
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(str(exc))
