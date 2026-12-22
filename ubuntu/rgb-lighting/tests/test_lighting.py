import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lighting
import kraken


class LightingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.options = json.loads((Path(lighting.__file__).parent / "profile.example.json").read_text())
        self.settings = {"Detectors": {"detectors": {"Example controller": True}}}
        for name in ("warm.orp", "sizes.ors"):
            (self.directory / name).touch()

    def plan(self):
        (self.directory / "OpenRGB.json").write_text(json.dumps(self.settings))
        return lighting.plan(self.directory, self.options)

    def test_preflight(self):
        self.assertIn("warm", self.plan())
        self.settings["Detectors"]["detectors"]["unexpected"] = True
        with self.assertRaises(ValueError):
            self.plan()
        self.settings["Detectors"]["detectors"]["unexpected"] = False
        self.settings["ENESMBusSettings"] = {"enable_save": True}
        with self.assertRaises(ValueError):
            self.plan()
        self.settings.pop("ENESMBusSettings")
        self.options["profile"] = "../warm"
        with self.assertRaises(ValueError):
            self.plan()

    @patch.object(lighting.Path, "glob", return_value=[])
    @patch.object(lighting.subprocess, "run")
    def test_check_result_before_optional_ring(self, run, _):
        result = run.return_value
        result.returncode = 0
        result.stderr = ""
        result.stdout = "Profile loading: Succeeded for Example LED strip @ test"
        lighting.apply(self.plan(), self.options)
        self.options["kraken"] = True
        result.stdout += "\nProfile loading: Succeeded for extra @ test"
        with self.assertRaises(RuntimeError):
            lighting.apply(self.plan(), self.options)

    def test_ring_guards_and_cleanup(self):
        device = Mock(product_id=0x3014)
        device.lighting_info = SimpleNamespace(channel_count=1, accessories={"ring": [0x2a]})
        module = SimpleNamespace(KrakenDevice=lambda: device)
        with patch.dict(sys.modules, {"openkraken.backend.device": module}), patch.object(sys, "path", sys.path.copy()):
            kraken.apply_ring()
            device.write_lighting_frame.assert_called_once_with("ring", [(13, 9, 0)] * 40)
            device.product_id = 0
            with self.assertRaises(RuntimeError):
                kraken.apply_ring()
            self.assertEqual(device.disconnect.call_count, 2)
            self.assertEqual(device.write_lighting_frame.call_count, 1)
