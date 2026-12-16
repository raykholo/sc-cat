#!/usr/bin/env python3
"""Review every mask-derived tail root, with nearest-neighbour enlargement.

Rows are frames; columns are default, tuxedo, Persian at chonk 0 then 0.6.
Crops include the shared outline and any forward tail/belly overlap.
"""
import importlib.util
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from tail_root import contacts, join_pixels
spec = importlib.util.spec_from_file_location('outline', ROOT/'tests/test_outline.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
p = p.p
layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
_, _, mask = p.image.read(ROOT/'src/cat-mask.png')
width, height = layout['cell_px']
out = ROOT/'media/review/tail-root'
out.mkdir(parents=True, exist_ok=True)
names = ('default', 'tuxedo', 'persian')
coats = {name: p.check.load(ROOT/f'coats/{name}.json') for name in names}
for animation in layout['animations']:
    rows = []
    for n in range(animation['first'], animation['first']+animation['frames']):
        joins = contacts(mask, w, layout, n, atlas, root_only=False)
        if not joins:
            continue
        row = Image.new('RGB', (6*160, 140), '#808080')
        draw = ImageDraw.Draw(row)
        for column, (amount, name) in enumerate((a, c) for a in (0, .6) for c in names):
            points = join_pixels(p, joins, width, height, amount, p.body_bounds[n])
            x0, x1 = min(x for x,y in points), max(x for x,y in points)
            y0, y1 = min(y for x,y in points), max(y for x,y in points)
            # Include the whole contact and eight texels of surrounding outline.
            box = (max(0,x0-8), max(0,y0-8), min(width,x1+9), min(height,y1+9))
            raw = p.frame(coats[name], n, w, atlas, mask, layout, amount)
            image = Image.frombytes('RGBA', (width,height), bytes(raw)).crop(box)
            image.thumbnail((76,56), Image.Resampling.NEAREST)
            image = image.resize((image.width*2,image.height*2), Image.Resampling.NEAREST)
            row.paste(image, (column*160, 24), image)
            draw.text((column*160+2,2), f'{n} {name} {amount}', fill='white')
            print(f'{animation["name"]} {n} {name} {amount}: {len(joins)} contacts, crop {box}', flush=True)
        rows.append(row)
    if rows:
        sheet = Image.new('RGB', (960,140*len(rows)))
        for i,row in enumerate(rows):
            sheet.paste(row,(0,i*140))
        sheet.save(out/f'{animation["name"]}.png')
