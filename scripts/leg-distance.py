#!/usr/bin/env python3
"""Store full, unoccluded leg SDFs in the unused high nibble of mask part."""
import sys
sys.dont_write_bytecode = True
import importlib.util
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
art=load('art',ROOT/'art/make_cat.py'); image=load('image',ROOT/'scripts/coat-image.py')
scratch=ROOT/'.lane/leg-distance'; scratch.mkdir(parents=True,exist_ok=True)
w,h,mask=image.read(ROOT/'src/cat-mask.png'); cw,ch=art.LAYOUT['cell_px']
original_path,original_paw=art.leg_path,art.paw
parts=[]
def leg_path(svg,d,*args,**kwargs):
 parts.append(f'<g transform="translate(0 {svg.dy})"><path d="{d}" fill="white"/></g>')
 return original_path(svg,d,*args,**kwargs)
def paw(svg,*args,**kwargs):
 shadow=art.Svg(); shadow.dy=svg.dy
 original_paw(shadow,*args,**kwargs)
 root=ET.fromstring('<g>'+''.join(shadow.body)+'</g>')
 for el in root.iter():
  if el.get('fill'):
   el.set('fill','white'); el.set('stroke','none')
  elif el.tag.endswith('path'): el.set('stroke','none')
 parts.append(ET.tostring(root,encoding='unicode'))
 return original_paw(svg,*args,**kwargs)
art.leg_path=leg_path; art.paw=paw
for n,(name,i) in enumerate(art.frame_list()):
 parts.clear(); svg=art.Svg(); art.DRAW[name](svg,i)
 svg.body[:]=parts; scale,pivot=art.SIZE[name]
 path=scratch/'legs.svg'; path.write_text(svg.text(scale,pivot))
 raw=subprocess.check_output(['magick','-background','black',str(path),'-alpha','remove','-colorspace','gray','-threshold','50%','-depth','8','gray:-'])
 # Exact local Euclidean distance to the opposite side, with half-pixel boundary.
 offsets=sorted((dx*dx+dy*dy,dx,dy) for dy in range(-4,5) for dx in range(-4,5) if dx or dy)
 field=bytearray([15])*(cw*ch)
 active=[(x,y) for y in range(ch) for x in range(cw) if raw[y*cw+x]]
 if active:
  x0=max(0,min(x for x,y in active)-4); x1=min(cw,max(x for x,y in active)+5)
  y0=max(0,min(y for x,y in active)-4); y1=min(ch,max(y for x,y in active)+5)
  for y in range(y0,y1):
   for x in range(x0,x1):
    inside=bool(raw[y*cw+x]); distance=4
    for d,dx,dy in offsets:
     xx,yy=x+dx,y+dy
     other=0<=xx<cw and 0<=yy<ch and bool(raw[yy*cw+xx])
     if other!=inside: distance=d**.5-.5; break
    field[y*cw+x]=max(0,min(15,round(7.5+(-distance if inside else distance)*2)))
 for y in range(ch):
  for x in range(cw):
   p=((n//art.LAYOUT['columns']*ch+y)*w+n%art.LAYOUT['columns']*cw+x)*4
   mask[p]=(mask[p]&15)|(field[y*cw+x]<<4)
 print('leg distance',n,name,flush=True)
image.write(ROOT/'src/cat-mask.png',w,h,mask)
