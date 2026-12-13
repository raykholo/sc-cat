#!/usr/bin/env python3
"""Compare stripe texels with nearby body fur in the representative poses."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
w, h, atlas = preview.image.read(ROOT/'src/cat-atlas.png')
_, _, mask = preview.image.read(ROOT/'src/cat-mask.png')
layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
cw, ch = layout['cell_px']
weights = (.2126, .7152, .0722)

def light(pixel):
    return sum(a*b for a, b in zip(pixel, weights))/255

for path in sorted((ROOT/'coats').glob('*.json')):
    if path.name == 'coat.schema.json':
        continue
    name = path.stem
    coat = preview.check.load(ROOT/f'coats/{name}.json')
    differences = []
    for animation in layout['animations']:
        if animation['name'] not in ('sit', 'walk', 'nap', 'look_up', 'loaf'):
            continue
        n = animation['first']
        ox, oy = n % layout['columns'] * cw, n // layout['columns'] * ch
        for y in range(oy, oy+ch):
            for x in range(ox, ox+cw):
                p = (y*w+x)*4
                if mask[p]&15 != 2 or mask[p+1] & 3 != 1 or atlas[p+3] < 250:
                    continue
                # Use the nearest fur at the same height on either side.
                neighbours = []
                def paint(q):
                    m = bytearray(mask[q:q+4])
                    m[1] = (m[1] & 3) | 252
                    return preview.coat(atlas[q:q+4], m, coat)[:3]
                centre_paint = paint(p)
                for direction in (-1, 1):
                    for distance in range(1, 9):
                        nx = x+direction*distance
                        if not ox <= nx < ox+cw:
                            break
                        q = (y*w+nx)*4
                        if mask[q]&15 == 1 and mask[q+1] & 3 == 1 and atlas[q+3] >= 250:
                            # Patch edges are intentional colour changes, not streaks.
                            if coat['stripes'] is None and max(abs(a-b) for a,b in zip(centre_paint, paint(q))) > 2:
                                break
                            neighbours.append(light(preview.coat(atlas[q:q+4], mask[q:q+4], coat)))
                            break
                if len(neighbours) == 2:
                    value = light(preview.coat(atlas[p:p+4], mask[p:p+4], coat))
                    differences.append(abs(value-sum(neighbours)/2))
    assert differences, f'{name}: no stripe/fur pairs measured'
    mean = sum(differences)/len(differences)
    limit = .025 if coat['stripes'] is None else .35
    print(f'{name}: stripe/fur mean lightness difference {mean:.5f}, {len(differences)} pairs (limit {limit})')
    assert mean <= limit, f'{name}: stripe streaks exceed threshold'
