"""Windows USB transport adapted from workstation-setup/ubuntu/android-mouse revision 18."""
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import time
from threading import Timer
from pathlib import Path

DEVICE = 'Workstation Android Mouse'
HID_ID = 42
SPRITE_HOTSPOT = 10
DESCRIPTOR = bytes.fromhex('05010902a1010901a10005091901290515002501750195058102750395018103'
                           '05010930093116008026ff7f75109502810609381581257f750895018106'
                           '050c0a38021581257f750895018106c0c0')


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
    def __init__(self):
        config = json.loads((Path(os.environ["APPDATA"]) / "PhoneBox/config.json").read_text(encoding="utf-8-sig"))
        self.adb = config["adbPath"]
        self.server = Path(os.environ["LOCALAPPDATA"]) / "PhoneBox/AndroidMouse/scrcpy-server-v5.0.1"
        self.serial = config["deviceSerial"]
        self.process = self.channel = self.port = self.remote = None
        self.checked_at = 0
        self.shell = None
        self.created = False

    def run(self, *args, timeout=4):
        return subprocess.check_output([self.adb, '-s', self.serial, *args], stderr=subprocess.DEVNULL, timeout=timeout,
                                       creationflags=subprocess.CREATE_NO_WINDOW)

    def connect(self):
        if self.channel and self.process.poll() is None and self.shell and self.shell.poll() is None:
            return
        self.close()
        if not self.server.is_file():
            raise ValueError('Configure the installed scrcpy 5.0.1 server file')
        # On Windows "devices -l" omits the usb: field. The -d selector only matches USB.
        attached = subprocess.check_output([self.adb, '-d', 'get-serialno'], stderr=subprocess.DEVNULL,
                                           timeout=3, creationflags=subprocess.CREATE_NO_WINDOW).decode(errors='replace').replace('\r', '').strip()
        if not self.serial or attached != self.serial:
            raise ValueError("The configured USB phone is unavailable")
        identity = secrets.randbelow(0x7ffffffe) + 1
        self.remote = f'/data/local/tmp/ws-android-mouse-{identity:08x}.jar'
        self.run('push', str(self.server), self.remote)
        self.port = int(self.run('forward', 'tcp:0', f'localabstract:scrcpy_{identity:08x}').strip())
        options = [f'scid={identity:x}', 'video=false', 'audio=false', 'control=true', 'tunnel_forward=true',
                   'send_device_meta=false', 'clipboard_autosync=false', 'power_on=false', 'cleanup=false', 'log_level=warn']
        self.process = subprocess.Popen([self.adb, '-s', self.serial, 'shell', f'CLASSPATH={self.remote}',
                                        'app_process', '/', 'com.genymobile.scrcpy.Server', '5.0.1', *options],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        until = time.monotonic() + 4
        while time.monotonic() < until and self.process.poll() is None:
            channel = None
            try:
                channel = socket.create_connection(('127.0.0.1', self.port), timeout=.15)
                channel.settimeout(.2)
                if channel.recv(1) == b'\0':
                    self.channel = channel
                    self.shell = subprocess.Popen(
                        [self.adb, '-s', self.serial, 'shell', '-T'],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW)
                    self.checked_at = 0
                    return
            except OSError:
                pass
            if channel:
                channel.close()
            time.sleep(.05)
        raise ValueError('The Android input server did not become ready')

    def query(self, command):
        # Only the transport worker uses this pipe. Bound each diagnostic read on USB loss.
        shell = self.shell
        deadline = Timer(1.5, shell.kill)
        deadline.start()
        try:
            shell.stdin.write((command + "\necho __PHONEBOX_END__\n").encode())
            shell.stdin.flush()
            lines = []
            for line in shell.stdout:
                if line.strip() == b'__PHONEBOX_END__':
                    return b''.join(lines).decode(errors='replace').replace('\r', '')
                lines.append(line)
            raise ConnectionError('Android diagnostic connection was lost')
        finally:
            deadline.cancel()

    def prepare(self):
        self.connect()
        if time.monotonic() - self.checked_at <= .35:
            return
        if 'Interactive: true' not in self.query("dumpsys input | grep 'Interactive:'"):
            raise ValueError('Phone is sleeping')
        self.checked_at = time.monotonic()

    def begin(self):
        self.connect()
        if time.monotonic() - self.checked_at > .35:
            self.prepare()
        self.checked_at = 0
        self.channel.sendall(create_packet())
        self.created = True
        until = time.monotonic() + 1.5
        while time.monotonic() < until:
            dump = self.query("dumpsys input | grep -E 'Viewport INTERNAL:|Workstation Android Mouse'")
            if DEVICE in dump:
                return display_size(dump)
            time.sleep(.012)
        raise ValueError('Android did not create the virtual mouse; check UHID access')

    def send(self, *args):
        if not self.created or not self.channel or self.process.poll() is not None:
            raise ValueError('The Android mouse connection was lost')
        self.channel.sendall(input_packet(*args))

    def pointer(self):
        return pointer_surface(self.query(r"dumpsys SurfaceFlinger | grep -A 7 '^\* Layer .* (Sprite#'"))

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
        if self.shell:
            self.shell.kill()
            self.shell.communicate(timeout=2)
            self.shell = None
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
