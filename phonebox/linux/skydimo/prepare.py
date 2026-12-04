#!/usr/bin/python3
import json
from pathlib import Path
import shutil

profiles = Path.home() / '.config/com.skydimo.desktop/profiles/advanced/devices'
device, = profiles.glob('*SK0L27*.json')
profile = json.loads(device.read_text())
effects = profile['effects']
output, = effects['outputs']
if output['id'] != 'out1' or output['segments']:
    raise SystemExit('Expected one unsegmented SK0L27 output')
backup = device.with_suffix('.before-display')
if not backup.exists():
    shutil.copy2(device, backup)
effects.update(brightness=100, powerOff=False, selected=None)
output.update(brightness=55, powerOff=False, selected='ScreenMirror')
output['params'].setdefault('ScreenMirror', {})
temp = device.with_suffix('.tmp')
temp.write_text(json.dumps(profile, ensure_ascii=False, indent=2))
temp.replace(device)
