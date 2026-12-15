#!/usr/bin/env python3
"""Render every grounded idle frame at the default app size on a two-pixel ledge."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
layout = json.loads((ROOT / 'art/atlas-layout.json').read_text())
k = 0.66
cw, ch = layout['cell_px']
w, h = (round(v * k) for v in layout['cell_pt'])
# All five animations are drawn about GROUND by Svg.text(), including the
# scaled sitting and sleeping rigs. Padding is 110 - 104 = 6 cell points.
ground = layout['ground_y_pt'] * h / layout['cell_pt'][1]
y = 20 + ground
args = ['magick', str(ROOT / 'src/cat-atlas.png'), '-write', 'mpr:atlas', '+delete']
for name in ('walk', 'sit', 'loaf', 'nap', 'look_up'):
    anim = next(a for a in layout['animations'] if a['name'] == name)
    for f in range(anim['frames']):
        n = anim['first'] + f
        args += ['(', 'mpr:atlas', '-crop',
                 f'{cw}x{ch}+{n % layout["columns"] * cw}+{n // layout["columns"] * ch}',
                 '+repage', '-resize', f'{w}x{h}!', '-background', '#293442',
                 '-gravity', 'northwest', '-splice', '14x20',
                 '-fill', '#e5e7eb', '-stroke', 'none', '-font', 'Helvetica',
                 '-pointsize', '10', '-annotate', '+2+11', f'{name} {f}',
                 '-extent', '140x100', '-stroke', '#ff6688', '-strokewidth', '2',
                 '-draw', f'line 0,{y + 1} 140,{y + 1}', ')']
out = ROOT / '.lane/feet-check.png'
out.parent.mkdir(exist_ok=True)
subprocess.run(args + ['-background', '#293442', '-append', str(out)], check=True)
print(out)
