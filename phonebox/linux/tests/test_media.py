#!/usr/bin/python3
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
import importlib.util
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bin'))

import media_bridge as m


class Bus:
    def __init__(self):
        self.calls = []

    def call_sync(self, name, path, interface, method, args, *_):
        self.calls.append((name, interface, method, args.unpack() if args else None))


class MediaChecks(unittest.TestCase):
    def setUp(self):
        local = patch.object(m, 'LOCAL', Path('/nonexistent/phonebox-test-settings.json'))
        local.start()
        self.addCleanup(local.stop)

    def test_launcher_uses_a_private_profile_with_spaces_without_copying_regular_data(self):
        spec = importlib.util.spec_from_file_location('youtube_app', Path(m.__file__).with_name('youtube-app.py'))
        launcher = importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)
        with tempfile.TemporaryDirectory() as temporary:
            settings = Path(temporary) / 'local.json'
            directory = Path(temporary) / 'YouTube profile'
            settings.write_text(json.dumps({'youtube_data_dir': str(directory)}))
            with patch.object(launcher, 'LOCAL', settings):
                arguments = launcher.command()
            self.assertIn('--user-data-dir=' + str(directory), arguments)
            self.assertIn('--app=https://www.youtube.com/', arguments)
            self.assertEqual(list(directory.iterdir()), [])
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)

    def test_isolated_profile_rejects_regular_chrome_even_if_it_plays_youtube(self):
        class Reply:
            def __init__(self, value): self.value = value
            def unpack(self): return (self.value,)

        class ChromeBus:
            def call_sync(self, name, path, interface, method, args, *_):
                if method == 'ListNames':
                    return Reply(['org.mpris.MediaPlayer2.chromium.regular', 'org.mpris.MediaPlayer2.chromium.youtube'])
                if args.unpack() == ('org.mpris.MediaPlayer2',):
                    return Reply({'Identity': 'Google Chrome'})
                return Reply({'Metadata': {'xesam:title': name, 'xesam:url': 'https://www.youtube.com/watch?v=id'},
                              'PlaybackStatus': 'Playing', 'CanPlay': True})

        with patch.object(m, 'youtube_directory', return_value=Path('/youtube-profile')), \
                patch.object(m, 'youtube_process_matches', side_effect=lambda bus, name, directory: name.endswith('.youtube')):
            self.assertTrue(m.youtube(ChromeBus())['_bus'].endswith('.youtube'))
        with patch.object(m, 'youtube_directory', return_value=Path('/youtube-profile')), \
                patch.object(m, 'youtube_process_matches', return_value=False):
            self.assertFalse(m.youtube(ChromeBus())['available'])

    def test_process_profile_matches_its_browser_lock_owner(self):
        class Reply:
            def unpack(self): return (123,)
        bus = unittest.mock.Mock()
        bus.call_sync.return_value = Reply()
        for owner, expected in (('workstation-123', True), ('workstation-999', False), ('other-host-123', False)):
            with patch.object(Path, 'readlink', return_value=Path(owner)), patch.object(m.socket, 'gethostname', return_value='workstation'):
                self.assertEqual(m.youtube_process_matches(bus, 'browser', Path('/youtube-profile')), expected)

    def test_youtube_volume_rejects_other_browser_processes_and_unknown_owners(self):
        class Reply:
            def unpack(self): return (123,)
        bus = unittest.mock.Mock(); bus.call_sync.return_value = Reply()
        graph = []
        for identity, pid in ((1, '124'), (2, '999'), (3, None)):
            graph.append({'id': identity, 'type': 'PipeWire:Interface:Node', 'info': {
                'props': {'media.class': 'Stream/Output/Audio', 'application.name': 'Google Chrome',
                          'application.process.id': pid}, 'params': {'Props': [{'channelVolumes': [1], 'mute': False}]}}})
        with patch.object(m, 'descendant', side_effect=lambda pid, parent: pid == 124 and parent == 123):
            self.assertEqual([p['id'] for p in m.volume_nodes(bus, 'youtube', 'isolated-browser', graph)], [1])

    def test_youtube_window_title_matches_without_translated_status_or_notifications(self):
        self.assertTrue(m.youtube_window_title('Video title', '(428) Video title - YouTube: воспроизводится аудио (Personal)'))
        self.assertTrue(m.youtube_window_title('Video title', 'Video title - YouTube - Google Chrome (Work)'))
        self.assertTrue(m.youtube_window_title('Video title', 'Video title - YouTube'))
        self.assertFalse(m.youtube_window_title('Duolingo', '(428) Video title - YouTube: воспроизводится аудио (Personal)'))
        self.assertFalse(m.youtube_window_title('Video title', 'Video title - Duolingo - Google Chrome'))
        self.assertFalse(m.youtube_window_title('Video title', 'Video title - YouTube clone - Google Chrome'))

    def test_foreign_and_unverified_chrome_media_is_not_youtube(self):
        class Reply:
            def __init__(self, value): self.value = value
            def unpack(self): return (self.value,)

        class ChromeBus:
            def call_sync(self, name, path, interface, method, args, *_):
                if method == 'ListNames':
                    return Reply(['org.mpris.MediaPlayer2.chromium.test'])
                if args.unpack() == ('org.mpris.MediaPlayer2',):
                    return Reply({'Identity': 'Google Chrome'})
                return Reply({'Metadata': metadata, 'PlaybackStatus': 'Playing', 'CanPlay': True})

        metadata = {'xesam:title': 'Video title', 'mpris:artUrl': 'file:///tmp/.com.google.Chrome.image'}
        with patch.object(m, 'youtube_window_matches', return_value=True):
            self.assertTrue(m.youtube(ChromeBus())['available'])
        with patch.object(m, 'youtube_window_matches', return_value=False):
            self.assertFalse(m.youtube(ChromeBus())['available'])
        for address in ('https://www.duolingo.com/learn', 'https://open.spotify.com/track/1',
                        'https://www.youtube.com.evil.test/watch?v=id'):
            metadata['xesam:url'] = address
            with patch.object(m, 'youtube_window_matches', return_value=True):
                self.assertFalse(m.youtube(ChromeBus())['available'])
        metadata['xesam:url'] = 'https://www.youtube.com/watch?v=id'
        with patch.object(m, 'youtube_window_matches', return_value=False):
            self.assertTrue(m.youtube(ChromeBus())['available'])

    def test_unavailable_youtube_blocks_all_commands_and_volume(self):
        bus = Bus()
        with patch.object(m, 'youtube', return_value=m.absent('youtube')), patch.object(m, 'volume_nodes') as nodes:
            for action in ('playpause', 'seek', 'volume', 'mute'):
                with self.assertRaises(ValueError):
                    m.control(bus, 'youtube', action, 50)
            nodes.assert_not_called()
        self.assertEqual(bus.calls, [])
        with patch.object(m, 'youtube', return_value=m.absent('youtube')), patch.object(m, 'spotify', return_value=m.absent('spotify')), \
                patch.object(m, 'volume_nodes', return_value=[{'channels': [1], 'mute': False}]):
            player = m.sample(None)['players']['youtube']
            self.assertFalse(player['can_volume'])
            self.assertEqual(player['title'], '')

    def test_selected_player_stays_selected_when_the_other_starts(self):
        players = {'spotify': m.absent('spotify') | {'available': True, 'playing': True},
                   'youtube': m.absent('youtube')}
        with patch.object(m, 'spotify', return_value=players['spotify']), patch.object(m, 'youtube', return_value=players['youtube']), \
                patch.object(m, 'mode', return_value='youtube'):
            self.assertEqual(m.sample(None)['selected'], 'youtube')
        with patch.object(m, 'read_json', return_value={'mode': 'auto'}):
            self.assertEqual(m.mode(), 'spotify')

    def test_manual_choice_and_seek_revision_survive_restart(self):
        players = {'spotify': m.absent('spotify') | {'available': True, 'playing': True, 'track_key': 'a'},
                   'youtube': m.absent('youtube') | {'available': True, 'track_key': 'b'}}
        with patch.object(m, 'spotify', return_value=players['spotify']), patch.object(m, 'youtube', return_value=players['youtube']), \
                patch.object(m, 'mode', return_value='youtube'):
            previous = {'players': {'spotify': {'track_key': 'a', 'seek_token': 7}, 'youtube': {'track_key': 'old', 'seek_token': 15}}}
            value = m.sample(None, previous)
        self.assertEqual(value['selected'], 'youtube')
        self.assertEqual(value['players']['spotify']['seek_token'], 7)
        self.assertEqual(value['players']['youtube']['seek_token'], 16)

    def test_native_fallback_is_not_mislabeled_spotify(self):
        with patch.object(m, 'request', return_value={'media': {'app': 'Chromium', 'title': 'Video'}}):
            self.assertFalse(m.spotify()['available'])

    def test_artwork_is_bounded_image_only_no_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            private = Path(tmp) / 'not-an-image'
            private.write_text('must not be exposed')
            self.assertEqual(m.browser_cover(private.as_uri()), '')
            with tempfile.NamedTemporaryFile(prefix='.com.google.Chrome.', dir='/tmp') as image:
                image.write(b'\x89PNG\r\n\x1a\nimage'); image.flush()
                self.assertTrue(m.browser_cover(Path(image.name).as_uri()).startswith('data:image/png;base64,'))
                link = Path('/tmp') / ('.com.google.Chrome.link-' + Path(tmp).name)
                try:
                    link.symlink_to(image.name)
                    self.assertEqual(m.browser_cover(link.as_uri()), '')
                finally:
                    link.unlink()

    def test_seek_targets_current_track_and_rejects_stale_ui(self):
        bus = Bus()
        current = m.absent('youtube') | {'available': True, 'can_seek': True, 'duration_ms': 100000,
                                         'track_key': 'current', '_track': '/track/one', '_bus': 'browser'}
        saved = {'players': {'youtube': {'track_key': 'current', 'seek_token': 17}}}
        with patch.object(m, 'youtube', return_value=current), patch.object(m, 'read_json', return_value=saved):
            m.control(bus, 'youtube', 'seek', 17.25)
            self.assertEqual(bus.calls[-1], ('browser', m.IFACE, 'SetPosition', ('/track/one', 25000000)))
            with self.assertRaises(ValueError):
                m.control(bus, 'youtube', 'seek', 16.25)
            current['track_key'] = 'another-video'
            with self.assertRaises(ValueError):
                m.control(bus, 'youtube', 'seek', 17.25)
        self.assertEqual(len(bus.calls), 1)

    def test_commands_are_source_specific(self):
        bus = Bus()
        props = {'Metadata': {'mpris:trackid': '/track/song', 'mpris:length': 100000000,
                              'xesam:title': 'Song', 'xesam:artist': ['Artist']}, 'CanSeek': True}
        with patch.object(m, 'properties', return_value=props):
            m.control(bus, 'spotify', 'playpause')
        self.assertEqual(bus.calls[-1][0], 'org.mpris.MediaPlayer2.spotify')
        self.assertEqual(bus.calls[-1][2], 'PlayPause')
        with self.assertRaises(ValueError):
            m.control(bus, 'youtube', 'next')
        with self.assertRaises(ValueError):
            m.control(bus, 'arbitrary', 'playpause')

    def test_application_volume_does_not_change_master_or_ducking_scalar(self):
        nodes = [{'id': 109, 'serial': 42, 'channels': [.109553, .109553], 'mute': False}]
        self.assertEqual(m.volume_info(nodes)['volume_percent'], 48)
        with patch.object(m.subprocess, 'run') as run:
            m.set_app_volume(nodes, percent=50)
            command = run.call_args.args[0]
            self.assertEqual(command[:4], ['pw-cli', 'set-param', '109', 'Props'])
            self.assertEqual(json.loads(command[4]), {'channelVolumes': [.125, .125]})
            m.set_app_volume(nodes, mute=True)
            self.assertEqual(json.loads(run.call_args.args[0][4]), {'mute': True})
        with self.assertRaises(ValueError):
            m.set_app_volume(nodes, percent=101)


if __name__ == '__main__':
    unittest.main()
