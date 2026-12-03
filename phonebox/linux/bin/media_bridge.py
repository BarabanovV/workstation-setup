#!/usr/bin/python3
import argparse
import base64
import hashlib
import json
import math
import os
import re
import signal
import socket
import stat
import subprocess
import time
import urllib.request
import unicodedata
from pathlib import Path
from urllib.parse import urlparse, unquote

from gi.repository import Gio, GLib

ROOT = Path.home() / '.local/state/workstation-setup/phonebox/media'
LOCAL = Path.home() / '.config/workstation-setup/phonebox/local.json'
API = 'http://127.0.0.1:8765/api'
IFACE = 'org.mpris.MediaPlayer2.Player'
PATH = '/org/mpris/MediaPlayer2'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
KINDS = ('spotify', 'youtube')
ACCESSIBILITY = None


def request(path, data=None):
    req = urllib.request.Request(API + path, data=data,
                                 headers={'Content-Type': 'application/json'})
    with HTTP.open(req, timeout=1.5) as response:
        value = response.read()
        return json.loads(value) if value else None


def atomic_json(path, value):
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix('.tmp.' + str(os.getpid()))
    with temporary.open('w') as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, ensure_ascii=False)
    temporary.replace(path)


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def mode():
    value = read_json(ROOT / 'selection.json', {}).get('mode', 'spotify')
    return value if value in KINDS else 'spotify'


def track_key(kind, title, artist, album, duration, identity=None):
    values = [kind, title, artist, album, duration]
    if identity is not None:
        values.append(identity)
    return hashlib.sha256(json.dumps(values,
                                    ensure_ascii=False).encode()).hexdigest()[:20]


def absent(kind):
    return {'source': kind, 'available': False, 'playing': False, 'position_ms': 0,
            'duration_ms': 0, 'rate': 1, 'title': '', 'artist': '', 'album': '',
            'cover': '', 'can_seek': False, 'can_play': False, 'track_key': ''}


def descendant(pid, parent):
    for _ in range(10):
        if pid == parent:
            return True
        if pid <= 1:
            return False
        try:
            status = Path(f'/proc/{pid}/status').read_text()
            pid = int(next(line.split()[1] for line in status.splitlines() if line.startswith('PPid:')))
        except (OSError, ValueError, StopIteration):
            return False
    return False


def volume_nodes(bus, kind, browser_name=None, graph=None):
    browser_pid = None
    if kind == 'youtube' and browser_name:
        browser_pid = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                                   'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                                   GLib.Variant('(s)', (browser_name,)), None,
                                   Gio.DBusCallFlags.NONE, 900, None).unpack()[0]
    if graph is None:
        graph = json.loads(subprocess.check_output(['pw-dump', '--no-colors'], timeout=2))
    by_id = {node['id']: (node.get('info') or {}).get('props', {}) for node in graph}
    result = []
    for node in graph:
        info = node.get('info') or {}
        props = info.get('props', {})
        if node.get('type') != 'PipeWire:Interface:Node' or props.get('media.class') != 'Stream/Output/Audio':
            continue
        name = props.get('application.name', '')
        if kind == 'spotify' and name != 'Spotify' or kind == 'youtube' and name not in ('Google Chrome', 'Chromium'):
            continue
        owner = by_id.get(props.get('client.id'), {})
        pid = props.get('application.process.id') or owner.get('application.process.id')
        if kind == 'youtube' and browser_pid and (not pid or not descendant(int(pid), browser_pid)):
            continue
        values = next((p for p in info.get('params', {}).get('Props', []) if p.get('channelVolumes')), None)
        if values:
            result.append({'id': node['id'], 'serial': props.get('object.serial'),
                           'channels': values['channelVolumes'], 'mute': bool(values.get('mute'))})
    return result


def volume_info(nodes):
    levels = [max(node['channels']) for node in nodes]
    return {'can_volume': bool(nodes), 'volume_percent': round(max(levels, default=0) ** (1 / 3) * 100),
            'muted': bool(nodes) and all(node['mute'] for node in nodes)}


