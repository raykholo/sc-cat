#!/usr/bin/env python3
"""Reproduce the lean sit and Persian walk outline review sheets."""
import importlib.util
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
_, _, mask = p.image.read(ROOT/'src/cat-mask.png')
cw, ch = layout['cell_px']
animations = {a['name']: a for a in layout['animations']}
scratch = ROOT/'.lane/outline-review'
scratch.mkdir(parents=True, exist_ok=True)
for pose, coats, amounts, scale, output in (
    ('sit', ('default', 'tuxedo', 'calico'), (0, 0, 0), 400, 'lean-sit-after.png'),
    ('walk', ('persian', 'persian'), (.3, 1), 300, 'persian-walk-after.png'),
):
    paths = []
    for i, (name, amount) in enumerate(zip(coats, amounts)):
        coat = p.DEFAULT if name == 'default' else p.check.load(ROOT/f'coats/{name}.json')
        # Render every requested lean pose, including every animation frame.
        if pose == 'sit':
            for check in ('sit', 'loaf', 'groom'):
                a = animations[check]
                for n in range(a['first'], a['first']+a['frames']):
                    raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                    p.image.write(scratch/f'{name}-{check}-{n}.png', cw, ch, raw)
        if pose == 'walk' and i == 0:
            for amount_check in (0, .3, 1):
                for check in ('walk', 'run', 'look_up'):
                    a = animations[check]
                    for n in range(a['first'], a['first']+a['frames']):
                        raw = p.frame(coat, n, w, atlas, mask, layout, amount_check)
                        p.image.write(scratch/f'persian-{amount_check}-{check}-{n}.png', cw, ch, raw)
        path = scratch/f'{pose}-{i}.png'
        p.image.write(path, cw, ch, p.frame(coat, animations[pose]['first'], w, atlas, mask, layout, amount))
        paths.append(str(path))
    subprocess.run(['magick', *paths, '+append', '-background', '#eef1f4',
                    '-alpha', 'remove', '-filter', 'point', '-resize', f'{scale}%',
                    str(ROOT/'media/review'/output)], check=True)
