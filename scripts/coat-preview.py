#!/usr/bin/env python3
"""CPU mirror of coat() in src/coat.wgsl; render five representative cells."""
import importlib.util, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
image=module('image',ROOT/'scripts/coat-image.py'); check=module('check',ROOT/'scripts/check-coat.py')
# Update only after reviewing the CPU mirror against the shader.
COAT_WGSL_SHA256 = '8d126a094e3abd9870f30bf95d05d67fc6dfdfc8f28a1e17aecf6c9daadb89df'
DEFAULT=check.load(ROOT/'coats/default.json')
body_bounds=json.loads((ROOT/'src/chonk-bounds.json').read_text())
head_bounds=json.loads((ROOT/'src/head-bounds.json').read_text())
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
 def smooth(a,b,x):
  t=max(0,min(1,(x-a)/(b-a))); return t*t*(3-2*t)
 weights=[.2126,.7152,.0722]; shade=sum(a/255*b for a,b in zip(c,weights))/max(sum(a*b for a,b in zip(base,weights)),.001)
 if file['stripes'] is None and (part<=5 or part==7):
  return bytes([round(a*(encoded >> 2)/63*255) for a in target]+[c[3]])
 return bytes([round(max(.008,min(.98,(a*.88+.025)*shade))*255) for a in target]+[c[3]])
def chonk_source(x,y,cw,ch,mask_at,amount=.3,size=1,bounds=(0,0,0,0)):
 if amount==0 and size==0: amount=.3
 amount=max(0,min(1,amount))
 if amount==.3: return x,y
 strength=(amount-.3)/(.7 if amount>.3 else .3)
 x0,y0,x1,y1=bounds
 y1=min(y1,155)
 if x1<=x0: return x,y
 center=(x0+x1)*.5
 sx=(x-center)/(1+strength*.20*math.sin(x/cw*math.pi))+center
 u=max(0,min(1,(sx-x0)/(x1-x0)))
 arc=math.sin(u*math.pi)**2
 sag=max(strength,0)*min(19,max(0,156-4-y1))
 bottom=y1+sag*arc
 sy=y0+(y-y0)*(y1-y0)/max(1,bottom-y0) if y<bottom else y1+(y-bottom)*(156-y1)/max(1,156-bottom)
 return sx,sy

def art_region(x,y,mask_at):
 m=mask_at(x,y)
 if m[0]: return m[1]&3
 cache=getattr(mask_at,"regions",None)
 key=(round(x),round(y))
 if cache is not None and key in cache: return cache[key]
 region=4; best=17
 for j in range(-4,5):
  for i in range(-4,5):
   q=mask_at(x+i,y+j); d=i*i+j*j
   if q[0] and d<best: best=d; region=q[1]&3
 if cache is not None: cache[key]=region
 return region

def leg_art(x,y,mask_at,atlas_at):
 return art_region(x,y,mask_at)==2

def body_source(x,y,cw,ch,mask_at,atlas_at,amount,size,bounds):
 cache=getattr(mask_at,"body",None)
 key=(x,y)
 if cache is not None and key in cache: return cache[key]
 result=body_source_uncached(x,y,cw,ch,mask_at,atlas_at,amount,size,bounds)
 if cache is not None: cache[key]=result
 return result

def body_source_uncached(x,y,cw,ch,mask_at,atlas_at,amount,size,bounds):
 sx,sy=chonk_source(x,y,cw,ch,mask_at,amount,size,bounds)
 region=art_region(sx,sy,mask_at)
 if region==1: return sx,sy
 if region==2:
  if sy<=bounds[3]:
   for k in range(1,48):
    a=mask_at(sx,sy-k)
    if a[0] and a[1]&3==1: return sx,sy-k
  return -1,-1
 if art_region(x,y,mask_at)==1: return -1,-1
 return x,y

def breed_source(x,y,cw,ch,mask_at,breed,tail_box=None):
 if breed not in ('persian','scottish-fold'): return x,y
 original=mask_at(x,y)
 if breed!='scottish-fold' and original[0]==0 and (tail_box is None or tail_box[0]-3<=x<=tail_box[2]+3 and tail_box[1]-3<=y<=tail_box[3]+3):
  distance=10; source=(x,y)
  for j in range(-3,4):
   for i in range(-3,4):
    m=mask_at(x+i,y+j); d=i*i+j*j
    if d<=9 and d<distance and m[0]>0 and m[1]&3==3: distance=d; source=(x+i,y+j)
  if distance<10: return source
 near=original; offset=(0,0); best=100
 for j in (-1,0,1):
  for i in (-1,0,1):
   dx,dy=i*.024,j*.036
   m=mask_at(round(x+dx*cw),round(y+dy*ch))
   if 0<m[0]<=8 and dx*dx+dy*dy<best:
    near=m; offset=(dx,dy); best=dx*dx+dy*dy
 if best==100: return x,y
 region=near[1]&3; u,v=near[2]/255+offset[0]/.24,near[3]/255-offset[1]/.32
 def smooth(a,b,x):
  t=max(0,min(1,(x-a)/(b-a))); return t*t*(3-2*t)
 if breed=='scottish-fold':
  if region==0 and v<.46: return x,y-.11*(1-smooth(0,.46,v))*ch
  return x,y
 if region==2: return x,y
 gx,gy=0,0
 if region==3: return x,y
 taper=1
 sx=x-(.5-u)*gx*cw*taper
 sy=y-(v-.5)*gy*ch*taper
 if region==0: sx+=max(0,.5-u)*.28*cw*smooth(.35,.60,v)
 return sx,sy

