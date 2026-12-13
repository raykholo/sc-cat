#!/usr/bin/env python3
"""CPU preview recordings; GPU harness validation remains a host check."""
import importlib.util
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('preview',ROOT/'scripts/coat-preview.py')
p=importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
layout=json.loads((ROOT/'art/atlas-layout.json').read_text())
w,h,atlas=p.image.read(ROOT/'src/cat-atlas.png')
_,_,mask=p.image.read(ROOT/'src/cat-mask.png')
cw,ch=layout['cell_px']
animations={a['name']:a for a in layout['animations']}
# Identity compares against direct atlas reads, independently of the warp.
count=0
for n in range(sum(a['frames'] for a in layout['animations'])):
 actual=p.frame(p.DEFAULT,n,w,atlas,mask,layout,.3)
 old=p.frame(p.DEFAULT,n,w,atlas,mask,layout,0,0)
 expected=b''.join(atlas[((n//layout['columns']*ch+y)*w+n%layout['columns']*cw)*4:((n//layout['columns']*ch+y)*w+n%layout['columns']*cw+cw)*4] for y in range(ch))
 assert actual==expected and old==expected, f'identity changed in cell {n}'
 count+=cw*ch
print(f'chonk identity: {count} pixels, 0 differing (0.3 and old host, all cells)',flush=True)
scratch=ROOT/'.lane/chonk'; scratch.mkdir(parents=True,exist_ok=True)
stills=[]
for name,amount in [('lean',0),('default',.3),('max',1)]:
 frames=[]; durations=[]
 for pose in ('walk','sit','loaf','groom','stretch','nap','pounce'):
  a=animations[pose]
  for i in range(a['frames']):
   raw=p.frame(p.DEFAULT,a['first']+i,w,atlas,mask,layout,amount)
   path=scratch/f'{name}-{pose}-{i}.png'
   p.image.write(path,cw,ch,raw)
   frames.extend(['-delay',str(round(100/a['fps'])),str(path)])
 subprocess.run(['magick',*frames,'-background','#eef1f4','-alpha','remove','-loop','0',str(ROOT/f'media/chonk-{name}.gif')],check=True)
 stills.append(str(scratch/f'{name}-walk-0.png'))
subprocess.run(['magick',*stills,'+append',str(ROOT/'docs/img/chonk.png')],check=True)

# Retain the owner-supplied baseline for reproducible before/after reviews.
before = ROOT/'media/review/chonk-before.png'
if not before.exists():
 before.parent.mkdir(parents=True,exist_ok=True)
 before.write_bytes(subprocess.check_output(['git','show','26ec87f:docs/img/chonk.png'],cwd=ROOT))
if before.exists():
 (ROOT/'media/review').mkdir(parents=True,exist_ok=True)
 subprocess.run(['magick',str(before),str(ROOT/'docs/img/chonk.png'),'-append','-background','#eef1f4','-alpha','remove',str(ROOT/'media/review/chonk-before-after.png')],check=True)

# Match the supplied 3x crop: max walk frame in the lower (after) row.
subprocess.run(['magick',str(ROOT/'media/review/chonk-before-after.png'),'-resize','300%','-crop','735x417+1560+570','+repage',str(ROOT/'media/review/max-legs-after.png')],check=True)
for breed in ('house','persian','scottish-fold'):
 coat = p.DEFAULT if breed=='house' else p.check.load(ROOT/f'coats/{breed}.json')
 for pose in ('walk','sit','loaf'):
  raw=p.frame(coat,animations[pose]['first'],w,atlas,mask,layout,1)
  p.image.write(ROOT/f'media/review/{breed}-max-{pose}.png',cw,ch,raw)
