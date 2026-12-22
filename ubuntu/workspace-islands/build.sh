#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
root=$PWD
revision=8d99a01815ac345dfccc75361e766f23e66f5361
mkdir -p build
work=$(mktemp -d "$root/build/islands.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

git -c advice.detachedHead=false clone --quiet --depth 1 --branch v0.1.2 \
    https://github.com/danielbernalo/gnome-workspace-islands.git "$work/upstream"
if [[ $(git -C "$work/upstream" rev-parse HEAD) != "$revision" ]]; then
    echo 'Unexpected Workspace Islands revision' >&2
    exit 1
fi

git -C "$work/upstream" apply --directory=src "$root/extension.patch"
bundle=$work/upstream/src
cp src/*.js src/*.css "$work/upstream/LICENSE" "$bundle/"
glib-compile-schemas --strict "$bundle/schemas"
for file in "$bundle"/*.js; do
    node --input-type=module --check < "$file"
done
for test in tests/*.cjs; do
    node "$test" "$bundle"
done

(cd "$bundle" && zip -q -r "$work/workspace-islands.zip" .)
mv "$work/workspace-islands.zip" build/workspace-islands.zip
echo 'Ready: build/workspace-islands.zip'
