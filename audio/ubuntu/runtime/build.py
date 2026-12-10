import json
import math
from itertools import pairwise
from pathlib import Path

base = Path(__file__).resolve().parent
devices = json.loads((base / "devices.json").read_text())
marker = base / "Quiet"
mode = 0 if not marker.exists() else 2 if marker.read_text().strip() == "strong" else 1
profiles = {
    "hd599": (
        "HD 599 SE · AutoEq",
        {"node.name": devices["headphones"]},
        "sennheiser-hd599-se",
    ),
    "sada": (
        "SADA V-196 · Monitor",
        {"alsa.name": devices["monitor"], "media.class": "Audio/Sink"},
        "sada-v196",
    ),
    "solo": (
        ["SoloCast · Warm", "SoloCast · Gentle", "SoloCast · Strong"][mode],
        {"node.name": devices["microphone"]},
        "hyperx-solocast",
    ),
}


def module(key):
    title, target, name = profiles[key]
    profile = json.loads((base / "profiles" / (name + ".json")).read_text())
    if (
        profile["schema_version"] != 1
        or profile["id"] != name
        or not profile["filters"]
    ):
        raise ValueError(name)
    db = profile["preamp_db"]
    bands = [
        (b["type"], b["frequency_hz"], b["gain_db"], b["q"]) for b in profile["filters"]
    ]
    mic = key == "solo"
    nodes = [
        {
            "type": "builtin",
            "name": "pre",
            "label": "linear",
            "control": {"Mult": 10 ** (db / 20), "Add": 0.0},
        }
    ]
    for i, (kind, f, g, q) in enumerate(bands):
        if (
            kind not in ("peaking", "highpass", "lowshelf", "highshelf")
            or not 0 < f < 22050
            or not q > 0
        ):
            raise ValueError(name)
        nodes.append(
            {
                "type": "builtin",
                "name": "eq" + str(i + 1),
                "label": "bq_" + kind,
                "control": {"Freq": float(f), "Gain": float(g), "Q": float(q)},
            }
        )
        if kind == "peaking" and q > 10:
            coeff = []
            for rate in [44100, 48000, 88200, 96000, 192000]:
                w = 2 * math.pi * f / rate
                a = 10 ** (g / 40)
                alpha = math.sin(w) / (2 * q)
                coeff.append(
                    {
                        "rate": rate,
                        "b0": 1 + alpha * a,
                        "b1": -2 * math.cos(w),
                        "b2": 1 - alpha * a,
                        "a0": 1 + alpha / a,
                        "a1": -2 * math.cos(w),
                        "a2": 1 - alpha / a,
                    }
                )
            nodes[-1] = {
                "type": "builtin",
                "name": "eq" + str(i + 1),
                "label": "bq_raw",
                "config": {"coefficients": coeff},
            }
    if mic:
        nodes.append(
            {
                "type": "ladspa",
                "name": "voice",
                "plugin": str(base / "voice.so"),
                "label": "solo_voice",
                "control": {
                    "Gate dB": -54.0,
                    "Compressor dB": -38.0,
                    "Noise": float(mode),
                },
            }
        )
    links = [
        {"output": a["name"] + ":Out", "input": b["name"] + ":In"}
        for a, b in pairwise(nodes)
    ]
    main = {
        "node.name": "studio." + key,
        "media.class": "Audio/Source" if mic else "Audio/Sink",
        "filter.smart": True,
        "filter.smart.name": key,
        "filter.smart.target": target,
        "priority.session": 1,
        "pulse.ignore": True,
        "node.virtual": True,
    }
    stream = {
        "node.name": "studio." + key + ".stream",
        "node.passive": True,
        "node.dont-fallback": True,
        "node.linger": True,
        "stream.dont-remix": True,
        "state.restore-props": False,
    }
    args = {
        "node.description": title,
        "media.name": title,
        "audio.position": ["MONO"] if mic else ["FL", "FR"],
        "audio.rate": 48000,
        "filter.graph": {"nodes": nodes, "links": links},
        "capture.props": stream if mic else main,
        "playback.props": main if mic else stream,
    }
    return {"name": "libpipewire-module-filter-chain", "args": args}


template = (
    Path("/usr/share/pipewire/filter-chain.conf")
    .read_text()
    .replace("log.level        = 0", "log.level        = 2")
)
(base / "studio.conf").write_text(
    template.rsplit("]", 1)[0]
    + json.dumps([module(k) for k in profiles], indent=2)[1:]
    + "\n"
)
