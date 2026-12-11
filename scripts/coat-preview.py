#!/usr/bin/env python3
"""CPU mirror of coat() in src/coat.wgsl; render five representative cells."""
import importlib.util, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
image=module('image',ROOT/'scripts/coat-image.py'); check=module('check',ROOT/'scripts/check-coat.py')
# Update only after reviewing the CPU mirror against the shader.
COAT_WGSL_SHA256 = 'e9b9329b1251534fa6b7323bbf14c2ae5139cf93beac9b2ad3c4234502dfbbc4'
DEFAULT=check.load(ROOT/'coats/default.json')
KEYS=['fur','stripes','belly','paws','blaze','eyes','tail_tip','ear_inner']
def rgb(s): return [int(s[i:i+2],16)/255 for i in (1,3,5)]
def coat(c,m,file):
 if all(file[k]==DEFAULT[k] for k in DEFAULT if k!='name'): return c
 part,encoded,u,v=m
 region=encoded & 3
 if part==0 or part>8: return c
 local=[u/255,v/255]; key=KEYS[part-1]; target=rgb(file[key] or file['fur'])
 base=rgb(DEFAULT[key] or DEFAULT['fur'])
 if region==3 and local[0]>.85 and file['tail_tip']: target=rgb(file['tail_tip'])
 if part<=5 or part==7:
  for mark in file['markings']:
   if ['head','body','legs','tail'].index(mark['region'])!=region: continue
   d=abs(local[0]-mark['at'][0]) if mark['shape']=='band' else math.dist(local,mark['at'])
   t=max(0,min(1,(d-mark['size']*.4)/(mark['size']*.1))); weight=1-t*t*(3-2*t)
   target=[a*(1-weight)+b*weight for a,b in zip(target,rgb(mark['colour']))]
 weights=[.2126,.7152,.0722]; shade=sum(a/255*b for a,b in zip(c,weights))/max(sum(a*b for a,b in zip(base,weights)),.001)
 if file['stripes'] is None and (part<=5 or part==7):
  return bytes([round(a*(encoded >> 2)/63*255) for a in target]+[c[3]])
 return bytes([round(max(.008,min(.98,(a*.88+.025)*shade))*255) for a in target]+[c[3]])
def render(file,out):
 w,h,atlas=image.read(ROOT/'src/cat-atlas.png'); mw,mh,mask=image.read(ROOT/'src/cat-mask.png'); assert (mw,mh)==(w,h)
 layout=json.loads((ROOT/'art/atlas-layout.json').read_text()); cw,ch=layout['cell_px']; sheet=bytearray(cw*5*ch*4)
 for col,name in enumerate(['sit','walk','nap','look_up','loaf']):
  n=next(a['first'] for a in layout['animations'] if a['name']==name)
  for y in range(ch):
   for x in range(cw):
    p=(((n//layout['columns'])*ch+y)*w+(n%layout['columns'])*cw+x)*4
    c=atlas[p:p+4]; result=coat(c,mask[p:p+4],file)
    if file==DEFAULT: assert result==c, 'default coat changed an atlas pixel'
    dest=(y*cw*5+col*cw+x)*4; sheet[dest:dest+4]=result
 image.write(out,cw*5,ch,sheet)
 if file==DEFAULT: print('default coat: identical to the atlas, 5 cells')
if __name__=='__main__':
 try: render(check.load(sys.argv[1]),sys.argv[2])
 except (ValueError,OSError) as e: sys.exit(str(e).replace('\n',' '))
