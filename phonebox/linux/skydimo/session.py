#!/usr/bin/python3
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import time

base = Path(__file__).resolve().parent
root = Path(os.environ['XDG_RUNTIME_DIR']) / 'skydimo-display'
request = root / 'open-window'
custom = root / 'native-effect'
desktop = dict(os.environ, DISPLAY=os.environ['SKY_DESKTOP_DISPLAY'],
               XAUTHORITY=os.environ['SKY_DESKTOP_AUTH'], GDK_BACKEND='x11')
profiles = Path.home() / '.config/com.skydimo.desktop/profiles/advanced/devices'
stopping = False

def stop(*args):
    global stopping
    stopping = True

def finish(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()

def native_effect(restore=False):
    files = list(profiles.glob('*SK0L27*.json'))
    if len(files) != 1:
        return False
    path = files[0]
    data = json.loads(path.read_text())
    effects = data['effects']
    output, = effects['outputs']
    changed = (effects.get('selected') not in (None, 'ScreenMirror')
               or output.get('selected') != 'ScreenMirror'
               or effects.get('powerOff') or output.get('powerOff'))
    if changed and restore:
        effects.update(selected=None, powerOff=False)
        output.update(selected='ScreenMirror', powerOff=False)
        output['params'].setdefault('ScreenMirror', {})
        tmp = path.with_suffix('.display-tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        tmp.replace(path)
    return changed

def launch():
    return sp.Popen([base / 'bin/skydimo-core'])

signal.signal(signal.SIGTERM, stop)
stamp = (root / 'mode').stat().st_mtime_ns
core = launch()
windows = []
try:
    ready = time.monotonic() + 1
    while not stopping and core.poll() is None:
        windows = [w for w in windows if w.poll() is None]
        try:
            native = native_effect()
            new_stamp = (root / 'mode').stat().st_mtime_ns
        except (OSError, json.JSONDecodeError):
            time.sleep(.2)
            continue
        if native and stamp != new_stamp:
            reopen = bool(windows)
            for window in windows:
                finish(window)
            finish(core)
            native_effect(restore=True)
            core = launch()
            ready = time.monotonic() + 1
            if reopen:
                request.touch()
            native = False
        stamp = new_stamp
        if native != custom.exists():
            if native:
                custom.touch()
            else:
                custom.unlink(missing_ok=True)
        if request.exists() and time.monotonic() >= ready:
            request.unlink(missing_ok=True)
            windows.append(sp.Popen([base / 'bin/skydimo'], env=desktop))
        time.sleep(.25)
finally:
    for proc in windows + [core]:
        finish(proc)
