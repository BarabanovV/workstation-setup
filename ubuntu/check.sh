#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$scratch/home" XDG_RUNTIME_DIR="$scratch/runtime"
mkdir -m 700 "$HOME" "$XDG_RUNTIME_DIR"
for dir in ubuntu/android-share ubuntu/android-mouse ubuntu/rgb-lighting audio/ubuntu phonebox/linux; do
    /usr/bin/python3 -m unittest discover -s "$dir/tests"
done
node ubuntu/android-mouse/tests/check_shell.cjs
node ubuntu/break-panel/tests/check-break-countdown.cjs
glib-compile-schemas --strict --dry-run ubuntu/break-panel/extension/schemas
bash ubuntu/desktop-layout/build.sh
bash ubuntu/workspace-islands/build.sh
bash ubuntu/android-share/install.sh
desktop-file-validate "$HOME/.local/share/applications/workstation-android-share.desktop"
"$HOME/.local/libexec/workstation-setup/android-share" --help >/dev/null
if bash ubuntu/android-share/install.sh >/dev/null 2>&1; then
    echo "Expected existing installation to be protected" >&2
    exit 1
fi
echo 'Ubuntu checks passed'
