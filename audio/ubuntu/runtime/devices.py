import json
import subprocess
import sys
from pathlib import Path


def one(values, label, explicit):
    if explicit:
        if explicit in values:
            return explicit
        raise SystemExit(f"Unknown {label}. Check wpctl status -n.")
    if len(values) != 1:
        raise SystemExit(
            f"Expected one {label}. Set the matching environment variable from the README."
        )
    return values[0]


def detect(objects, env):
    hp = []
    mics = []
    cards = []
    display = env.get("MONITOR_NAME", "U27G4R")
    for item in objects:
        info = item.get("info", {})
        props = info.get("props", {})
        name = props.get("node.name", "")
        if item["type"].endswith(":Node"):
            if name.startswith("alsa_output.") and name.endswith(".analog-stereo"):
                hp.append(name)
            if name.startswith("alsa_input.") and "solocast" in name.lower():
                mics.append(name)
        if item["type"].endswith(":Device") and props.get("device.name", "").startswith(
            "alsa_card."
        ):
            for r in info.get("params", {}).get("EnumRoute", []):
                if display in r.get("info", []) and r.get("available") == "yes":
                    cards.append(props["device.name"])
    return {
        "headphones": one(hp, "analog stereo output", env.get("HEADPHONE_NODE")),
        "microphone": one(mics, "SoloCast input", env.get("MIC_NODE")),
        "card": one(cards, "connected monitor audio route", env.get("MONITOR_CARD")),
        "monitor": display,
    }


if __name__ == "__main__":
    import os

    objects = json.loads(subprocess.check_output(["pw-dump"], timeout=8))
    Path(sys.argv[1]).write_text(
        json.dumps(detect(objects, os.environ), indent=2) + "\n"
    )
