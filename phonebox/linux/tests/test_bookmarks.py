import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bin'))
import media_bridge as m
import youtube_bookmarks as b
import youtube_sessions as s

VIDEO = 'abc123DEF_0'
OTHER = 'abc123DEF_1'
URL = 'https://www.youtube.com/watch?v=' + VIDEO


def text(value, wide=False):
    raw = value.encode('utf-16-le' if wide else 'utf-8')
    return struct.pack('<i', len(raw) // (2 if wide else 1)) + raw + b'\0' * (-len(raw) % 4)


def pickled(raw):
    return struct.pack('<I', len(raw)) + raw


def record(code, raw=b''):
    return struct.pack('<HB', len(raw) + 1, code) + raw


def pair(code, first, second):
    return record(code, struct.pack('<ii', first, second))


def navigation(tab, index, url=URL, title='Demo - YouTube'):
    return record(6, pickled(struct.pack('<ii', tab, index) + text(url) + text(title, True)))


def session(*extra):
    return b'SNSS\x03\0\0\0' + b''.join([
        pair(0, 10, 11), record(15, pickled(struct.pack('<i', 10) + text('www.youtube.com_/'))),
        pair(8, 10, 0), pair(7, 11, 0), navigation(11, 0), record(255), *extra])


class Bookmarks(unittest.TestCase):
    def test_selected_navigation_wins_over_last_updated_history_entry(self):
        raw = session(navigation(11, 1, 'https://www.youtube.com/watch?v=' + OTHER),
                      pair(7, 11, 1), navigation(11, 0))
        self.assertEqual(s.selected_pages(raw)[0]['video_id'], OTHER)

    def test_closed_tabs_and_windows_are_not_bookmarked(self):
        for code, identity in ((16, 11), (17, 10)):
            self.assertEqual(s.selected_pages(session(record(code, struct.pack('<i', identity) + b'\0' * 12))), [])

    def test_selected_tab_and_pruned_navigation_indices(self):
        raw = session(pair(0, 10, 12), pair(2, 11, 0), pair(2, 12, 1), pair(8, 10, 1),
                      navigation(12, 3, 'https://www.youtube.com/watch?v=' + OTHER), pair(7, 12, 3),
                      record(24, struct.pack('<iii', 12, 0, 2)))
        self.assertEqual(s.selected_pages(raw)[0]['video_id'], OTHER)
        self.assertEqual(s.selected_pages(raw + pair(5, 12, 1)), [])

    def test_sessions_require_marker_complete_records_and_supported_version(self):
        bad = [session()[:-1], session()[:-3], session() + b'\x08', session().replace(b'SNSS\x03', b'SNSS\x05', 1),
               session() + record(6, b'invalid'), session() + record(255, b'x'), session() + record(99)]
        for value in bad:
            with self.subTest(length=len(value)), self.assertRaises((ValueError, UnicodeError)):
                s.selected_pages(value)
        without_marker = session().replace(record(255), b'')
        with self.assertRaises(ValueError):
            s.selected_pages(without_marker)

    def test_urls_are_canonical_and_reject_foreign_hosts_or_paths(self):
        for address in (URL + '&list=demo&t=8s', 'https://youtu.be/' + VIDEO, 'https://www.youtube.com/shorts/' + VIDEO):
            self.assertEqual(s.canonical_video(address), {'video_id': VIDEO, 'url': URL})
        for address in ('https://www.duolingo.com/watch?v=' + VIDEO, 'https://www.youtube.com.evil.test/watch?v=' + VIDEO,
                        'https://user@www.youtube.com/watch?v=' + VIDEO, 'https://www.youtube.com:444/watch?v=' + VIDEO,
                        'http://www.youtube.com/watch?v=' + VIDEO, 'https://www.youtube.com/watch?v=../private'):
            self.assertIsNone(s.canonical_video(address))

    def test_reader_rejects_symlink_and_session_rotation(self):
        with tempfile.TemporaryDirectory() as name:
            file = Path(name) / 'Apps_1'; file.write_bytes(session())
            with patch.object(s, 'open_session', return_value=file):
                self.assertEqual(s.read_current(name, 123)[0]['video_id'], VIDEO)
            link = Path(name) / 'Apps_2'; link.symlink_to(file)
            with patch.object(s, 'open_session', return_value=link), self.assertRaises(OSError):
                s.read_current(name, 123)
            with patch.object(s, 'open_session', side_effect=[file, link]), self.assertRaises(ValueError):
                s.read_current(name, 123)

    def test_marks_append_to_one_private_note_and_preserve_manual_text(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name) / 'YouTube'; video = {'video_id': VIDEO, 'url': URL}
            first = b.save_mark(folder, video, 'Demo [title]', '<Channel>', 755900)
            path = Path(first['path']); path.write_text(path.read_text() + '\nMy own comment\n')
            b.save_mark(folder, video, 'Renamed video', 'Channel', 900000)
            duplicate = b.save_mark(folder, video, 'Renamed video', 'Channel', 900500)
            note = path.read_text()
            self.assertIn('My own comment', note)
            self.assertIn('[12:35](' + URL + '&t=755s)', note)
            self.assertEqual(note.count('&t=900s)'), 1)
            self.assertTrue(duplicate['duplicate'])
            self.assertEqual(len(list(folder.glob(VIDEO + '.md'))), 1)
            self.assertEqual((folder / 'index.md').read_text().count('](' + VIDEO + '.md)'), 1)
            self.assertIn('Demo \\[title\\]', note)
            self.assertNotIn('<Channel>', note)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)

    def test_note_collision_and_symlink_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name); path = folder / (VIDEO + '.md'); path.write_text('Existing unrelated note')
            with self.assertRaises(ValueError):
                b.save_mark(folder, {'video_id': VIDEO, 'url': URL}, 'Demo', '', 1000)
            self.assertEqual(path.read_text(), 'Existing unrelated note')
            path.unlink(); outside = folder / 'private.txt'; outside.write_text('Keep private data')
            path.symlink_to(outside)
            with self.assertRaises(OSError):
                b.save_mark(folder, {'video_id': VIDEO, 'url': URL}, 'Demo', '', 1000)
            self.assertEqual(outside.read_text(), 'Keep private data')

    def test_ambiguous_titles_and_missing_current_url_are_rejected(self):
        bus = Mock(); bus.call_sync.return_value.unpack.return_value = (123,)
        player = {'_bus': 'youtube', 'title': 'Demo'}
        with patch.object(m, 'youtube_directory', return_value=Path('/profile')), patch.object(m, 'youtube_process_matches', return_value=True):
            for pages in ([], [{'video_id': VIDEO, 'title': 'Demo'}, {'video_id': OTHER, 'title': 'Demo'}]):
                with patch.object(s, 'read_current', return_value=pages), patch.object(b.time, 'sleep'), self.assertRaises(ValueError):
                    b.resolve_video(bus, player)

    def test_stale_card_and_track_changes_never_write_a_note(self):
        player = m.absent('youtube') | {'available': True, 'can_seek': True, 'duration_ms': 100000,
                  'position_ms': 5000, 'title': 'Demo', 'artist': 'Channel', 'track_key': 'one', '_bus': 'youtube', '_track': '/one'}
        guard = {'players': {'youtube': {'seek_token': 7, 'track_key': 'one', 'track_seen_at': 1}}}
        with patch.object(m, 'read_json', return_value=guard), patch.object(m, 'youtube', return_value=player), \
                patch.object(b, 'save_mark') as write, patch.object(b, 'resolve_video') as resolve:
            with self.assertRaises(ValueError): b.save_current(None, 6)
            resolve.assert_not_called(); write.assert_not_called()
        with patch.object(m, 'read_json', return_value=guard), patch.object(m, 'youtube', side_effect=[player, player | {'_track': '/another'}]), \
                patch.object(b, 'resolve_video', return_value={'video_id': VIDEO, 'url': URL}), patch.object(b, 'save_mark') as write:
            with self.assertRaises(ValueError): b.save_current(None, 7)
            write.assert_not_called()

    def test_bookmark_becomes_available_after_the_track_settles(self):
        with patch.object(m, 'spotify', return_value=m.absent('spotify')), \
                patch.object(m, 'youtube', return_value=m.absent('youtube') | {'available': True, 'can_bookmark': True, 'track_key': 'one'}), \
                patch.object(m.subprocess, 'check_output', return_value=b'[]'), patch.object(m.time, 'time', return_value=10):
            first = m.sample(None)
            self.assertFalse(first['players']['youtube']['can_bookmark'])
            with patch.object(m, 'youtube', return_value=m.absent('youtube') | {'available': True, 'can_bookmark': True, 'track_key': 'one'}), \
                    patch.object(m.time, 'time', return_value=14):
                self.assertTrue(m.sample(None, first)['players']['youtube']['can_bookmark'])


if __name__ == '__main__':
    unittest.main()
