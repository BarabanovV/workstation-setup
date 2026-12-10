#!/usr/bin/python3
import argparse
import json
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import time
import threading
from pathlib import Path

from gi.repository import Gio, GLib

NAME = 'io.github.BarabanovV.AndroidMouse'
PATH = '/io/github/BarabanovV/AndroidMouse'
CONFIG = Path.home() / '.config/workstation-setup/android-mouse.json'
DEVICE = 'Workstation Android Mouse'
HID_ID = 42
SPRITE_HOTSPOT = 10
DESCRIPTOR = bytes.fromhex('05010902a1010901a10005091901290515002501750195058102750395018103'
                           '05010930093116008026ff7f75109502810609381581257f750895018106'
                           '050c0a38021581257f750895018106c0c0')
XML = f'''<node><interface name="{NAME}">
<method name="Prepare"/>
<method name="BeginAt"><arg type="u" direction="in"/><arg type="d" direction="in"/><arg type="b" direction="out"/></method>
<method name="Begin"><arg type="u" direction="in"/><arg type="b" direction="out"/></method>
<method name="Input"><arg type="i" direction="in"/><arg type="i" direction="in"/>
<arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="in"/></method>
<method name="End"/><method name="Heartbeat"><arg type="b" direction="out"/></method>
<method name="GetStatus"><arg type="s" direction="out"/></method>
<signal name="Position"><arg type="d"/><arg type="u"/></signal>
<signal name="Stopped"><arg type="s"/><arg type="d"/></signal>
</interface></node>'''


def create_packet():
    name = DEVICE.encode()
    return struct.pack('>BHHHB', 12, HID_ID, 0, 0, len(name)) + name + struct.pack('>H', len(DESCRIPTOR)) + DESCRIPTOR


def input_packet(dx, dy, wheel, pan, buttons):
    if not -32768 <= dx <= 32767 or not -32768 <= dy <= 32767 or \
            not -127 <= wheel <= 127 or not -127 <= pan <= 127 or not 0 <= buttons <= 31:
        raise ValueError('Mouse report is outside its supported range')
    report = struct.pack('<Bhhbb', buttons, dx, dy, wheel, pan)
    return struct.pack('>BHH', 13, HID_ID, len(report)) + report


def pointer_surface(dump):
    result = []
    for block in re.split(r'(?m)^\* Layer ', dump)[1:]:
        if not re.match(r'0x[0-9a-fA-F]+ \(Sprite#\d+\)\n', block):
            continue
        number = r'(-?\d+(?:\.\d+)?)'
        pattern = r'(?m)^\s*1\.0+\s+0\.0+\s+' + number + r'\s*\n\s*0\.0+\s+1\.0+\s+' + number + r'\s*$'
        match = re.search(pattern, '\n'.join(block.splitlines()[:8]))
        if match:
            result.append(tuple(float(v) for v in match.groups()))
    if len(result) != 1:
        raise ValueError('Android pointer surface is unavailable or ambiguous')
    return result[0]


def display_size(dump):
    frames = set(re.findall(r'Viewport INTERNAL: displayId=0, [^\n]*?logicalFrame=\[0, 0, (\d+), (\d+)\]', dump))
    if len(frames) != 1:
        raise ValueError('Android display geometry is unavailable or ambiguous')
    width, height = map(int, frames.pop())
    if not (100 <= width <= 32767 and 100 <= height <= 32767):
        raise ValueError('Unsupported Android display size')
    return width, height


def entry_delta(width, height, fraction):
    if not 0 <= fraction <= 1:
        raise ValueError('Invalid edge position')
    return round((fraction - .5) * (width - 1)), 32 - height // 2


