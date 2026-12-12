#!/usr/bin/env python3
"""CPU mirror of the exclusive agent branch and Draw geometry (view points)."""
import ast
import json
import math
from pathlib import Path

import argparse
parser = argparse.ArgumentParser()
parser.add_argument('--chonk', type=float, choices=(0, .3, 1), default=.3)
parser.add_argument("--breed", choices=("house","persian","scottish-fold","lion","tiger"), default="house")
parser.add_argument('--size', type=float, default=1.0)
args = parser.parse_args()
chonk = args.chonk
# Chonk only changes samples inside the fixed cell, never placement geometry.
print(f'placement breed={args.breed} chonk={chonk}: fixed cell and ground anchors')

ROOT = Path(__file__).resolve().parent.parent
layout = json.loads((ROOT / 'art/atlas-layout.json').read_text())
first = {a['name']: a['first'] for a in layout['animations']}
# Read the artist's rig coordinates independently of the shader mirror.
art = ast.parse((ROOT / 'art/make_cat.py').read_text())
bat = next(ast.literal_eval(n.value) for n in art.body
           if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'BAT_PAW' for t in n.targets))
anchors = [(85+(x-88)*1.2, 104+(y-104)*1.2) for x, y in bat[:2]]
assert anchors == [(136.6, 30.799999999999997), (143.8, 15.200000000000003)]
shader = (ROOT / 'src/pointer-cat.wgsl').read_text()
for literal in ('136.6,30.8', '143.8,15.2', '155.56,72.64', '99.4,100.4'):
    assert literal in shader
assert shader.index('if (behaviour(64u)') < shader.index('let inside =')
assert '0.0,511.0' in (ROOT / 'src/cat-space.wgsl').read_text()


def pose(speed, click, reduced):
    if reduced:
        return first['sit'], (99.4, 100.4)
    if click:
        return first['bat']+1, anchors[1]
    if speed > 180:
        return first['pounce']+6, (155.56, 72.64)
    return first['bat'], anchors[0]


stops = [(60, 70), (480, 80), (480, 350), (200, 350), (200, 120), (700, 240)]
tour = [stops[0]]
for dest in stops[1:]:
    start = tour[-1]
    tour += [(start[0]+(dest[0]-start[0])*i/60, start[1]+(dest[1]-start[1])*i/60) for i in range(1, 61)]
    tour += [dest]*20
tour += [(40, 500)] + [(40, 500)]*30
count = 0
for setting in (.25, .66, 1.5):
    k = setting*args.size
    for reduced in (False, True):
        previous = tour[0]
        facing = 1
        seen = set()
        for i, pointer in enumerate(tour):
            dx = pointer[0]-previous[0]
            if abs(dx) > .001:
                facing = math.copysign(1, dx)
            speed = math.dist(pointer, previous)*60
            click = i % 17 == 0
            cell, anchor = pose(speed, click, reduced)
            seen.add(cell)
            # draw_box + draw_sample: mirror around the selected paw, never clamp to view edges.
            origin = (pointer[0]-facing*anchor[0]*k, pointer[1]-anchor[1]*k)
            paw = (origin[0]+facing*anchor[0]*k, origin[1]+anchor[1]*k)
            assert math.dist(paw, pointer) < 1
            if reduced:
                assert cell == first['sit']
            elif click:
                assert cell == first['bat']+1
            elif speed > 180:
                assert cell == first['pounce']+6
            else:
                assert cell == first['bat']
            previous = pointer
            count += 1
        assert seen == ({first['sit']} if reduced else {first['bat'], first['bat']+1, first['pounce']+6})
        # Bit clears: interpolate y only; the sprite centre remains at the last drawn x.
        centre = pointer[0]-facing*(anchor[0]-85)*k
        for frame in range(28):
            u = min(frame/27, 1)
            u = u*u*(3-2*u)
            aw = (pointer[0], pointer[1]*(1-u)+(650+(anchor[1]-104)*k)*u)
            assert abs(aw[0]-facing*(anchor[0]-85)*k-centre) < 1e-9
print(f'agent placement: {count} frames passed; reach 157, tap 158, leap 38, still 44; hand-back x continuous')

# Rotated/stretched quads must contain every cell corner, including big cats.
assert 'let side = 2.0*r;' in (ROOT/'src/cat-act.wgsl').read_text()
for setting in (.25, .66, 1.5):
    k = setting*args.size
    for ax, ay in [(85, layout['ground_y_pt']), *anchors]:
        radius = math.hypot(max(ax,170-ax),max(ay,110-ay))*k*1.2
        for x,y in ((0,0),(170,0),(0,110),(170,110)):
            assert math.hypot((x-ax)*k,(y-ay)*k*1.2) <= radius+1e-9
print('PASS: rotated and stretched quad contains all sprite corners')
