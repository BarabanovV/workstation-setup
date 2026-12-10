import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import panel
import studio


class Audio(unittest.TestCase):
    def setUp(self):
        self.ids = {r: "{" + str(uuid.uuid4()) + "}" for r in studio.ROLES}
        self.devices = [("Capture" if r == "mic" else "Render", self.ids[r], name)
                        for r, name in studio.DEFAULTS.items()]

    def test_select(self):
        self.devices.append(("Render", str(uuid.uuid4()), "Realtek Digital Output Realtek(R) Audio"))
        self.assertEqual(studio.resolve(self.devices, studio.DEFAULTS), self.ids)
        with self.assertRaises(ValueError):
            studio.resolve(self.devices, dict(studio.DEFAULTS, headphones="Realtek"))
        with self.assertRaises(ValueError):
            studio.resolve(self.devices, dict(studio.DEFAULTS, mic="U27G4R"))
        with self.assertRaises(ValueError):
            studio.resolve(self.devices, dict(studio.DEFAULTS, speakers=self.ids["headphones"]))

    def test_profiles(self):
        auto = studio.render(self.ids).decode().split("Device: ")[1:]
        flat = studio.render(self.ids, True).decode().split("Device: ")[1:]
        self.assertEqual([block.count("Filter ") for block in auto], [10, 3, 6])
        self.assertEqual(auto[1:], flat[1:])
        self.assertNotIn("Preamp:", flat[0])
        self.assertNotIn("Filter ", flat[0])
        for block, key in zip(auto, self.ids.values()):
            self.assertTrue(block.startswith(key))
            self.assertEqual(block.count("Preamp:"), 1)
        self.assertIn("LSC Fc 105 Hz Gain 6.1 dB Q 0.7", auto[0])
        self.assertIn("HSC Fc 10000 Hz", auto[0])
        self.assertIn("HPQ Fc 76 Hz Q 0.7071067811865476", auto[2])
        self.assertIn("323 Hz Gain -15 dB Q 24", auto[2])
        self.assertIn("Filter6=15", studio.peace_preset(self.ids["headphones"]).decode())

    def test_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.txt"
            state = Path(tmp) / "local"
            original = b"\xef\xbb\xbf# user\r\nInclude: example.txt\r\n"
            config.write_bytes(original)
            studio.install(config, state, self.ids)
            self.assertEqual(json.loads((state / "devices.json").read_text()), self.ids)
            with self.assertRaises(ValueError):
                studio.install(config, state, self.ids)
            for mode in ("flat", "autoeq"):
                studio.switch_config(config, state, mode)
                self.assertEqual(config.read_bytes(), studio.render(self.ids, mode == "flat"))
            config.write_bytes(b"edited")
            with self.assertRaises(ValueError):
                studio.switch_config(config, state, "uninstall")
            self.assertEqual(config.read_bytes(), b"edited")
            config.write_bytes(studio.render(self.ids))
            marker = state / "phonebox-enabled"
            marker.touch()
            with self.assertRaises(ValueError):
                studio.switch_config(config, state, "uninstall")
            marker.unlink()
            studio.switch_config(config, state, "uninstall")
            self.assertEqual(config.read_bytes(), original)
            self.assertFalse(state.exists())

    def test_button(self):
        html = (ROOT.parents[1] / "phonebox/windows/controls.html").read_text(encoding="utf-8")
        widget = dict(id="win-controls", options=dict(html=html))
        settings = dict(pages=[dict(id="windows", widgets=[widget])], shortcuts=[dict(id="mic")])
        original = copy.deepcopy(settings)
        binding = panel.shortcut(self.ids, "SoundVolumeView.exe")
        self.assertIn(studio.endpoint_id(self.ids["speakers"]), binding["args"])
        self.assertNotIn(self.ids["mic"], binding["args"])
        panel.change(settings, binding)
        self.assertIn("windows-output", widget["options"]["html"])
        self.assertIn("windows-mic", widget["options"]["html"])
        self.assertIn("expanded ? 13 : 9", widget["options"]["html"])
        with self.assertRaises(ValueError):
            panel.change(settings, binding)
        panel.change(settings, binding, True)
        self.assertEqual(settings, original)
        with self.assertRaises(ValueError):
            panel.controls("<div>custom</div>")
