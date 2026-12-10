#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
app="$HOME/.config/studio-audio"
units="$HOME/.config/systemd/user"
bin="$HOME/.local/bin"
launcher="$HOME/.local/share/applications/solo-voice-check.desktop"
for file in "$app" "$units"/studio-{filters,output}.service "$bin"/{studio-audio,solo-noise} "$launcher"; do
    if [[ -e "$file" || -L "$file" ]]; then
        printf 'Existing installation or file at %s. Back it up and remove it first.\n' "$file" >&2
        exit 1
    fi
done
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
/usr/bin/python3 runtime/devices.py "$work/devices.json"
archive="$work/rnnoise-0.2.tar.gz"
curl --fail --location --silent --show-error --proto '=https' --max-time 120 \
    https://github.com/xiph/rnnoise/releases/download/v0.2/rnnoise-0.2.tar.gz -o "$archive"
echo "90fce4b00b9ff24c08dbfe31b82ffd43bae383d85c5535676d28b0a2b11c0d37  $archive" | sha256sum -c -
tar -xzf "$archive" -C "$work"
rn="$work/rnnoise-0.2"
(cd "$rn" && ./configure --disable-static --enable-x86-rtcd && make -j2 librnnoise.la)
cp -L "$rn/.libs/librnnoise.so" "$work/librnnoise.so.0"
gcc -Wall -O2 -shared -fPIC -I"$rn/include" runtime/noise.c -L"$work" -l:librnnoise.so.0 -lm -Wl,-rpath,'$ORIGIN' -o "$work/noise.so"
gcc -Wall -O2 -shared -fPIC runtime/voice.c -L"$work" -l:noise.so -Wl,-rpath,'$ORIGIN' -lm -o "$work/voice.so"
mkdir -p "$units" "$bin" "$(dirname "$launcher")"
mkdir "$app"
cp runtime/*.py runtime/restore-flat bin/* "$work"/{devices.json,voice.so,noise.so,librnnoise.so.0} "$app/"
cp "$rn/COPYING" "$app/RNNoise-COPYING"
mkdir "$app/profiles"
cp ../profiles/*.json "$app/profiles/"
echo strong > "$app/Quiet"
/usr/bin/python3 "$app/build.py"
for tool in studio-audio solo-noise; do ln -s "$app/$tool" "$bin/$tool"; done
cp systemd/*.service "$units/"
cat > "$launcher" <<EOF
[Desktop Entry]
Type=Application
Name=SoloCast Voice Check
Name[ru]=Проверка голоса SoloCast
Exec=/usr/bin/python3 "$app/voice-check.py"
Icon=audio-input-microphone
Categories=AudioVideo;Audio;
EOF
touch "$app/.managed"
/usr/bin/python3 "$app/binding.py" apply
systemctl --user daemon-reload
systemctl --user enable --now studio-filters.service studio-output.service
