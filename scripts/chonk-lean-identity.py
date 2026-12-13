#!/usr/bin/env python3
"""Compare lean renders with the parent implementation, independently of SDF data."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
scratch=ROOT/'.lane'; scratch.mkdir(exist_ok=True)
before=scratch/'coat-preview-before.py'
before.write_bytes(subprocess.check_output(['git','show','9963a06:scripts/coat-preview.py']))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
old=load('before',before); new=load('after',ROOT/'scripts/coat-preview.py')
w,_,atlas=new.image.read(ROOT/'src/cat-atlas.png'); _,_,mask=new.image.read(ROOT/'src/cat-mask.png')
plain=bytearray(mask)
for i in range(0,len(plain),4): plain[i]&=15
layout=json.loads((ROOT/'art/atlas-layout.json').read_text())
count=0
for breed in ('house','persian','scottish-fold'):
 coat=new.DEFAULT if breed=='house' else new.check.load(ROOT/f'coats/{breed}.json')
 for pose in ('walk','sit','loaf'):
  n=next(a['first'] for a in layout['animations'] if a['name']==pose)
  a=old.frame(coat,n,w,atlas,plain,layout,0)
  b=new.frame(coat,n,w,atlas,mask,layout,0)
  assert a==b,f'lean changed: {breed}/{pose}'
  count+=len(a)//4
print(f'lean identity: {count} pixels, 0 differing (3 breeds, walk/sit/loaf)')
