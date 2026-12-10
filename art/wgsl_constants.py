#!/usr/bin/env python3
"""Print the WGSL constants for the atlas layout (art/atlas-layout.json): cell size, columns, and for
each animation its first cell, frame count, and fps; for the distance-locked gaits also the ground speed
and the stride, in cell points at size 1.  build.sh puts these in front of each shader."""
import json
from pathlib import Path

layout = json.loads((Path(__file__).resolve().parent / "atlas-layout.json").read_text())
print("// Generated from art/atlas-layout.json by build.sh; do not edit.")
print(f'const CELL = vec2<f32>({layout["cell_px"][0]}.0, {layout["cell_px"][1]}.0);')
print(f'const COLS = {layout["columns"]}u;')
for a in layout["animations"]:
    print(f'const {a["name"].upper()} = vec3<f32>({a["first"]}.0, {a["frames"]}.0, {a["fps"]}.0);')
    if "speed" in a:
        print(f'const {a["name"].upper()}_SPEED = {a["speed"]};')
        print(f'const {a["name"].upper()}_STRIDE = {a["speed"] * a["frames"] / a["fps"]:.4f};')
