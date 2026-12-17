#!/usr/bin/env python3
"""Measure food and attention poses and render review crops.

Run from the repository: python3 scripts/food-outline-review.py before|after.
The sheets show one representative frame per pose at chonk 0, 0.6, and 1;
the JSON measurements include every frame.
"""
import importlib.util,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]; s=importlib.util.spec_from_file_location('outline',root/'tests/test_outline.py'); t=importlib.util.module_from_spec(s); s.loader.exec_module(t)
poses=('eat','happy','lookup','treat','bowl','bat','watch','flick','peer','duck','tail_up','peek')
(root/'media/review').mkdir(parents=True,exist_ok=True)
found={name:[{'key':list(k),'pieces':v} for k,v in sorted(t.warp_pieces(name,poses,(0,.6,1)).items())] for name in ('default','persian')}
(root/'media/review'/f'treat-bowl-{sys.argv[1]}.json').write_text(json.dumps(found,indent=2))
print(json.dumps(found,indent=2))
# Contact sheets use exact full-cell crops so fixed props and detached ink remain visible.
from PIL import Image,ImageDraw
layout=json.loads((root/'art/atlas-layout.json').read_text()); w,_,atlas=t.p.image.read(root/'src/cat-atlas.png'); _,_,mask=t.p.image.read(root/'src/cat-mask.png'); cw,ch=layout['cell_px']
out=root/'media/review'; out.mkdir(parents=True,exist_ok=True)
for name in found:
 coat=t.p.check.load(root/f'coats/{name}.json')
 sheet=Image.new('RGBA',(cw*3,(ch+20)*len(poses)), '#eeeeee'); draw=ImageDraw.Draw(sheet)
 for row,pose in enumerate(poses):
  anim=next(a for a in layout['animations'] if a['name']==pose)
  n=next((r['key'][1] for r in found[name] if r['key'][0]==pose),anim['first'])
  for col,amount in enumerate((0,.6,1)):
   raw=t.p.frame(coat,n,w,atlas,mask,layout,amount)
   sheet.alpha_composite(Image.frombytes('RGBA',(cw,ch),bytes(raw)),(col*cw,row*(ch+20)+20))
   draw.text((col*cw,row*(ch+20)),f'{pose} {n} {amount}',fill='black')
 sheet.convert('RGB').save(out/f'treat-bowl-{name}-{sys.argv[1]}.png')
