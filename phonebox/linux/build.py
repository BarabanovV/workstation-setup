#!/usr/bin/env python3
"""Build native PhoneBox page files using only the public sources in this checkout."""
import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build"
MIME = {".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml"}


def inline_asset(match):
    asset = ROOT / "assets" / match.group(1)
    encoded = base64.b64encode(asset.read_bytes()).decode("ascii")
    return f"data:{MIME[asset.suffix]};base64,{encoded}"


def export(name, pages):
    OUT.mkdir(exist_ok=True)
    target = OUT / name
    target.write_text(json.dumps({"phonebox": "pages", "version": 1, "pages": pages},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(target.name)


def main():
    pages = json.loads((ROOT / "layout.json").read_text(encoding="utf-8"))
    for page in pages:
        for widget in page["widgets"]:
            if widget["type"] == "html":
                html = (ROOT / "widgets" / widget.pop("source")).read_text(encoding="utf-8")
                html = re.sub(r"asset:([\w.-]+)", inline_asset, html)
                widget["options"] = {"transparent": True, "html": html}
    export("linux.pages.json", pages)
    html = (ROOT / "examples/microphone/widget.html").read_text(encoding="utf-8")
    export("microphone.page.json", [{"id": "ws11-microphone", "title": "Микрофон",
                                     "icon": "🎙", "enabled": True, "widgets": [{
                                         "id": "mic-indicator", "type": "html", "x": 0, "y": 0,
                                         "w": 4, "h": 2, "options": {"html": html}}]}])


if __name__ == "__main__":
    main()
