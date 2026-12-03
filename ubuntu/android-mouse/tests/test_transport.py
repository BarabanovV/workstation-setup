import struct
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bin'))
from android_mouse import Transport, Service, HID_ID, DEVICE, DESCRIPTOR, create_packet, input_packet, pointer_surface


class TransportChecks(unittest.TestCase):
    def test_wire_packets_use_mouse_only_and_preserve_signed_motion(self):
        packet = create_packet()
        kind, identity, vendor, product, length = struct.unpack_from('>BHHHB', packet)
        self.assertEqual((kind, identity, vendor, product), (12, HID_ID, 0, 0))
        self.assertEqual(packet[8:8 + length], DEVICE.encode())
        self.assertEqual(struct.unpack_from('>H', packet, 8 + length)[0], len(DESCRIPTOR))
        self.assertEqual(packet[10 + length:], DESCRIPTOR)
        packet = input_packet(-270, 350, -1, 2, 5)
        self.assertEqual(struct.unpack_from('>BHH', packet), (13, HID_ID, 7))
        self.assertEqual(struct.unpack_from('<Bhhbb', packet, 5), (5, -270, 350, -1, 2))

    def test_invalid_reports_are_rejected_before_io(self):
        for value in [(32768, 0, 0, 0, 0), (0, -32769, 0, 0, 0), (0, 0, 128, 0, 0), (0, 0, 0, 0, 32)]:
            with self.assertRaises(ValueError): input_packet(*value)

    def test_end_releases_all_buttons_before_destroying_only_our_device(self):
        t = Transport({'server': '/unused', 'serial': 'fixture'})
        t.created = True; t.channel = Mock()
        t.end()
        packet = t.channel.sendall.call_args.args[0]
        self.assertEqual(struct.unpack_from('<Bhhbb', packet, 5), (0, 0, 0, 0, 0))
        self.assertEqual(packet[12:], struct.pack('>BH', 14, HID_ID))
        self.assertFalse(t.created)

    def test_cleanup_removes_only_its_forward_file_and_child(self):
        t = Transport({'server': '/unused', 'serial': 'fixture'})
        t.port = 12345; t.remote = '/data/local/tmp/ws-android-mouse-fixture.jar'
        t.process = Mock(); t.process.wait.return_value = 0
        t.channel = Mock(); process = t.process; channel = t.channel
        with patch.object(t, 'run') as command:
            t.close()
        process.terminate.assert_called_once(); channel.close.assert_called_once()
        self.assertEqual(command.call_args_list[0].args, ('forward', '--remove', 'tcp:12345'))
        self.assertEqual(command.call_args_list[1].args, ('shell', 'rm', '-f', '/data/local/tmp/ws-android-mouse-fixture.jar'))
        self.assertIsNone(t.channel); self.assertIsNone(t.process)

    def test_wireless_or_unauthorized_device_is_not_used(self):
        t = Transport({'adb': '/fixture/adb', 'server': __file__, 'serial': 'fixture'})
        for devices in [b'fixture device product:test transport_id:1\n', b'fixture unauthorized usb:1-1\n']:
            with patch('android_mouse.subprocess.check_output', return_value=devices), patch.object(t, 'run') as run:
                with self.assertRaises(ValueError): t.connect()
                run.assert_not_called()

    def service(self):
        s = Service.__new__(Service)
        s.transport = Mock(); s.transport.process.poll.return_value = None
        s.active = True; s.last = time.monotonic() - 3; s.deadline = time.monotonic() + 3; s.bus = Mock()
        s.generation = 1; s.pointer_stop = None
        s.started = time.monotonic(); s.session_reports = 1
        return s

    def test_missing_heartbeat_or_dead_server_releases_mouse_and_notifies_shell(self):
        for dead in (False, True):
            s = self.service()
            if dead:
                s.last = time.monotonic(); s.transport.process.poll.return_value = 1
            s.tick()
            self.assertFalse(s.active)
            s.transport.end.assert_called_once(); s.bus.emit_signal.assert_called_once()

    def test_failed_begin_cleans_up_and_never_accepts_input(self):
        s = self.service(); s.active = False; s.error = ''
        s.transport.begin.side_effect = ValueError('USB unavailable')
        invocation = Mock()
        parameters = Mock(); parameters.unpack.return_value = (3,)
        s.call(None, None, None, None, 'Begin', parameters, invocation)
        self.assertFalse(s.active); s.transport.close.assert_called_once()
        invocation.return_dbus_error.assert_called_once()
        parameters = Mock(); parameters.unpack.return_value = (10, 0, 0, 0, 1)
        s.call(None, None, None, None, 'Input', parameters, Mock())
        s.transport.send.assert_not_called()

    def test_hard_deadline_releases_even_if_heartbeat_keeps_arriving(self):
        s = self.service(); s.last = time.monotonic(); s.deadline = time.monotonic() - 1
        s.tick()
        self.assertFalse(s.active)
        s.transport.end.assert_called_once()
        s.bus.call.assert_called_once()

    def test_surface_coordinates_require_one_unrotated_pointer(self):
        sprite = '* Layer 0xabcdef (Sprite#0)\n  transform\n  1.0000 0.0000 20.5000\n  0.0000 1.0000 -10.5000\n'
        self.assertEqual(pointer_surface(sprite), (20.5, -10.5))
        for dump in ['', sprite + sprite, sprite.replace('1.0000 0.0000', '0.0000 1.0000')]:
            with self.assertRaises(ValueError): pointer_surface(dump)

    def test_stale_top_return_cannot_stop_a_new_session(self):
        s = self.service()
        s.return_from_top(0, 'old')
        self.assertTrue(s.active)
        s.return_from_top(1, 'android-top-edge')
        self.assertFalse(s.active)

    def test_heartbeats_without_forwarded_mouse_input_cannot_hold_capture(self):
        s = self.service(); s.last = time.monotonic(); s.started = time.monotonic() - 3; s.session_reports = 0
        s.tick()
        self.assertFalse(s.active)
        s.transport.end.assert_called_once()


if __name__ == '__main__':
    unittest.main()