def set_app_volume(nodes, percent=None, mute=None):
    if not nodes:
        raise ValueError('Application audio stream unavailable')
    if percent is not None and (not math.isfinite(percent) or not 0 <= percent <= 100):
        raise ValueError('Invalid application volume')
    for node in nodes:
        if percent is not None:
            target = (percent / 100) ** 3
            old = max(node['channels'])
            channels = [v * target / old for v in node['channels']] if old else [target] * len(node['channels'])
            props = {'channelVolumes': channels}
        else:
            props = {'mute': bool(mute)}
        subprocess.run(['pw-cli', 'set-param', str(node['id']), 'Props', json.dumps(props)],
                       stdout=subprocess.DEVNULL, check=True, timeout=2)


def spotify():
    try:
        value = request('/media').get('media') or {}
        if value.get('app', '').casefold() != 'spotify' or not value.get('title'):
            return absent('spotify')
        duration = max(0, int(value.get('durMs') or 0))
        position = max(0, int(value.get('posMs') or 0))
        rate = float(value.get('playbackRate') or 1)
        if value.get('playing'):
            position += int(max(0, value.get('ageMs') or 0) * rate)
        result = {**absent('spotify'), 'available': True, 'playing': bool(value.get('playing')),
                  'title': value['title'], 'artist': value.get('artist') or '',
                  'album': value.get('album') or '', 'position_ms': min(position, duration) if duration else position,
                  'duration_ms': duration, 'rate': rate, 'can_seek': bool(value.get('canSeek')) and duration > 0,
                  'can_play': True, 'cover': f"/agent/api/art?id={int(value['artId'])}" if value.get('artId') else ''}
        result['track_key'] = track_key('spotify', result['title'], result['artist'], result['album'], duration)
        return result
    except (OSError, ValueError, AttributeError):
        return absent('spotify')


def properties(bus, name):
    return bus.call_sync(name, PATH, 'org.freedesktop.DBus.Properties', 'GetAll',
                         GLib.Variant('(s)', (IFACE,)), None, Gio.DBusCallFlags.NONE, 900, None).unpack()[0]


def youtube_art(url):
    try:
        parsed = urlparse(url)
        return parsed.scheme == 'https' and (parsed.hostname == 'ytimg.com' or
               (parsed.hostname or '').endswith('.ytimg.com'))
    except ValueError:
        return False


def browser_cover(url):
    if youtube_art(url):
        return url
    parsed = urlparse(url)
    path = Path(unquote(parsed.path))
    if parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost') or path.parent != Path('/tmp') or \
            not path.name.startswith(('.com.google.Chrome.', '.org.chromium.Chromium.')):
        return ''
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 38000:
                return ''
            data = stream.read(38001)
        mime = 'image/png' if data.startswith(b'\x89PNG\r\n\x1a\n') else \
            'image/jpeg' if data.startswith(b'\xff\xd8\xff') else \
            'image/webp' if data.startswith(b'RIFF') and data[8:12] == b'WEBP' else ''
        return 'data:' + mime + ';base64,' + base64.b64encode(data).decode() if mime else ''
    except OSError:
        return ''


def youtube_window_title(title, window):
    prefix, marker, suffix = window.rpartition(' - YouTube')
    if not marker or suffix and not suffix.startswith((':', ' - Google Chrome', ' (')):
        return False
    normalize = lambda text: ' '.join(unicodedata.normalize('NFC', text).split())
    return normalize(title) in (normalize(prefix), normalize(re.sub(r'^\(\d+\)\s+', '', prefix)))


def youtube_directory():
    value = read_json(LOCAL, {}).get('youtube_data_dir')
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError('youtube_data_dir must be an absolute path')
    return path.resolve()


