import os
import re
import stat
import struct
from pathlib import Path
from urllib.parse import parse_qs, urlparse

MAX_BYTES = 16 * 1024 * 1024
APP_NAMES = {'www.youtube.com_/', 'www.youtube.com__'}


class Pickle:
    def __init__(self, data):
        if len(data) < 4 or struct.unpack_from('<I', data)[0] != len(data) - 4:
            raise ValueError('Invalid session record')
        self.data, self.offset = data, 4

    def integer(self):
        if self.offset + 4 > len(self.data):
            raise ValueError('Truncated session record')
        value = struct.unpack_from('<i', self.data, self.offset)[0]
        self.offset += 4
        return value

    def text(self, wide=False):
        length = self.integer()
        if not 0 <= length <= 32768:
            raise ValueError('Invalid session text')
        size = length * (2 if wide else 1)
        end = self.offset + size
        if end > len(self.data):
            raise ValueError('Truncated session text')
        result = self.data[self.offset:end].decode('utf-16-le' if wide else 'utf-8')
        self.offset = (end + 3) & ~3
        return result


def canonical_video(address):
    try:
        parsed = urlparse(address)
        if parsed.scheme != 'https' or parsed.port not in (None, 443) or parsed.username or parsed.password:
            return None
        if parsed.hostname in ('www.youtube.com', 'youtube.com', 'm.youtube.com'):
            if parsed.path == '/watch':
                identity = parse_qs(parsed.query).get('v', [''])[0]
            else:
                match = re.fullmatch(r'/(?:shorts|live)/([\w-]{11})/?', parsed.path)
                identity = match[1] if match else ''
        elif parsed.hostname == 'youtu.be':
            identity = parsed.path.lstrip('/')
        else:
            return None
        if re.fullmatch(r'[A-Za-z0-9_-]{11}', identity):
            return {'video_id': identity, 'url': 'https://www.youtube.com/watch?v=' + identity}
    except (ValueError, TypeError):
        pass
    return None


def selected_pages(data):
    if len(data) < 8 or data[:8] != b'SNSS\x03\x00\x00\x00':
        raise ValueError('Unsupported Chrome session format')
    tabs, windows, closed, marker = {}, {}, set(), False
    offset, count = 8, 0

    def tab(identity):
        return tabs.setdefault(identity, {'navigation': {}, 'selected': None, 'index': 0, 'window': None})

    def window(identity):
        return windows.setdefault(identity, {'selected': 0, 'app': None})

    while offset < len(data):
        count += 1
        if count > 100000 or offset + 2 > len(data):
            raise ValueError('Invalid session length')
        size = struct.unpack_from('<H', data, offset)[0]
        offset += 2
        if size < 1 or offset + size > len(data):
            raise ValueError('Incomplete Chrome session')
        code, payload = data[offset], data[offset + 1:offset + size]
        offset += size
        if code in (0, 2, 7, 8, 5, 11):
            if len(payload) != 8:
                raise ValueError('Invalid session command')
            first, second = struct.unpack('<ii', payload)
            if code == 0:
                tab(second)['window'] = first
            elif code == 2:
                tab(first)['index'] = second
            elif code == 7:
                tab(first)['selected'] = second
            elif code == 8:
                window(first)['selected'] = second
            elif code == 5:
                t = tab(first)
                t['navigation'] = {i: n for i, n in t['navigation'].items() if i < second}
            else:
                prune(tab(first), 0, second)
        elif code == 6:
            record = Pickle(payload)
            identity, index = record.integer(), record.integer()
            address, title = record.text(), record.text(wide=True)
            tab(identity)['navigation'][index] = {'address': address, 'title': title}
        elif code == 15:
            record = Pickle(payload)
            identity = record.integer()
            window(identity)['app'] = record.text()
        elif code in (16, 17):
            if len(payload) < 4:
                raise ValueError('Invalid closed session command')
            identity = struct.unpack_from('<i', payload)[0]
            if code == 16:
                tabs.pop(identity, None)
            else:
                closed.add(identity)
                windows.pop(identity, None)
        elif code == 24:
            if len(payload) != 12:
                raise ValueError('Invalid navigation prune command')
            identity, index, length = struct.unpack('<iii', payload)
            prune(tab(identity), index, length)
        elif code == 255:
            if payload:
                raise ValueError('Invalid session marker')
            marker = True
        elif code not in {9, 12, 13, 14, 18, 19, 20, 21, 23, 25, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37}:
            raise ValueError('Unsupported Chrome session command')
    if not marker:
        raise ValueError('Chrome session is not ready')
    result = []
    for identity, w in windows.items():
        if identity in closed or w['app'] not in APP_NAMES:
            continue
        members = sorted((t for t in tabs.values() if t['window'] == identity), key=lambda t: t['index'])
        index = w['selected']
        if not 0 <= index < len(members) or len({t['index'] for t in members}) != len(members):
            continue
        t = members[index]
        entry = t['navigation'].get(t['selected'])
        if entry:
            video = canonical_video(entry['address'])
            if video:
                result.append(video | {'title': entry['title']})
    return result


def prune(tab, index, length):
    if index < 0 or length <= 0:
        raise ValueError('Invalid navigation range')
    selected = tab['selected']
    if selected is not None:
        if index <= selected < index + length:
            tab['selected'] = index - 1
        elif selected >= index + length:
            tab['selected'] -= length
    tab['navigation'] = {(i - length if i >= index else i): n for i, n in tab['navigation'].items()
                         if i < index or i >= index + length}


def open_session(profile, pid):
    folder = Path(profile).resolve() / 'Default/Sessions'
    files = set()
    for descriptor in (Path('/proc') / str(pid) / 'fd').iterdir():
        try:
            target = descriptor.readlink()
        except FileNotFoundError:
            continue
        if target.parent == folder and re.fullmatch(r'Apps_\d+', target.name):
            files.add(target)
    if len(files) != 1:
        raise ValueError('Chrome app session is unavailable or changing')
    return files.pop()


def read_current(profile, pid):
    path = open_session(profile, pid)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid() or before.st_size > MAX_BYTES:
            raise ValueError('Invalid Chrome session file')
        data = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    fingerprint = lambda info: (info.st_size, info.st_mtime_ns, info.st_ino)
    if fingerprint(before) != fingerprint(after) or fingerprint(before) != fingerprint(current):
        raise ValueError('Chrome session changed while reading')
    if path != open_session(profile, pid) or len(data) > MAX_BYTES:
        raise ValueError('Chrome session changed while reading')
    return selected_pages(data)
