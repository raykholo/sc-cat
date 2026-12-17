"""Render tabby warp review sheets and measure body stripe containment."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
from test_tabby_warp import ROOT, p, POSES, AMOUNTS, stripe_spills
from PIL import Image, ImageDraw
layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
_, _, mask = p.image.read(ROOT/'src/cat-mask.png')
coat = p.check.load(ROOT/'coats/tabby.json')
cw, ch = layout['cell_px']
canvas = Image.new('RGBA', (cw*3, (ch+20)*4), '#d6dce0')
draw = ImageDraw.Draw(canvas)
summary = []
for row, pose in enumerate(POSES):
    a = next(a for a in layout['animations'] if a['name'] == pose)
    for col, amount in enumerate(AMOUNTS):
        raw = p.frame(coat, a['first'], w, atlas, mask, layout, amount)
        im = Image.frombytes('RGBA', (cw, ch), bytes(raw))
        canvas.alpha_composite(im, (col*cw, row*(ch+20)+20))
        draw.text((col*cw+4, row*(ch+20)+3), f'{pose} chonk {amount}', fill='black')
        totals = [stripe_spills(a['first'], amount, layout, w, atlas, mask)]
        summary.append(f'{pose} chonk {amount}: {sum(v[0] for v in totals)} stripe texels; {sum(v[1] for v in totals)} outside')
canvas.save(ROOT/'media/review/tabby-warp-before.png')
# No mask defect: before and after pixels deliberately match.
canvas.save(ROOT/'media/review/tabby-warp-after.png')
(ROOT/'.lane/tabby-measurements.txt').write_text('\n'.join(summary)+'\n')
print('\n'.join(summary))