def youtube_process_matches(bus, name, directory):
    pid = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                        'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                        GLib.Variant('(s)', (name,)), None, Gio.DBusCallFlags.NONE, 900, None).unpack()[0]
    owner = (directory / 'SingletonLock').readlink()
    return str(owner) == f'{socket.gethostname()}-{pid}'


def youtube_window_matches(bus, browser, title):
    global ACCESSIBILITY
    try:
        pid = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                            'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                            GLib.Variant('(s)', (browser,)), None, Gio.DBusCallFlags.NONE, 250, None).unpack()[0]
        if ACCESSIBILITY is None or ACCESSIBILITY.is_closed():
            address = bus.call_sync('org.a11y.Bus', '/org/a11y/bus', 'org.a11y.Bus',
                                    'GetAddress', None, None, Gio.DBusCallFlags.NONE, 250, None).unpack()[0]
            ACCESSIBILITY = Gio.DBusConnection.new_for_address_sync(address,
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        def call(name, path, interface, method, args=None):
            return ACCESSIBILITY.call_sync(name, path, interface, method, args, None,
                                            Gio.DBusCallFlags.NONE, 250, None).unpack()[0]
        apps = call('org.a11y.atspi.Registry', '/org/a11y/atspi/accessible/root',
                    'org.a11y.atspi.Accessible', 'GetChildren')
        deadline = time.monotonic() + 0.1
        for name, path in apps[:64]:
            if time.monotonic() > deadline:
                break
            owner = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                         'GetConnectionUnixProcessID', GLib.Variant('(s)', (name,)))
            if owner != pid:
                continue
            for name, frame in call(name, path, 'org.a11y.atspi.Accessible', 'GetChildren')[:32]:
                if time.monotonic() > deadline:
                    break
                window = call(name, frame, 'org.freedesktop.DBus.Properties', 'Get',
                              GLib.Variant('(ss)', ('org.a11y.atspi.Accessible', 'Name')))
                if youtube_window_title(title, window):
                    return True
    except (GLib.Error, ValueError, TypeError):
        ACCESSIBILITY = None
    return False


