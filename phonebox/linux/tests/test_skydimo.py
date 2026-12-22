import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skydimo'))

import bridge


class MusicOutput(unittest.TestCase):
    def test_follow_default_without_restarting_unchanged_capture(self):
        for mode in ('horizontal', 'vertical'):
            with self.subTest(mode=mode):
                display = bridge.Display.__new__(bridge.Display)
                display.mixer = Mock()
                display.mixer.get_state.return_value = bridge.Gvc.MixerControlState.READY
                sink = display.mixer.get_default_sink.return_value
                display.image = Mock()
                display.draw = Mock()
                display.change(mode)
                with patch.object(bridge, 'pipeline') as pipeline:
                    sink.get_name.return_value = 'speakers'
                    display.follow_output()
                    display.follow_output()
                    self.assertEqual(pipeline.call_count, 1)
                    self.assertEqual(pipeline.call_args.args[1], 'speakers.monitor')
                    sink.get_name.return_value = 'headphones'
                    display.follow_output()
                    self.assertEqual(pipeline.call_args.args[1], 'headphones.monitor')
                    pipeline.return_value.set_state.assert_called_once_with(bridge.Gst.State.NULL)
                    display.mixer.get_default_sink.return_value = None
                    display.follow_output()
                    self.assertIsNone(display.source)
                    self.assertEqual(pipeline.call_count, 2)
                    display.mixer.get_default_sink.return_value = sink
                    display.follow_output()
                    self.assertEqual(pipeline.call_count, 3)
                    self.assertEqual(display.mode, mode)
