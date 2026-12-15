#!/usr/bin/env python3
"""Preview goldens and independent coat invariants; artifacts live in .lane."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import hashlib
import importlib.util
import json
import math
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
p.image.read = lru_cache(maxsize=16)(p.image.read)
OUT = ROOT/'.lane/coat-previews'
TOLERANCE = 2  # maximum absolute error in each 8-bit RGBA channel
EDGE_LIMIT = 12  # consecutive exposed blaze boundary pixels, in atlas pixels
POSES = ('sit', 'walk', 'nap', 'look_up', 'loaf')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def properties():
    w, h, atlas = p.image.read(ROOT/'src/cat-atlas.png')
    mw, mh, mask = p.image.read(ROOT/'src/cat-mask.png')
    require((w, h) == (mw, mh), 'mask dimensions differ from atlas')
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    cw, ch = layout['cell_px']
    calico = p.check.load(ROOT/'coats/calico.json')
    base = []
    longest = 0
    expected = bytearray()
    # Assemble the original orange cells independently of preview.render().
    for name in POSES:
        n = next(a['first'] for a in layout['animations'] if a['name'] == name)
        ox, oy = n % layout['columns'] * cw, n // layout['columns'] * ch
        blaze = set()
        for y in range(ch):
            for x in range(cw):
                q = ((oy+y)*w+ox+x)*4
                c, m = atlas[q:q+4], mask[q:q+4]
                require(p.coat(c, m, p.DEFAULT) == c, 'default: orange atlas bypass changed')
                if m[0] == 5 and c[3] >= 250:
                    blaze.add((x, y))
                # Near full form lightness, outside every patch: unpainted base fur.
                region = m[1] & 3
                if m[0] != 1 or m[1] >> 2 < 60 or c[3] < 250:
                    continue
                local = (m[2]/255, m[3]/255)
                if any(['head', 'body', 'legs', 'tail'].index(mark['region']) == region
                       and math.dist(local, mark['at']) < mark['size']*.5
                       for mark in calico['markings']):
                    continue
                base.append(p.coat(c, m, calico)[:3])
        require(blaze, f'tuxedo/{name}: no blaze pixels')
        # Boundary segments on each side, measured separately so unrelated edges
        # cannot join into a spurious long run.
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            edges = {(x, y) for x, y in blaze if (x+dx, y+dy) not in blaze}
            sx, sy = (0, 1) if dx else (1, 0)
            for x, y in edges:
                if (x-sx, y-sy) in edges:
                    continue
                length = 1
                while (x+length*sx, y+length*sy) in edges:
                    length += 1
                longest = max(longest, length)
                require(length <= EDGE_LIMIT,
                        f'tuxedo/{name}: straight blaze edge {length}px at ({x},{y}), limit {EDGE_LIMIT}px')
    require(base, 'calico: no unmarked base fur samples')
    mean = [sum(c[k] for c in base)/len(base) for k in range(3)]
    fur = [round(c*255) for c in p.rgb(calico['fur'])]
    require(max(abs(a-b) for a, b in zip(mean, fur)) <= 12,
            f'calico: base mean {mean} differs from fur {fur} (limit 12/channel)')
    dw, dh, default = p.image.read(OUT/'default.png')
    require((dw, dh) == (cw*5, ch), 'default: wrong preview size')
    for y in range(ch):
        for name in POSES:
            n = next(a['first'] for a in layout['animations'] if a['name'] == name)
            q = ((n//layout['columns']*ch+y)*w+n%layout['columns']*cw)*4
            expected.extend(atlas[q:q+cw*4])
    require(default == expected, 'default: preview differs from original orange atlas')
    print(f'properties: default exact; tuxedo longest edge {longest}px; calico base mean {mean}')


def render_preview(job):
    path, actual, amount = job
    p.render(p.check.load(path), actual, amount)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="replace reviewed golden references")
    args = parser.parse_args()
    require(hashlib.sha256((ROOT/'src/coat.wgsl').read_bytes()).hexdigest() == p.COAT_WGSL_SHA256,
            'coat.wgsl changed: review scripts/coat-preview.py, then update COAT_WGSL_SHA256')
    OUT.mkdir(parents=True, exist_ok=True)
    coats = [f for f in sorted((ROOT/'coats').glob('*.json')) if f.name != 'coat.schema.json']
    started = time.monotonic()
    previews = []
    jobs = []
    for path in coats:
        for suffix, amount in (('', .3), ('-chonk-0', 0), ('-chonk-1', 1)):
            name = path.stem + suffix
            actual = OUT/f'{name}.png'
            jobs.append((path, actual, amount))
            previews.append((name, actual))
    # Render each sheet once, including the default sheets reused by build.sh.
    # Bound parallelism so the extra endpoint renders add less than a minute.
    with ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        list(pool.map(render_preview, jobs))
    print(f"coat previews: {len(jobs)} sheets in {time.monotonic()-started:.1f}s")
    properties()  # Refresh never bypasses properties or shader review.
    failures = []
    for name, actual in previews:
        golden = ROOT/f'tests/golden/{name}.png'
        if args.refresh:
            golden.parent.mkdir(parents=True, exist_ok=True)
            golden.write_bytes(actual.read_bytes())
            print(f'{name}: golden refreshed')
            continue
        if not golden.exists():
            failures.append(f'{name}: missing golden {golden}')
            continue
        w, h, a = p.image.read(actual)
        gw, gh, g = p.image.read(golden)
        if (w, h) != (gw, gh):
            failures.append(f'{name}: golden dimensions {(gw, gh)} != {(w, h)}')
            continue
        diff = bytearray(len(a))
        worst = (0, 0)
        for q in range(0, len(a), 4):
            error = max(abs(a[q+k]-g[q+k]) for k in range(4))
            if error > worst[0]:
                worst = (error, q//4)
            diff[q:q+4] = bytes((min(255, error*8), 0, 0, 255))
        if worst[0] > TOLERANCE:
            dest = OUT/f'{name}-diff.png'
            p.image.write(dest, w, h, diff)
            x, y = worst[1] % w, worst[1] // w
            failures.append(f'{name}: max error {worst[0]} > {TOLERANCE}; worst region {POSES[x//(w//5)]} at ({x},{y}); diff {dest}')
        else:
            print(f'{name}: golden matches (max error {worst[0]})')
    require(not failures, '\n'.join(failures))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, AssertionError) as exc:
        raise SystemExit(str(exc))