def youtube(bus):
    directory = youtube_directory()
    names = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                         'org.freedesktop.DBus', 'ListNames', None, None,
                         Gio.DBusCallFlags.NONE, 900, None).unpack()[0]
    candidates = []
    for name in names:
        if not name.startswith(('org.mpris.MediaPlayer2.chromium.', 'org.mpris.MediaPlayer2.chrome.')):
            continue
        try:
            if directory is not None and not youtube_process_matches(bus, name, directory):
                continue
            value = properties(bus, name)
            root = bus.call_sync(name, PATH, 'org.freedesktop.DBus.Properties', 'GetAll',
                                 GLib.Variant('(s)', ('org.mpris.MediaPlayer2',)), None,
                                 Gio.DBusCallFlags.NONE, 900, None).unpack()[0]
            if root.get('Identity') not in ('Chrome', 'Google Chrome', 'Chromium'):
                continue
            meta = value.get('Metadata', {})
            art = meta.get('mpris:artUrl') or ''
            address = urlparse(meta.get('xesam:url') or '')
            host = address.hostname or ''
            if not meta.get('xesam:title'):
                continue
            if meta.get('xesam:url'):
                if address.scheme != 'https' or host not in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'):
                    continue
            elif not youtube_window_matches(bus, name, meta['xesam:title']):
                continue
            duration = max(0, int(meta.get('mpris:length') or 0) // 1000)
            result = {**absent('youtube'), 'available': True,
                      'playing': value.get('PlaybackStatus') == 'Playing',
                      'title': meta['xesam:title'], 'artist': ', '.join(meta.get('xesam:artist') or []),
                      'album': meta.get('xesam:album') or '', 'duration_ms': duration,
                      'position_ms': max(0, int(value.get('Position') or 0) // 1000),
                      'rate': float(value.get('Rate') or 1), 'cover': browser_cover(art),
                      'scope': 'youtube',
                      'can_seek': bool(value.get('CanSeek')) and duration > 0,
                      'can_bookmark': directory is not None and bool(value.get('CanSeek')) and duration > 0,
                      'can_play': bool(value.get('CanPlay') or value.get('CanPause')),
                      '_bus': name, '_track': meta.get('mpris:trackid')}
            result['track_key'] = track_key('youtube', result['title'], result['artist'], result['album'], duration,
                                            (name, result['_track']))
            candidates.append(result)
        except (GLib.Error, OSError, ValueError, TypeError):
            continue
    previous_bus = read_json(ROOT / 'snapshot.json', {}).get('youtube_bus')
    candidates.sort(key=lambda x: (x['playing'], x['_bus'] == previous_bus), reverse=True)
    return candidates[0] if candidates else absent('youtube')


def sample(bus, previous=None):
    previous = previous or {}
    players = {'spotify': spotify(), 'youtube': youtube(bus)}
    try:
        graph = json.loads(subprocess.check_output(['pw-dump', '--no-colors'], timeout=2))
    except (OSError, ValueError, subprocess.SubprocessError):
        graph = []
    for key, player in players.items():
        old = previous.get('players', {}).get(key, {})
        token = int(old.get('seek_token') or 0)
        if player['track_key'] != old.get('track_key'):
            token = token % 999998 + 1
        player['seek_token'] = token
        player['track_seen_at'] = old.get('track_seen_at') if player['track_key'] == old.get('track_key') else None
        player['track_seen_at'] = player['track_seen_at'] or int(time.time() * 1000)
        if key == 'youtube':
            player['can_bookmark'] = bool(player.get('can_bookmark')) and time.time() * 1000 - player['track_seen_at'] >= 3000
        if key == 'youtube' and not player['available']:
            player.update(volume_info([]))
            continue
        try:
            player.update(volume_info(volume_nodes(bus, key, player.get('_bus'), graph)))
        except (OSError, ValueError, GLib.Error, subprocess.SubprocessError):
            player.update(volume_info([]))
    selected = mode()
    return {'mode': selected, 'selected': selected, 'players': players,
            'sampled_at': int(time.time() * 1000), 'youtube_bus': players['youtube'].get('_bus')}


def public(value):
    return {k: v for k, v in value.items() if k != 'youtube_bus'} | {
        'players': {key: {k: v for k, v in player.items() if not k.startswith('_')}
                    for key, player in value['players'].items()}}


def control(bus, kind, action, number=None):
    if kind in KINDS and action in ('volume', 'mute'):
        browser = youtube(bus) if kind == 'youtube' else {}
        if kind == 'youtube' and not browser['available']:
            raise ValueError('YouTube is not the active Chrome media session')
        nodes = volume_nodes(bus, kind, browser.get('_bus'))
        if action == 'volume':
            if number is None:
                raise ValueError('Missing application volume')
            set_app_volume(nodes, percent=number)
        else:
            set_app_volume(nodes, mute=not volume_info(nodes)['muted'])
        return
    if kind not in KINDS or action not in ('playpause', 'seek', 'previous', 'next'):
        raise ValueError('Invalid media command')
    if kind == 'youtube' and action in ('previous', 'next'):
        raise ValueError('YouTube has no track navigation in this panel')
    if kind == 'spotify':
        name = 'org.mpris.MediaPlayer2.spotify'
        props = properties(bus, name)
        metadata = props.get('Metadata', {})
        current = {'title': metadata.get('xesam:title') or '',
                   'artist': ', '.join(metadata.get('xesam:artist') or []),
                   'album': metadata.get('xesam:album') or '',
                   'duration_ms': max(0, int(metadata.get('mpris:length') or 0) // 1000),
                   '_track': metadata.get('mpris:trackid'), 'can_seek': bool(props.get('CanSeek'))}
        current['track_key'] = track_key(kind, current['title'], current['artist'], current['album'], current['duration_ms'])
    else:
        current = youtube(bus)
        if not current['available']:
            raise ValueError('No YouTube media session')
        name = current['_bus']
    if action == 'seek':
        saved = read_json(ROOT / 'snapshot.json', {}).get('players', {}).get(kind, {})
        if number is None or not math.isfinite(number) or not 0 <= number < 1000000:
            raise ValueError('Invalid seek position')
        token = math.floor(number)
        fraction = number - token
        if not current['can_seek'] or not current.get('_track') or saved.get('track_key') != current['track_key'] or \
                saved.get('seek_token') != token:
            raise ValueError('Media changed or seeking unavailable; refresh the card')
        position = max(0, min(round(fraction * current['duration_ms'] * 1000), max(0, current['duration_ms'] - 250) * 1000))
        method, args = 'SetPosition', GLib.Variant('(ox)', (current['_track'], position))
    else:
        method, args = {'playpause': 'PlayPause', 'previous': 'Previous', 'next': 'Next'}[action], None
    bus.call_sync(name, PATH, IFACE, method, args, None, Gio.DBusCallFlags.NONE, 2000, None)


def watch(bus):
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    previous, last_sent, signature = read_json(ROOT / 'snapshot.json', {}), 0, None
    last_guard = None
    while running:
        began = time.monotonic()
        try:
            value = sample(bus, previous)
            guard = {k: value[k] for k in ('selected', 'youtube_bus')} | {
                'players': {key: {k: p[k] for k in ('track_key', 'seek_token', 'track_seen_at')} for key, p in value['players'].items()}}
            if guard != last_guard:
                atomic_json(ROOT / 'snapshot.json', guard)
                last_guard = guard
            meaningful = {k: v for k, v in public(value).items() if k != 'sampled_at'}
            for key, player in meaningful['players'].items():
                old = previous.get('players', {}).get(key, {})
                elapsed = (value['sampled_at'] - previous.get('sampled_at', value['sampled_at'])) if old.get('playing') else 0
                expected = old.get('position_ms', 0) + elapsed * old.get('rate', 1)
                player['jump'] = abs(player.pop('position_ms') - expected) > 2500 if old else False
            current_signature = json.dumps(meaningful, sort_keys=True)
            if current_signature != signature or time.monotonic() - last_sent >= 5:
                request('/push/media-cards?ttl=12', json.dumps(public(value), ensure_ascii=False).encode())
                signature, last_sent = current_signature, time.monotonic()
            previous = value
        except (OSError, ValueError, GLib.Error):
            pass
        time.sleep(max(0.1, 1 - (time.monotonic() - began)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['watch', 'select', 'control', 'snapshot'])
    parser.add_argument('target', nargs='?')
    parser.add_argument('action', nargs='?')
    parser.add_argument('number', nargs='?', type=float)
    args = parser.parse_args()
    if args.command == 'select':
        if args.target not in KINDS:
            raise ValueError('Unknown media source')
        atomic_json(ROOT / 'selection.json', {'mode': args.target})
        return {'target': args.target, 'action': 'select'}
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    if args.command == 'watch':
        watch(bus)
    elif args.command == 'control':
        control(bus, args.target, args.action, args.number)
        return {'target': args.target, 'action': args.action}
    else:
        print(json.dumps(public(sample(bus)), ensure_ascii=False))


if __name__ == '__main__':
    try:
        result = main()
        if result:
            request('/push/media-command-result?ttl=8', json.dumps(result | {'ok': True, 'at': int(time.time() * 1000)}).encode())
    except (ValueError, GLib.Error, OSError, subprocess.SubprocessError) as error:
        try:
            request('/push/media-command-result?ttl=8', json.dumps({'ok': False, 'at': int(time.time() * 1000),
                    'message': 'Не удалось выполнить команду. Проверьте плеер и обновите карточку.'}, ensure_ascii=False).encode())
        except OSError:
            pass
        raise SystemExit(str(error))
