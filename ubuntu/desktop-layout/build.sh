#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for file in extension/*.js; do
    node --input-type=module --check < "$file"
done
node tests/layout.cjs
mkdir -p build
work=$(mktemp -d "$PWD/build/pack.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
(cd extension && zip -q "$work/desktop-layout.zip" metadata.json extension.js layout.js)
zip -q -j "$work/desktop-layout.zip" LICENSE
mv "$work/desktop-layout.zip" build/
echo 'Ready: build/desktop-layout.zip'
