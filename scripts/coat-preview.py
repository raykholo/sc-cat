#!/usr/bin/env python3
"""CPU mirror of coat() in src/coat.wgsl; render five representative cells."""
import importlib.util, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
image=module('image',ROOT/'scripts/coat-image.py'); check=module('check',ROOT/'scripts/check-coat.py')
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
 if file.get('breed')=='lion' and region==0 and part<=5:
  if local[0]>.62 or local[1]<.24 or local[1]>.78: target=rgb(file['tail_tip'])
 if file.get('breed')=='tiger' and part in (1,2,7):
  if abs((local[0]*5+local[1]**2*.65)%1-.5)<.16: target=rgb(file['stripes'])
 weights=[.2126,.7152,.0722]; shade=sum(a/255*b for a,b in zip(c,weights))/max(sum(a*b for a,b in zip(base,weights)),.001)
 if file['stripes'] is None and (part<=5 or part==7):
  return bytes([round(a*(encoded >> 2)/63*255) for a in target]+[c[3]])
 return bytes([round(max(.008,min(.98,(a*.88+.025)*shade))*255) for a in target]+[c[3]])
def chonk_source(x,y,cw,ch,mask_at,amount=.3,size=1):
 if amount==0 and size==0: amount=.3
 amount=max(0,min(1,amount))
 if amount==.3: return x,y
 original=mask_at(x,y)
 if original[0] and original[1]&3!=1: return x,y
 best=100; body=None
 for j in (-1,0,1):
  for i in (-1,0,1):
   m=mask_at(round(x+i*.035*cw),round(y+j*.035*ch))
   distance=(i*.035)**2+(j*.035)**2
   if 1<=m[0]<=3 and m[1]&3==1 and distance<best: best=distance; body=m
 if body is None: return x,y
 u,v=body[2]/255,body[3]/255
 sx=round(x-(amount-.3)*(.5-u)*.10*cw)
 sy=round(y-(amount-.3)*v*v*.055*ch)
 m=mask_at(sx,sy)
 if m[0] and m[1]&3!=1: return x,y
 return sx,sy

def breed_source(x,y,cw,ch,mask_at,breed):
 if breed not in ('persian','scottish-fold','lion'): return x,y
 original=mask_at(x,y); near=original; offset=(0,0); best=100
 for j in (-1,0,1):
  for i in (-1,0,1):
   dx,dy=i*.024,j*.036
   m=mask_at(round(x+dx*cw),round(y+dy*ch))
   if 0<m[0]<=8 and dx*dx+dy*dy<best:
    near=m; offset=(dx,dy); best=dx*dx+dy*dy
 if best==100: return x,y
 region=near[1]&3; u,v=near[2]/255,near[3]/255
 if breed=='scottish-fold':
  if region==0 and v<.38: return round(x-.012*cw),round(y-(.38-v)*.12*ch)
  return x,y
 if breed=='lion':
  gx,gy=(.14,.15) if region==0 else ((.055,.13) if region==3 and u>.78 else (0,0))
  return round(x-(.5-u)*gx*cw),round(y-(v-.5)*gy*ch)
 if region==2: return x,y
 gx,gy={0:(.030,.032),3:(.018,.055)}.get(region,(.018,.024))
 sx=x-(.5-u)*gx*cw
 sy=y-(v-.5)*gy*ch
 if region==0 and v>.55 and u<.5: sx-=(.5-u)*.025*cw
 return round(sx),round(sy)

def frame(file,n,w,atlas,mask,layout,amount=.3,size=1):
 cw,ch=layout['cell_px']; ox=n%layout['columns']*cw; oy=n//layout['columns']*ch
 def at(data,x,y):
  if not (0<=x<cw and 0<=y<ch): return bytes(4)
  p=((oy+y)*w+ox+x)*4
  return data[p:p+4]
 result=bytearray(cw*ch*4)
 for y in range(ch):
  for x in range(cw):
   bx,by=breed_source(x,y,cw,ch,lambda a,b:at(mask,a,b),file.get("breed","house") if not (amount==0 and size==0) else "house")
   sx,sy=chonk_source(bx,by,cw,ch,lambda a,b:at(mask,a,b),amount,size)
   p=(y*cw+x)*4
   result[p:p+4]=coat(at(atlas,sx,sy),at(mask,sx,sy),file)
 return result

def render(file,out,amount=.3):
 w,h,atlas=image.read(ROOT/'src/cat-atlas.png'); mw,mh,mask=image.read(ROOT/'src/cat-mask.png'); assert (mw,mh)==(w,h)
 layout=json.loads((ROOT/'art/atlas-layout.json').read_text()); cw,ch=layout['cell_px']; sheet=bytearray(cw*5*ch*4)
 for col,name in enumerate(['sit','walk','nap','look_up','loaf']):
  n=next(a['first'] for a in layout['animations'] if a['name']==name)
  pixels=frame(file,n,w,atlas,mask,layout,amount)
  for y in range(ch):
   dest=(y*cw*5+col*cw)*4
   sheet[dest:dest+cw*4]=pixels[y*cw*4:(y+1)*cw*4]
 image.write(out,cw*5,ch,sheet)
 if file==DEFAULT: print('default coat: identical to the atlas, 5 cells')
if __name__=='__main__':
 try: render(check.load(sys.argv[1]),sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else .3)
 except (ValueError,OSError) as e: sys.exit(str(e).replace('\n',' '))