def frame(file,n,w,atlas,mask,layout,amount=.3,size=1):
 if file.get('breed', 'house') not in ('house', 'persian', 'scottish-fold'):
  file = dict(file, breed='house')
 cw,ch=layout['cell_px']; ox=n%layout['columns']*cw; oy=n//layout['columns']*ch
 def at(data,x,y):
  if not (0<=x<cw and 0<=y<ch): return bytes(4)
  x,y=round(x),round(y)
  if not (0<=x<cw and 0<=y<ch): return bytes(4)
  p=((oy+y)*w+ox+x)*4
  return data[p:p+4]
 def mask_at(x,y): return at(mask,x,y)
 mask_at.regions={}
 mask_at.body={}
 tail_pixels=[(x,y) for y in range(ch) for x in range(cw) if (m:=at(mask,x,y))[0] and m[1]&3==3]
 tail_box=(min(x for x,y in tail_pixels),min(y for x,y in tail_pixels),max(x for x,y in tail_pixels),max(y for x,y in tail_pixels)) if tail_pixels else (0,0,-9,-9)
 result=bytearray(cw*ch*4)
 for y in range(ch):
  for x in range(cw):
   bx,by=breed_source(x,y,cw,ch,mask_at,file.get("breed","house") if not (amount==0 and size==0) else "house",tail_box)
   sx,sy=chonk_source(bx,by,cw,ch,mask_at,amount,size,body_bounds[n])
   active=not (amount==0 and size==0) and amount!=.3
   if active:
    sx,sy=body_source(bx,by,cw,ch,mask_at,lambda a,b:at(atlas,a,b),amount,size,body_bounds[n])
   p=(y*cw+x)*4
   if (file.get('breed','house')=='house' and amount==.3) or (amount==0 and size==0):
    result[p:p+4]=coat(at(atlas,sx,sy),at(mask,sx,sy),file)
   else:
    fx,fy=sx,sy
    ix,iy=math.floor(fx),math.floor(fy); dx,dy=fx-ix,fy-iy
    samples=[(at(atlas,ix+i,iy+j),wx*wy) for i,wx in ((0,1-dx),(1,dx)) for j,wy in ((0,1-dy),(1,dy))]
    alpha=sum(c[3]*weight for c,weight in samples)
    filtered=bytes([round(sum(c[k]*c[3]*weight for c,weight in samples)/alpha) if alpha else 0 for k in range(3)]+[round(alpha)])
    result[p:p+4]=coat(filtered,at(mask,sx,sy),file)
   tail=at(mask,sx,sy)
   if active:
    if tail[0] and tail[1]&3==1:
     for j in (-1,0,1):
      for i in (-1,0,1):
       tx,ty=body_source(bx+i,by+j,cw,ch,mask_at,None,amount,size,body_bounds[n])
       if tx<0 or at(atlas,tx,ty)[3]<128: result[p:p+3]=bytes((74,38,20))
    if art_region(bx,by,mask_at)==2:
     leg=coat(at(atlas,bx,by),at(mask,bx,by),file)
     if not at(mask,bx,by)[0]: leg=bytes((74,38,20,leg[3]))
     if any((m:=at(mask,bx,by+j))[0] and m[1]&3==1 for j in (-1,0,1)): leg=bytes((74,38,20,leg[3]))
     la=leg[3]/255; ca=result[p+3]/255; alpha=la+ca*(1-la)
     result[p:p+4]=bytes([round((leg[k]*la+result[p+k]*ca*(1-la))/alpha) if alpha else 0 for k in range(3)]+[round(alpha*255)])
   if tail[0] and tail[1]&3==3 and not (amount==0 and size==0) and file.get('breed')=='persian':
    result[p:p+3]=bytes(round(v*(.45 if math.hypot(sx-x,sy-y)>2 else .9)*255) for v in rgb(file['fur']))
 if file.get('breed') == 'persian' and not (amount==0 and size==0):
  x0,y0,x1,y1=head_bounds[n]
  if x1>x0:
   cx,cy=(x0+x1)*.5-3,(y0+y1)*.5+12
   rx,ry=(x1-x0)*.68,(y1-y0)*.65
   fur=rgb(file['fur'])
   for y in range(ch):
    for x in range(cw):
     d=fur_outline(x,y,cx,cy,rx,ry)/(1+.035*math.cos(10*math.atan2((y-cy)/ry,(x-cx)/rx)))
     def smooth(a,b,v):
      t=max(0,min(1,(v-a)/(b-a))); return t*t*(3-2*t)
     a=1-smooth(.96,1.02,d); p=(y*cw+x)*4; ca=result[p+3]/255
     color=[v*(1.04*(1-smooth(.94,1.02,d))+.45*smooth(.94,1.02,d)) for v in fur]
     result[p:p+4]=bytes([round(v*255*(1-ca)+result[p+k]*ca) for k,v in enumerate(color)]+[round((ca+a*(1-ca))*255)])
 return result

def fur_outline(x,y,cx,cy,rx,ry):
 return math.hypot((x-cx)/max(1,rx),(y-cy)/max(1,ry))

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
