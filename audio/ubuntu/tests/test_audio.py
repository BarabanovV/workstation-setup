import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "runtime"))
from devices import detect
from panel import change


class Audio(unittest.TestCase):
    def test_panel_roundtrip(self):
        html = (root.parents[1] / "phonebox/linux/widgets/controls.html").read_text()
        original = {
            "pages": [{"widgets": [{"options": None}, {"options": {"html": html}}]}],
            "shortcuts": [{"id": "mic"}],
        }
        settings = copy.deepcopy(original)
        self.assertIn("phonebox.run('output-toggle')", change(settings, False))
        with self.assertRaises(ValueError):
            change(settings, False)
        change(settings, True)
        self.assertEqual(settings, original)

    def test_ambiguous_or_missing_devices(self):
        def node(name):
            return {"type": "test:Node", "info": {"props": {"node.name": name}}}

        card = {
            "type": "test:Device",
            "info": {
                "props": {"device.name": "alsa_card.test"},
                "params": {"EnumRoute": [{"available": "yes", "info": ["U27G4R"]}]},
            },
        }
        objects = [
            card,
            node("alsa_output.a.analog-stereo"),
            node("alsa_input.SoloCast"),
        ]
        self.assertEqual(detect(objects, {})["card"], "alsa_card.test")
        with self.assertRaises(SystemExit):
            detect(objects, {"MONITOR_NAME": "absent"})
        with self.assertRaises(SystemExit):
            detect(objects + [node("alsa_output.b.analog-stereo")], {})

    def test_profiles_and_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            shutil.copytree(root.parent / "profiles", d / "profiles")
            shutil.copy(root / "runtime/build.py", d)
            (d / "devices.json").write_text(
                json.dumps(
                    {"headphones": "hp", "microphone": "mic", "monitor": "display"}
                )
            )
            for mode, name in enumerate(["off", "gentle", "strong"]):
                if mode:
                    (d / "Quiet").write_text(name)
                subprocess.run([sys.executable, d / "build.py"], check=True)
                text = (d / "studio.conf").read_text()
                graphs = json.loads(
                    "["
                    + text[
                        text.index(
                            '  {\n    "name": "libpipewire-module-filter-chain"'
                        ) :
                    ]
                )
                hp, sp, mic = [m["args"]["filter.graph"]["nodes"] for m in graphs]
                self.assertEqual([len(hp), len(sp), len(mic)], [11, 4, 8])
                self.assertAlmostEqual(20 * math.log10(hp[0]["control"]["Mult"]), -6.2)
                self.assertEqual(
                    [n["control"]["Gain"] for n in sp[1:]], [-4.5, -2.5, -1.5]
                )
                self.assertEqual(mic[-1]["control"]["Noise"], mode)
                coeff = next(
                    c for c in mic[-2]["config"]["coefficients"] if c["rate"] == 48000
                )
                self.assertAlmostEqual(
                    coeff["a0"],
                    1
                    + math.sin(2 * math.pi * 323 / 48000) / (2 * 24 * 10 ** (-15 / 40)),
                )
