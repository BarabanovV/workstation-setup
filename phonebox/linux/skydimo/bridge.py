#!/usr/bin/python3
import colorsys
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import time
import urllib.request
import dbus
import dbus.mainloop.glib
import gi
import numpy as np

repository = gi.Repository.get_default()
repository.prepend_search_path('/usr/lib/gnome-shell')
repository.prepend_library_path('/usr/lib/gnome-shell')
gi.require_version('Gvc', '1.0')
gi.require_version('Gst', '1.0')
from gi.repository import GLib, GLibUnix, Gst, Gvc

BASE = Path.home() / '.local/opt/skydimo-3.0.3-rc9.16'
ROOT = Path(os.environ['XDG_RUNTIME_DIR']) / 'skydimo-display'
W, H = 320, 180
NAME = 'org.gnome.Mutter.ScreenCast'
MODES = ('screen', 'horizontal', 'vertical', 'off')
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
LUT = np.rint((np.arange(256)[:, None] / 255) ** 1.5 * 255 * [.36, .72, 1]).astype('uint8')
RAINBOW = np.array([colorsys.hsv_to_rgb(i / 256, 1, 1)[::-1] for i in range(256)]) * 255

def interface(path, suffix=''):
    return dbus.Interface(bus.get_object(NAME, path), NAME + suffix)

def pipeline(spec, monitor=None):
    pipe = Gst.parse_launch(spec)
    if monitor:
        pipe.get_by_name('audio').set_property('device', monitor)
    b = pipe.get_bus()
    b.add_signal_watch()
    b.connect('message::error', lambda b, m: fail(m.parse_error()))
    b.connect('message::eos', lambda *_: fail('stream ended'))
    if pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
        raise RuntimeError('pipeline did not start')
    return pipe

def fail(reason):
    print(reason, flush=True)
    loop.quit()

class Display:
    mode = ''
    source = session = None
    published = None
    last = sent = 0
    level = 0

    def __init__(self):
        self.mixer = Gvc.MixerControl(name='SkyDimo output tracker')
        self.mixer.open()
        self.music_sink = None
        self.output = pipeline(f'appsrc name=feed is-live=true do-timestamp=true format=time caps=video/x-raw,format=BGRx,width={W},height={H},framerate=30/1,pixel-aspect-ratio=1/1 ! queue leaky=downstream max-size-buffers=2 ! videoconvertscale ! ximagesink sync=false force-aspect-ratio=false')
        self.feed = self.output.get_by_name('feed')
        self.image = np.zeros((H, W, 4), dtype='uint8')

    def draw(self):
        buf = Gst.Buffer.new_wrapped(self.image[:, ::-1].tobytes())
        if self.feed.emit('push-buffer', buf) != Gst.FlowReturn.OK:
            raise RuntimeError('virtual display unavailable')
        self.last = time.monotonic()

    def sample(self, sink):
        buf = sink.emit('pull-sample').get_buffer()
        raw = buf.extract_dup(0, buf.get_size())
        if self.mode == 'screen':
            pixels = np.frombuffer(raw, np.uint8).reshape(H, W, 4)
            for c in range(3):
                self.image[:,:,c] = LUT[pixels[:,:,c], c]
        else:
            samples = np.frombuffer(raw, np.float32)
            rms = np.sqrt(np.mean(samples ** 2))
            self.level = max(self.level * .89, min(1., max(0., (float(rms) * 5) ** .5 - .015)))
            horizontal = self.mode == 'horizontal'
            n = W if horizontal else H
            distance = np.linspace(0, 1, n) if horizontal else np.linspace(1, 0, n)
            colors = RAINBOW[(distance * 170 + time.monotonic() * 38).astype(int) % 256]
            colors *= np.clip((self.level - distance) * 14, 0, 1)[:, None]
            self.image[:,:,:3] = colors[None,:,:] if horizontal else colors[:,None,:]
        self.draw()
        return Gst.FlowReturn.OK

    def receive(self, spec, monitor=None):
        self.source = pipeline(spec + ' ! appsink name=sample emit-signals=true sync=false max-buffers=1 drop=true', monitor)
        self.source.get_by_name('sample').connect('new-sample', self.sample)

    def stop(self):
        if self.source:
            self.source.set_state(Gst.State.NULL)
            self.source.get_bus().remove_signal_watch()
            self.source = None
        if self.session:
            self.session.Stop()
            self.session = None

    def follow_output(self):
        sink = self.mixer.get_default_sink() if self.mixer.get_state() == Gvc.MixerControlState.READY else None
        name = sink.get_name() if sink else None
        if name == self.music_sink:
            return
        self.stop()
        self.music_sink = name
        self.level = self.last = 0
        self.started = time.monotonic()
        if name:
            self.receive('pulsesrc name=audio client-name=SkyDimo buffer-time=100000 latency-time=30000 ! audioconvert ! audio/x-raw,channels=1,format=F32LE', name + '.monitor')
        else:
            self.image.fill(0)
            self.draw()

    def change(self, mode):
        self.stop()
        self.mode = mode
        self.music_sink = None
        self.sent = self.level = self.last = 0
        self.started = time.monotonic()
        self.image.fill(0)
        if mode == 'off':
            self.draw()
        elif mode == 'screen':
            session = self.session = interface(interface('/org/gnome/Mutter/ScreenCast').CreateSession({}), '.Session')
            stream = interface(session.RecordMonitor(os.environ['SKYDIMO_MONITOR'], {'cursor-mode': dbus.UInt32(0)}), '.Stream')
            def ready(node):
                if self.session == session:
                    self.receive(f'pipewiresrc path={node} ! queue max-size-buffers=1 leaky=downstream ! videorate drop-only=true ! video/x-raw,max-framerate=30/1 ! videoconvertscale ! video/x-raw,width={W},height={H},format=BGRx')
            stream.connect_to_signal('PipeWireStreamAdded', ready)
            session.Start()
        else:
            self.draw()

    def poll(self):
        try:
            if core.poll() is not None or xvfb.poll() is not None:
                raise RuntimeError('SkyDimo or Xvfb stopped')
            mode = (ROOT / 'mode').read_text().strip()
            if mode in MODES and mode != self.mode:
                self.change(mode)
            if self.mode in ('horizontal', 'vertical'):
                if self.mixer.get_state() == Gvc.MixerControlState.FAILED:
                    self.mixer.close()
                    self.mixer.open()
                self.follow_output()
            now = time.monotonic()
            if not self.last and now - self.started > 8:
                raise RuntimeError('no input frames')
            state = 'other' if (ROOT / 'native-effect').exists() else self.mode
            if self.last and (now - self.sent > 15 or state != self.published):
                req = urllib.request.Request('http://127.0.0.1:8765/api/push/skydimo-mode?ttl=45', data=state.encode(), headers={'Content-Type':'text/plain'})
                try:
                    with HTTP.open(req, timeout=.5):
                        self.sent = now
                        self.published = state
                except OSError:
                    self.sent = now - 13
        except Exception as exc:
            fail(exc)
            return False
        return True