class Transport:
    def __init__(self, config):
        self.adb = str(Path(config.get('adb') or shutil.which('adb') or '/usr/bin/adb').expanduser())
        self.server = Path(config['server']).expanduser()
        self.serial = config['serial']
        self.process = self.channel = self.port = self.remote = None
        self.created = False

    def run(self, *args, timeout=4):
        return subprocess.check_output([self.adb, '-s', self.serial, *args], stderr=subprocess.DEVNULL, timeout=timeout)

    def connect(self):
        if self.channel and self.process.poll() is None:
            return
        self.close()
        if not self.server.is_file():
            raise ValueError('Configure the installed scrcpy 5.0.1 server file')
        devices = subprocess.check_output([self.adb, 'devices', '-l'], stderr=subprocess.DEVNULL, timeout=3).decode().splitlines()
        if not any(row.split()[:2] == [self.serial, 'device'] and ' usb:' in row for row in devices):
            raise ValueError('The configured Android phone is not connected over authorized USB')
        identity = secrets.randbelow(0x7ffffffe) + 1
        self.remote = f'/data/local/tmp/ws-android-mouse-{identity:08x}.jar'
        self.run('push', str(self.server), self.remote)
        self.port = int(self.run('forward', 'tcp:0', f'localabstract:scrcpy_{identity:08x}').strip())
        options = [f'scid={identity:x}', 'video=false', 'audio=false', 'control=true', 'tunnel_forward=true',
                   'send_device_meta=false', 'clipboard_autosync=false', 'power_on=false', 'cleanup=false', 'log_level=warn']
        self.process = subprocess.Popen([self.adb, '-s', self.serial, 'shell', f'CLASSPATH={self.remote}',
                                        'app_process', '/', 'com.genymobile.scrcpy.Server', '5.0.1', *options],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        until = time.monotonic() + 4
        while time.monotonic() < until and self.process.poll() is None:
            channel = None
            try:
                channel = socket.create_connection(('127.0.0.1', self.port), timeout=.15)
                channel.settimeout(.2)
                if channel.recv(1) == b'\0':
                    self.channel = channel
                    return
            except OSError:
                pass
            if channel:
                channel.close()
            time.sleep(.05)
        raise ValueError('The Android input server did not become ready')

    def begin(self, fraction=.5):
        self.connect()
        self.channel.sendall(create_packet())
        self.created = True
        until = time.monotonic() + 1.5
        while time.monotonic() < until:
            dump = self.run('shell', 'dumpsys', 'input').decode()
            if DEVICE in dump:
                width, height = display_size(dump)
                self.send(*entry_delta(width, height, fraction), 0, 0, 0)
                return width
            time.sleep(.012)
        raise ValueError('Android did not create the virtual mouse; check UHID access')

    def send(self, *args):
        if not self.created or not self.channel or self.process.poll() is not None:
            raise ValueError('The Android mouse connection was lost')
        self.channel.sendall(input_packet(*args))

    def pointer(self):
        return pointer_surface(self.run('shell', r"dumpsys SurfaceFlinger | grep -A 7 '^\* Layer .* (Sprite#'", timeout=1).decode())

    def end(self, *, leave_edge=False):
        if self.created and self.channel:
            try:
                release = input_packet(0, 0, 0, 0, 0)
                if leave_edge:
                    release += input_packet(0, 48, 0, 0, 0)
                self.channel.sendall(release + struct.pack('>BH', 14, HID_ID))
            except OSError:
                pass
        self.created = False

    def close(self):
        self.end()
        if self.channel:
            self.channel.close()
            self.channel = None
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=1)
            self.process = None
        if self.port:
            try:
                self.run('forward', '--remove', f'tcp:{self.port}', timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
            self.port = None
        if self.remote:
            try:
                self.run('shell', 'rm', '-f', self.remote, timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
            self.remote = None


class Service:
    def __init__(self, config):
        self.transport = Transport(config)
        self.active = False
        self.last = self.idle_since = time.monotonic()
        self.error = ''
        self.sessions = self.reports = 0
        self.button_reports = self.wheel_reports = 0
        self.generation = 0
        self.pointer_stop = None
        self.phone_pointer = None
        self.top_armed = False
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.registration = self.bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.call, None, None)
        self.owner = Gio.bus_own_name_on_connection(self.bus, NAME, Gio.BusNameOwnerFlags.NONE, None, None)
        GLib.timeout_add(500, self.tick)

    def stop(self, reason='returned'):
        was_active = self.active
        self.active = False
        self.generation += 1
        if self.pointer_stop:
            self.pointer_stop.set()
        fraction = -1.0
        if reason == 'android-top-edge' and self.phone_pointer is not None:
            fraction = max(0., min(1., (self.phone_pointer[0] + SPRITE_HOTSPOT) / (self.width - 1)))
        self.transport.end(leave_edge=fraction >= 0)
        self.idle_since = time.monotonic()
        if was_active:
            self.bus.emit_signal(None, PATH, NAME, 'Stopped', GLib.Variant('(sd)', (reason, fraction)))
            print('android-mouse: stopped ' + reason, flush=True)
        if was_active:
            self.bus.call('org.gnome.Shell', '/org/gnome/Shell/Extensions/AndroidMouse',
                          'org.gnome.Shell.Extensions.AndroidMouse', 'Leave', None, None,
                          Gio.DBusCallFlags.NONE, 700, None, None)

    def call(self, connection, sender, path, interface, method, parameters, invocation):
        try:
            if method == 'Prepare':
                if not self.active:
                    self.transport.connect()
                    self.idle_since = time.monotonic()
                invocation.return_value(None)
            elif method in ('Begin', 'BeginAt'):
                if not self.active:
                    duration = parameters.unpack()[0]
                    if not 1 <= duration <= 60:
                        raise ValueError('Capture is limited to sixty seconds')
                    fraction = parameters.unpack()[1] if method == 'BeginAt' else .5
                    self.width = self.transport.begin(fraction)
                    self.phone_pointer = None
                    self.buttons = 0
                    self.active = True
                    self.generation += 1
                    self.deadline = time.monotonic() + duration
                    self.started = time.monotonic()
                    self.session_reports = 0
                    self.top_armed = False
                    self.last_vertical = self.started
                    self.last_horizontal = self.started
                    self.position(fraction)
                    self.vertical_direction = 0
                    self.pointer_stop = threading.Event()
                    threading.Thread(target=self.watch_pointer, args=(self.generation, self.pointer_stop), daemon=True).start()
                    self.sessions += 1
                    self.error = ''
                    print('android-mouse: session started', flush=True)
                self.last = time.monotonic()
                invocation.return_value(GLib.Variant('(b)', (True,)))
            elif method == 'Input':
                if self.active:
                    report = parameters.unpack()
                    self.transport.send(*report)
                    if report[0]:
                        self.last_horizontal = time.monotonic()
                    if report[1]:
                        self.last_vertical = time.monotonic()
                        self.vertical_direction = report[1]
                    if getattr(self, 'buttons', 0) and not report[4]:
                        self.last_vertical = time.monotonic()
                    self.buttons = report[4]
                    if report[4]: self.button_reports += 1
                    if report[2] or report[3]: self.wheel_reports += 1
                    self.last = time.monotonic()
                    self.reports += 1
                    self.session_reports += 1
                invocation.return_value(None)
            elif method == 'End':
                self.stop()
                invocation.return_value(None)
            elif method == 'Heartbeat':
                self.last = time.monotonic()
                invocation.return_value(GLib.Variant('(b)', (self.active,)))
            elif method == 'GetStatus':
                value = {'active': self.active, 'sessions': self.sessions, 'reports': self.reports, 'error': self.error,
                         'phone_pointer': self.phone_pointer, 'top_armed': self.top_armed}
                value.update(button_reports=self.button_reports, wheel_reports=self.wheel_reports)
                invocation.return_value(GLib.Variant('(s)', (json.dumps(value),)))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.error = str(error) if isinstance(error, ValueError) else 'Android USB input failed'
            self.stop('connection-error')
            self.transport.close()
            invocation.return_dbus_error(NAME + '.Error', self.error)

    def position(self, fraction):
        self.bus.emit_signal(None, PATH, NAME, 'Position', GLib.Variant('(du)', (fraction, self.width)))

    def watch_pointer(self, generation, stopped):
        synced = None
        while not stopped.wait(.025):
            if not self.active or self.generation != generation:
                return
            now = time.monotonic()
            horizontal = self.last_horizontal
            check_top = self.vertical_direction < 0 and now - self.last_vertical <= .5
            sync = horizontal != synced and now - horizontal >= .1
            if self.buttons or not (check_top or sync):
                continue
            try:
                point = self.transport.pointer()
                if stopped.is_set() or self.generation != generation:
                    return
                if sync and self.last_horizontal == horizontal:
                    synced = horizontal
                    fraction = max(0., min(1., (point[0] + SPRITE_HOTSPOT) / (self.width - 1)))
                    self.position(fraction)
                self.phone_pointer = point
                if point[1] + SPRITE_HOTSPOT > 16:
                    self.top_armed = True
                elif (self.top_armed or self.vertical_direction < 0) and point[1] + SPRITE_HOTSPOT <= 12 and not getattr(self, 'buttons', 0):
                    GLib.idle_add(self.return_from_top, generation, 'android-top-edge')
                    return
            except (OSError, ValueError, subprocess.SubprocessError):
                GLib.idle_add(self.return_from_top, generation, 'pointer-monitor-error')
                return

    def return_from_top(self, generation, reason):
        if self.active and self.generation == generation:
            self.stop(reason)
        return GLib.SOURCE_REMOVE

    def tick(self):
        if self.active and time.monotonic() >= self.deadline:
            self.stop('deadline')
        elif self.active and time.monotonic() - self.started > 2 and not self.session_reports:
            self.stop('no-forwarded-input')
        elif self.active and (time.monotonic() - self.last > 2 or self.transport.process.poll() is not None):
            self.stop('watchdog')
        if not self.active and self.transport.channel and time.monotonic() - self.idle_since > 300:
            self.transport.close()
        return GLib.SOURCE_CONTINUE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['serve', 'status', 'stop'])
    args = parser.parse_args()
    if args.command != 'serve':
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        value = bus.call_sync(NAME, PATH, NAME, 'GetStatus' if args.command == 'status' else 'End',
                              None, None, Gio.DBusCallFlags.NONE, 1500, None)
        if value:
            print(value.unpack()[0])
        return
    service = Service(json.loads(CONFIG.read_text()))
    loop = GLib.MainLoop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signum, lambda: (loop.quit(), GLib.SOURCE_REMOVE)[1])
    try:
        loop.run()
    finally:
        service.stop('service-exit')
        service.transport.close()


if __name__ == '__main__':
    main()
