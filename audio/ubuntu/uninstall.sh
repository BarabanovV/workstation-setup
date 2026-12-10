#!/bin/bash
set -euo pipefail
umask 077
app="$HOME/.config/studio-audio"
units="$HOME/.config/systemd/user"
bin="$HOME/.local/bin"
launcher="$HOME/.local/share/applications/solo-voice-check.desktop"
if [[ ! -f "$app/.managed" ]]; then echo 'No managed installation.'; exit 1; fi
if [[ -f "$app/phonebox-enabled" ]]; then /usr/bin/python3 "$app/panel.py" undo; fi
systemctl --user disable --now studio-output.service studio-filters.service
if [[ -f "$app/original-key.json" ]]; then /usr/bin/python3 "$app/binding.py" undo; fi
mkdir -p "$HOME/.local/state/studio-audio"
save=$(mktemp -d "$HOME/.local/state/studio-audio/removed.XXXXXXXX")
for tool in studio-audio solo-noise; do
    if [[ "$(readlink "$bin/$tool" || true)" == "$app/$tool" ]]; then unlink "$bin/$tool"; fi
done
for file in "$units"/studio-{filters,output}.service "$launcher" "$app"; do
    if [[ -e "$file" ]]; then mv "$file" "$save/"; fi
done
systemctl --user daemon-reload
printf 'Saved files in %s\n' "$save"