if __name__ == '__main__':
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    loop = GLib.MainLoop()
    ROOT.mkdir(mode=0o700, exist_ok=True)
    if not (ROOT / 'mode').exists():
        (ROOT / 'mode').write_text('screen')
    os.environ['SKY_DESKTOP_DISPLAY'] = os.environ['DISPLAY']
    os.environ['SKY_DESKTOP_AUTH'] = os.environ['XAUTHORITY']
    os.environ.update(DISPLAY=':187', XAUTHORITY=str(ROOT / 'auth'), XDG_SESSION_TYPE='x11', GDK_BACKEND='x11')
    os.environ.pop('WAYLAND_DISPLAY', None)
    (ROOT / 'auth').touch(mode=0o600)
    sp.run(['xauth', '-q'], input='add :187 . ' + os.urandom(16).hex() + '\n', text=True, check=True)
    xvfb = sp.Popen([BASE / 'bin/Xvfb', ':187', '-nolisten', 'tcp', '-auth', ROOT / 'auth', '-screen', '0', f'{W}x{H}x24', '-noreset'])
    for _ in range(40):
        time.sleep(.05)
        if xvfb.poll() is not None:
            sys.exit('virtual display busy')
        if sp.run(['xdpyinfo'], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0:
            break
    else:
        sys.exit('no virtual display')
    Gst.init(None)
    display = Display()
    core = sp.Popen([BASE / 'run', 'session'], stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    GLib.timeout_add(150, display.poll)
    stopping = False
    def shutdown():
        global stopping
        stopping = True
        loop.quit()
        return False
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, shutdown)
    loop.run()
    display.stop()
    display.mixer.close()
    display.output.set_state(Gst.State.NULL)
    for child in (core, xvfb):
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=1)
            except sp.TimeoutExpired:
                child.kill()
    sys.exit(0 if stopping else 1)
