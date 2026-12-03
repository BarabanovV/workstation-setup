#!/usr/bin/python3
import argparse
import datetime
import fcntl
import json
import math
import os
import re
import stat
import time
import unicodedata
from pathlib import Path

from gi.repository import Gio, GLib

import media_bridge as media
import youtube_sessions


def markdown(text):
    text = ' '.join(str(text).split())
    text = ''.join(c for c in text if unicodedata.category(c) not in ('Cc', 'Cf'))
    return re.sub(r'([\\`*_{}\[\]<>#!|])', r'\\\1', text)


def same_title(left, right):
    normalize = lambda text: ' '.join(unicodedata.normalize('NFC', text).split())
    return normalize(left) == normalize(right) or media.youtube_window_title(left, right)


def resolve_video(bus, player):
    directory = media.youtube_directory()
    if directory is None or not media.youtube_process_matches(bus, player['_bus'], directory):
        raise ValueError('Для сохранения нужен отдельный запуск YouTube.')
    pid = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                        'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                        GLib.Variant('(s)', (player['_bus'],)), None, Gio.DBusCallFlags.NONE, 900, None).unpack()[0]
    matches = []
    for attempt in range(3):
        try:
            matches = [p for p in youtube_sessions.read_current(directory, pid) if same_title(player['title'], p['title'])]
            if matches or attempt == 2:
                break
        except (OSError, ValueError, UnicodeError):
            if attempt == 2:
                raise ValueError('Не удалось получить ссылку YouTube. Повторите сохранение через пару секунд.') from None
        if attempt < 2:
            time.sleep(.1)
    if not matches:
        raise ValueError('YouTube ещё обновляет ссылку ролика. Повторите сохранение через пару секунд.')
    identities = {p['video_id'] for p in matches}
    if len(identities) != 1:
        raise ValueError('Не удалось однозначно определить ролик. Оставьте одно окно YouTube и повторите.')
    return matches[0]


def bookmark_directory():
    configured = media.read_json(media.LOCAL, {}).get('youtube_bookmarks_dir')
    if configured:
        folder = Path(configured).expanduser()
        if not folder.is_absolute():
            raise ValueError('Папка заметок должна иметь абсолютный путь.')
    else:
        documents = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
        folder = Path(documents or Path.home() / 'Documents') / 'YouTube'
    return folder


def private_read(path):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return ''
    with os.fdopen(descriptor, 'r', encoding='utf-8') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 4 * 1024 * 1024:
            raise ValueError('Файл заметки недоступен для безопасного обновления.')
        return stream.read()


def private_write(path, text):
    temporary = path.with_name('.' + path.name + '.' + str(os.getpid()) + '.tmp')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def clock(seconds):
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f'{hours}:{minutes:02}:{seconds:02}' if hours else f'{minutes}:{seconds:02}'


def save_mark(folder, video, title, channel, position_ms, now=None):
    canonical = youtube_sessions.canonical_video(video['url'])
    if not canonical or canonical['video_id'] != video['video_id'] or not math.isfinite(position_ms) or position_ms < 0:
        raise ValueError('Неверные данные момента YouTube.')
    folder = Path(folder)
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or folder.is_symlink():
        raise ValueError('Папка заметок недоступна для сохранения.')
    descriptor = os.open(folder / '.bookmarks.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'a') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        seconds = int(position_ms // 1000)
        timestamp = (now or datetime.datetime.now().astimezone()).isoformat(timespec='seconds')
        path = folder / (video['video_id'] + '.md')
        existing = private_read(path)
        if existing and not re.search(r'^video_id: ' + re.escape(video['video_id']) + r'$', existing, re.M):
            raise ValueError('Существующая заметка имеет другой формат. Файл сохранён без изменений.')
        if not existing:
            existing = (f'---\nvideo_id: {video["video_id"]}\nurl: {json.dumps(video["url"])}\n'
                        f'created_at: {json.dumps(timestamp)}\n---\n\n# {markdown(title)}\n\n'
                        f'Канал: {markdown(channel)}\n\n[Открыть видео]({video["url"]})\n\n## Моменты\n\n')
        link = video['url'] + '&t=' + str(seconds) + 's'
        duplicate = f']({link})' in existing
        text = existing if duplicate else existing.rstrip() + f'\n- [{clock(seconds)}]({link}) — {timestamp}\n'
        private_write(path, text)
        index = folder / 'index.md'
        listing = private_read(index) or '# Моменты YouTube\n\nОдна заметка на ролик; новые моменты добавляются в неё.\n\n'
        if f']({path.name})' not in listing:
            listing = listing.rstrip() + f'\n- [{markdown(title)}]({path.name}) — {markdown(channel)}\n'
            private_write(index, listing)
        return {'seconds': seconds, 'label': clock(seconds), 'duplicate': duplicate, 'path': str(path)}


def save_current(bus, token):
    player = media.youtube(bus)
    if not player['available'] or not player['can_seek'] or not player['duration_ms']:
        raise ValueError('Откройте ролик YouTube с доступной перемоткой.')
    guard = media.read_json(media.ROOT / 'snapshot.json', {}).get('players', {}).get('youtube', {})
    if token is None or not math.isfinite(token) or token != math.floor(token) or \
            guard.get('seek_token') != token or guard.get('track_key') != player['track_key'] or \
            time.time() * 1000 - guard.get('track_seen_at', time.time() * 1000) < 3000:
        raise ValueError('Карточка обновляется. Повторите сохранение момента.')
    video = resolve_video(bus, player)
    latest = media.youtube(bus)
    if not latest['available'] or (latest.get('_bus'), latest.get('_track'), latest['track_key']) != \
            (player['_bus'], player['_track'], player['track_key']):
        raise ValueError('Видео сменилось. Повторите сохранение момента.')
    return save_mark(bookmark_directory(), video, latest['title'], latest['artist'], latest['position_ms'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['save'])
    parser.add_argument('token', type=float)
    args = parser.parse_args()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    result = save_current(bus, args.token)
    message = ('Момент ' + result['label'] + (' уже сохранён' if result['duplicate'] else ' сохранён'))
    media.request('/push/media-bookmark-result?ttl=4', json.dumps({'ok': True, 'message': message,
                  'at': int(time.time() * 1000)}, ensure_ascii=False).encode())


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, GLib.Error) as error:
        message = str(error) if isinstance(error, ValueError) else 'Не удалось сохранить заметку. Проверьте папку YouTube.'
        try:
            media.request('/push/media-bookmark-result?ttl=5', json.dumps({'ok': False, 'message': message,
                          'at': int(time.time() * 1000)}, ensure_ascii=False).encode())
        except OSError:
            pass
        raise SystemExit(message)
