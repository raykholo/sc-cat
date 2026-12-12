#!/usr/bin/env python3
"""Reproducible CPU breed previews; host CI still checks GPU rendering."""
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
scratch = ROOT/'.lane/breeds'
scratch.mkdir(parents=True, exist_ok=True)
for breed in ('persian', 'scottish-fold', 'lion', 'tiger'):
    coat = p.check.load(ROOT/f'coats/{breed}.json')
    p.render(coat, ROOT/f'docs/img/{breed}.png')
    frames = []
    # Show every chonk extreme in the same walk/sit/loaf sequence.
    for amount in (0, .3, 1):
        for pose in ('walk', 'sit', 'loaf'):
            a = animations[pose]
            for i in range(a['frames']):
                pixels = p.frame(coat, a['first']+i, w, atlas, mask, layout, amount)
                path = scratch/f'{breed}-{amount}-{pose}-{i}.png'
                p.image.write(path, cw, ch, pixels)
                frames.extend(['-delay', str(round(100/a['fps'])), str(path)])
    subprocess.run(['magick', *frames, '-background', '#eef1f4',
                    '-alpha', 'remove', '-resize', '160%' if breed in ('lion','tiger') else '100%', '-loop', '0',
                    str(ROOT/f"media/{'bigcat' if breed in ('lion','tiger') else 'breed'}-{breed}.gif")], check=True)
    print(f'{breed}: still and animated chonk 0/0.3/1 previews', flush=True)
