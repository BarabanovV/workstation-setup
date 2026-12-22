from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import send


class ShareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.device = self.root / "device"
        self.enterContext(patch.object(send, "DEVICE", self.device))
        self.run_command = self.enterContext(patch.object(send.subprocess, "run"))

    def test_address_is_optional_and_files_are_arguments(self):
        file = self.root / "--test name"
        file.touch()
        send.send_files([file])
        self.run_command.assert_called_once_with(["/usr/bin/bluetooth-sendto", str(file)], check=True)
        self.device.write_text(":".join(["AB"] * 6))
        send.send_files([file])
        self.assertTrue(self.run_command.call_args.args[0][1].startswith("--device="))

    def test_bad_address_and_directories_rejected(self):
        self.device.write_text("invalid")
        with self.assertRaises(ValueError):
            send.send_text("sample")
        self.device.unlink()
        with self.assertRaises(ValueError):
            send.send_files([self.root])
        self.run_command.assert_not_called()

    def test_temporary_text_removed_even_after_cancellation(self):
        def cancel(args, check):
            self.file = Path(args[-1])
            self.assertEqual(self.file.read_text(), "test ✓")
            self.assertEqual(self.file.parent.stat().st_mode & 0o077, 0)
            raise subprocess.CalledProcessError(1, args)

        self.run_command.side_effect = cancel
        with self.assertRaises(subprocess.CalledProcessError):
            send.send_text("test ✓")
        self.assertFalse(self.file.exists())
