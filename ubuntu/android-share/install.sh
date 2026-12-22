#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
app="$HOME/.local/libexec/workstation-setup/android-share"
entry="$HOME/.local/share/applications/workstation-android-share.desktop"
for file in "$app" "$entry"; do
    if [[ -e "$file" || -L "$file" ]]; then
        echo 'Android Share is already installed or a path is occupied' >&2
        exit 1
    fi
done
install -Dm755 send.py "$app"
/usr/bin/python3 - "$app" "$entry" <<'PY'
from pathlib import Path
import sys

app = sys.argv[1]
for char in ['\\', '"', '$', '`']:
    app = app.replace(char, '\\' + char)
app = app.replace('\\', '\\\\').replace('%', '%%')
entry = Path(sys.argv[2])
entry.parent.mkdir(parents=True, exist_ok=True)
with entry.open("x", encoding="utf-8") as file:
    file.write(f"""[Desktop Entry]
Type=Application
Name=Send to Android
Exec="{app}" %F
Icon=bluetooth
Terminal=false
Categories=Network;FileTransfer;
""")
PY
