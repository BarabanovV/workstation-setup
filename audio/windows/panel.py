"""Optional output switch for the Windows PhoneBox home dock."""
import argparse
import json
import urllib.request as http
from pathlib import Path

from studio import STATE, endpoint_id


def controls(html, undo=False):
    def replace(a, b):
        nonlocal html
        if undo:
            a, b = b, a
        if html.count(a) != 1:
            raise ValueError(a)
        html = html.replace(a, b)
    replace('--count: 8;', '--count: 9;')
    replace('expanded ? 12 : 8', 'expanded ? 13 : 9')
    replace('100vw - 61px', '100vw - 68px')
    replace('</style>', '''  #output { font-size: clamp(7px, calc(var(--key) * .17), 10px); }
  #output[data-state="headphones"] svg { color: #82d1bd; }
  #output[data-state="speakers"] svg { color: #ffbe76; }
  #output svg > g { display: none; }
  #output[data-state="headphones"] .phones, #output[data-state="speakers"] .boxes,
  #output:not([data-state="headphones"]):not([data-state="speakers"]) .unknown { display: inline; }
  #output span { max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
  #output[aria-busy="true"] { border-color: #bdac96; border-style: dashed; }
</style>''')
    anchor = '  <button type="button" data-app-shortcut="display-toggle"'
    replace(anchor, '''  <button id="output" type="button" disabled>
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <g class="phones"><path d="M3 15v-3a9 9 0 0 1 18 0v3"/><rect x="3" y="12" width="5" height="9" rx="2"/><rect x="16" y="12" width="5" height="9" rx="2"/></g>
      <g class="boxes"><rect x="2" y="4" width="8" height="16" rx="1.5"/><rect x="14" y="4" width="8" height="16" rx="1.5"/><circle cx="6" cy="14" r="2"/><circle cx="18" cy="14" r="2"/><path d="M6 8h.1M18 8h.1"/></g>
      <g class="unknown"><path d="M3 10h4l5-4v12l-5-4H3zM16 9l6 6m0-6-6 6"/></g>
    </svg>
    <span aria-live="polite">Звук</span>
  </button>
''' + anchor)
    replace('  const mic =', '''  const output = document.getElementById('output');
  const outputText = output.querySelector('span');
  let switchingFrom = '', switchUntil = 0;
  output.addEventListener('click', () => {
    if (output.disabled) return;
    switchingFrom = output.dataset.state;
    switchUntil = performance.now() + 3500;
    update();
    runShortcut('output-toggle');
  });
  const mic =''')
    replace('    const source =', '''    const route = online ? value('windows-output') : 'unavailable';
    const headphones = route === 'headphones', speakers = route === 'speakers';
    if (route !== switchingFrom || now >= switchUntil) switchingFrom = '';
    const audioLabel = !online ? 'Нет связи' : headphones ? 'Наушники' :
      speakers ? 'Колонки' : route === 'other' ? 'Другой' : 'Нет звука';
    output.dataset.state = route;
    output.disabled = (!headphones && !speakers) || !!switchingFrom;
    output.setAttribute('aria-busy', String(!!switchingFrom));
    output.setAttribute('aria-label', 'Выход ПК — ' + audioLabel +
      (headphones ? '. Переключить на колонки' : speakers ? '. Переключить на наушники' : ''));
    if (outputText.textContent !== audioLabel) outputText.textContent = audioLabel;
    const source =''')
    replace("(!pushed['windows-mic'] || pushed['windows-mic'].expiresAt <= packet.ts)",
            "['windows-mic','windows-output'].some(k => !pushed[k] || pushed[k].expiresAt <= packet.ts)")
    return html


def shortcut(devices, exe):
    a, b = (endpoint_id(devices[k]) for k in ("headphones", "speakers"))
    return dict(id="output-toggle", label="Наушники / Колонки", color="#6b7280",
                icon="", cmd=str(exe), args=f'/SwitchDefault "{a}" "{b}" all', toggle=False)


def change(settings, action, undo=False):
    docks = [w["options"] for p in settings["pages"] if p["id"] == "windows"
             for w in p["widgets"] if w["id"] == "win-controls"]
    if len(docks) != 1:
        raise ValueError("Expected one windows/win-controls widget")
    dock = docks[0]
    matches = [s for s in settings["shortcuts"] if s["id"] == action["id"]]
    if matches != ([action] if undo else []):
        raise ValueError("Unexpected output-toggle shortcut. Inspect the panel first.")
    if not undo and 'id="output"' in dock["html"]:
        raise ValueError("Output button already present")
    dock["html"] = controls(dock["html"], undo)
    if undo:
        settings["shortcuts"].remove(action)
    else:
        settings["shortcuts"].append(action)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "apply", "undo"])
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    exe = args.executable.resolve()
    if exe.name.lower() != "soundvolumeview.exe" or not exe.is_file():
        parser.error("Pass the installed SoundVolumeView.exe")
    devices = json.loads((STATE / "devices.json").read_text(encoding="utf-8"))
    binding = shortcut(devices, exe)
    url = "http://127.0.0.1:8765/api/settings"
    client = http.build_opener(http.ProxyHandler({}))
    with client.open(url, timeout=5) as response:
        settings = json.load(response)
        version = response.headers.get("X-Config-Version")
    if not version:
        raise ValueError("Missing PhoneBox config version")
    marker = STATE / "phonebox-enabled"
    undo = args.action == "undo"
    if undo != marker.exists():
        raise ValueError("Check existing PhoneBox installation")
    change(settings, binding, undo)
    if args.action == "preview":
        print("Ready to add output-toggle to windows/win-controls")
        return
    request = http.Request(url, data=json.dumps(settings).encode(), method="PUT",
                           headers={"Content-Type": "application/json", "X-Config-Version": version})
    with client.open(request, timeout=5) as response:
        print("PhoneBox", response.status)
    if undo:
        marker.unlink()
    else:
        marker.touch()
    with client.open(url, timeout=5) as response:
        actual = json.load(response)
    if any(settings[k] != actual[k] for k in ("pages", "shortcuts")):
        raise ValueError("Inspect the saved layout and shortcuts in PhoneBox")


if __name__ == "__main__":
    main()
