#!/bin/bash
# Package the shipped atlas and generate shader constants from the artist's layout.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf dist/pkg && mkdir -p dist/pkg
python3 art/wgsl_constants.py > dist/pkg/atlas-layout.wgsl
for shader in pointer-cat cat-still; do
    cat dist/pkg/atlas-layout.wgsl src/cat-space.wgsl "src/$shader.wgsl" > "dist/pkg/$shader.wgsl"
done
rm dist/pkg/atlas-layout.wgsl
cp src/cat-atlas.png src/plugin.json src/day*.json src/night.json dist/pkg/
rm -f dist/solidcat.zip
(cd dist/pkg && zip -q -X ../solidcat.zip plugin.json pointer-cat.wgsl cat-still.wgsl cat-atlas.png day*.json night.json)
echo dist/solidcat.zip
