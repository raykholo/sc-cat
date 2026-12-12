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

# Baseline is the last breed implementation, pinned for reproducible review.
# Each sheet has the original five poses on the left and the revised poses on the right.
review = ROOT/'media/review'
review.mkdir(parents=True, exist_ok=True)
for breed in ('persian', 'scottish-fold', 'lion', 'tiger'):
    before = scratch/f'{breed}-before.png'
    before.write_bytes(subprocess.check_output(
        ['git', 'show', f'{"26ec87f" if breed in ("lion","persian") else "e7da735"}:docs/img/{breed}.png'], cwd=ROOT))
    subprocess.run(['magick', str(before), str(ROOT/f'docs/img/{breed}.png'),
                    '+append', '-background', '#eef1f4', '-alpha', 'remove',
                    str(review/f'{breed}-before-after.png')], check=True)

# Owner review: rows are breed/chonk; columns are sit, walk, loaf, pounce.
from PIL import Image, ImageDraw
sheet = Image.new('RGB', (cw*2*4, (ch*2+28)*6), '#eef1f4')
draw = ImageDraw.Draw(sheet)
for row, (breed, amount) in enumerate((b,c) for b in ('lion','tiger') for c in (0,.3,1)):
    coat = p.check.load(ROOT/f'coats/{breed}.json')
    top = row*(ch*2+28)
    for col, pose in enumerate(('sit','walk','loaf','pounce')):
        pixels = p.frame(coat, animations[pose]['first'], w, atlas, mask, layout, amount)
        frame = Image.frombytes('RGBA',(cw,ch),bytes(pixels)).resize((cw*2,ch*2),Image.Resampling.NEAREST)
        sheet.paste(frame,(col*cw*2,top+28),frame)
        draw.text((col*cw*2+8,top+6),f'{breed} chonk {amount}: {pose}',fill='#35251c')
sheet.save(review/'bigcats-frames.png')
