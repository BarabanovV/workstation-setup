import json
import sys
import urllib.request as u
from pathlib import Path

url = "http://127.0.0.1:8765/api/settings"
marker = Path(__file__).with_name("phonebox-enabled")
shortcut = {
    "id": "output-toggle",
    "label": "Аудиовыход",
    "icon": "🎧",
    "color": "#d8a763",
    "cmd": str(Path.home() / ".local/bin/studio-audio"),
    "args": "toggle",
    "toggle": False,
}


def controls(html, undo):
    def sub(a, b):
        nonlocal html
        if undo:
            a, b = b, a
        if html.count(a) != 1:
            raise ValueError("Unexpected controls widget. Check PhoneBox Linux 1.4.")
        html = html.replace(a, b)

    sub("--count: 9;", "--count: 10;")
    sub("expanded ? 13 : 9", "expanded ? 14 : 10")
    sub(
        "</style>",
        """  #output svg { color: #ffcf93; }
  #output svg, #output[data-state="headphones"] .spk, #output[data-state="speakers"] .hp { display:none; }
  #output[data-state="speakers"] .spk, #output[data-state="headphones"] .hp,
  #output[data-state="other"] .alt, #output[data-state="unavailable"] .alt { display:block; }
  #output, #mic { font-size:clamp(7px,calc(var(--key)*.185),10px); }
</style>""",
    )
    sub(
        '  <div class="lights"',
        '''  <button type="button" id="output" aria-label="Переключить аудиовыход" data-state="unavailable" disabled>
    <svg class="hp" viewBox="0 0 24 24"><path d="M3 16v-4a9 9 0 0 1 18 0v4"/><rect x="3" y="12" width="5" height="9" rx="2"/><rect x="16" y="12" width="5" height="9" rx="2"/></svg>
    <svg class="spk" viewBox="0 0 24 24"><rect x="2" y="3" width="8" height="18" rx="1.5"/><rect x="14" y="3" width="8" height="18" rx="1.5"/><circle cx="6" cy="15" r="2.1"/><circle cx="18" cy="15" r="2.1"/><path d="M6 8h.1M18 8h.1"/></svg>
    <svg class="alt" viewBox="0 0 24 24"><path d="M3 9h4l5-4v14l-5-4H3zM16 9q3 3 0 6M19 6q6 6 0 12"/></svg>
    <span id="output-label">—</span>
  </button>
  <div class="lights"''',
    )
    sub(
        "  const mic = ",
        """  const output = document.getElementById('output');
  const outputLabel = document.getElementById('output-label');
  let outputUntil = 0;
  output.addEventListener('click', () => {
    if (output.disabled) return;
    outputUntil = performance.now() + 650;
    output.disabled = true;
    phonebox.run('output-toggle');
    setTimeout(update, 700);
  });
  const mic = """,
    )
    sub(
        "    const source = online",
        """    const out = online ? value('linux-output') : 'unavailable';
    const labels = {headphones:'HD 599', speakers:'SADA', other:'Другой', unavailable:'—'};
    output.dataset.state = out;
    outputLabel.textContent = labels[out] || '—';
    output.setAttribute('aria-label','Переключить выход · ' + (labels[out] || 'Нет связи'));
    output.disabled = !online || out === 'unavailable' || now < outputUntil;
    const source = online""",
    )

    return html


def change(j, undo):
    matches = [
        w["options"]
        for w in j["pages"][0]["widgets"]
        if 'id="mic"' in (w.get("options") or {}).get("html", "")
        and 'id="lights-toggle"' in w["options"]["html"]
    ]
    if len(matches) != 1:
        raise ValueError("Expected one microphone and SkyDimo controls widget")
    w = matches[0]
    found = [s for s in j["shortcuts"] if s["id"] == shortcut["id"]]
    if undo:
        if found != [shortcut]:
            raise ValueError("Shortcut changed or missing")
        j["shortcuts"].remove(shortcut)
    else:
        if found or 'id="output"' in w["html"]:
            raise ValueError("Output controls already exist")
        j["shortcuts"].append(shortcut)
    w["html"] = controls(w["html"], undo)
    return w["html"]


def main(action):
    if action not in ("apply", "undo"):
        raise SystemExit("apply | undo")
    undo = action == "undo"
    if undo and not marker.exists():
        raise SystemExit("No managed PhoneBox integration")
    http = u.build_opener(u.ProxyHandler({}))
    with http.open(url, timeout=4) as r:
        j = json.load(r)
        version = r.headers["X-Config-Version"]
    if not version:
        raise SystemExit("Missing PhoneBox config version")
    change(j, undo)
    request = u.Request(
        url,
        data=json.dumps(j).encode(),
        headers={"Content-Type": "application/json", "X-Config-Version": version},
        method="PUT",
    )
    with http.open(request, timeout=5) as r:
        print("PhoneBox", r.status)
    if undo:
        marker.unlink()
    else:
        marker.touch()
    with http.open(url, timeout=4) as r:
        actual = json.load(r)
    if actual["pages"] != j["pages"] or actual["shortcuts"] != j["shortcuts"]:
        raise SystemExit("Check the panel in the PhoneBox editor")


if __name__ == "__main__":
    main(sys.argv[1])
