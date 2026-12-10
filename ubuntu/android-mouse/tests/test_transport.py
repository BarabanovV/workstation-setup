import struct
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bin'))
from android_mouse import Transport, Service, HID_ID, DEVICE, DESCRIPTOR, create_packet, input_packet, pointer_surface, display_size, entry_delta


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

    def test_entry_uses_logical_display_and_never_calibrates_on_the_top_edge(self):
        frame = 'Viewport INTERNAL: displayId=0, orientation=1, logicalFrame=[0, 0, 1560, 720]'
        self.assertEqual(display_size(frame + '\n' + frame), (1560, 720))
        for dump in ['', frame + '\n' + frame.replace('1560', '720')]:
            with self.assertRaises(ValueError): display_size(dump)
        for f in [0, .2, .5, .8, 1]:
            dx, dy = entry_delta(1560, 720, f)
            self.assertLessEqual(abs(779.5 + dx - 1559 * f), .51)
            self.assertEqual(dy, -328)
        for f in [-.1, 1.2, float('nan')]:
            with self.assertRaises(ValueError): entry_delta(1560, 720, f)

    def test_top_exit_uses_actual_position_and_cancels_android_edge_hover(self):
        s = self.service()
        s.width = 1560
        s.phone_pointer = (1159.25, -10.)
        s.stop('android-top-edge')
        self.assertEqual(s.bus.emit_signal.call_args.args[-1].unpack(), ('android-top-edge', .75))
        s.transport.end.assert_called_once_with(leave_edge=True)
        t = Transport({'server': '/unused', 'serial': 'fixture'})
        t.created = True; t.channel = Mock()
        t.end(leave_edge=True)
        packet = t.channel.sendall.call_args.args[0]
        self.assertEqual(packet, input_packet(0, 0, 0, 0, 0) + input_packet(0, 48, 0, 0, 0) + struct.pack('>BH', 14, HID_ID))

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
        s.generation = 1; s.pointer_stop = None; s.phone_pointer = None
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

    def test_ruler_syncs_once_after_motion_and_clamps_endpoints(self):
        for x, fraction in [(-12, 0), (769.5, .5), (1550, 1)]:
            s = self.service()
            s.width = 1560
            s.vertical_direction = s.buttons = 0
            s.last_horizontal = 10
            s.transport.pointer.return_value = (x, 30)
            stopped = Mock()
            stopped.wait.side_effect = [False] * 3 + [True]
            stopped.is_set.return_value = False
            with patch('android_mouse.time.monotonic', side_effect=[10.02, 10.11, 10.2]):
                s.watch_pointer(1, stopped)
            s.transport.pointer.assert_called_once()
            s.bus.emit_signal.assert_called_once()
            self.assertEqual(s.bus.emit_signal.call_args.args[-1].unpack(), (fraction, 1560))

    def test_top_check_does_not_wait_for_horizontal_settling(self):
        s = self.service()
        s.width = 1560
        s.vertical_direction = -1
        s.buttons = 0
        s.top_armed = False
        s.last_horizontal = s.last_vertical = time.monotonic()
        s.transport.pointer.return_value = (20, -10)
        stopped = Mock()
        stopped.wait.side_effect = [False, True]
        stopped.is_set.return_value = False
        with patch('android_mouse.GLib.idle_add') as schedule:
            s.watch_pointer(1, stopped)
        schedule.assert_called_once_with(s.return_from_top, 1, 'android-top-edge')

    def test_old_horizontal_sample_cannot_move_the_arrow_back(self):
        s = self.service()
        s.width = 1560
        s.vertical_direction = s.buttons = 0
        s.last_horizontal = 1
        def read():
            s.last_horizontal = time.monotonic()
            return (100, 30)
        s.transport.pointer.side_effect = read
        stopped = Mock()
        stopped.wait.side_effect = [False, True]
        stopped.is_set.return_value = False
        s.watch_pointer(1, stopped)
        s.bus.emit_signal.assert_not_called()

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
