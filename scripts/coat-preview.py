#!/usr/bin/env python3
"""CPU mirror of coat() in src/coat.wgsl; render five representative cells."""
import importlib.util, json, math, sys, hashlib, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
image=module('image',ROOT/'scripts/coat-image.py'); check=module('check',ROOT/'scripts/check-coat.py')
# Update only after reviewing the CPU mirror against the shader.
COAT_WGSL_SHA256 = '0c9e58492575505d279023c26ada5882a44062c90769bdbfb32e62ed65f3443a'
DEFAULT=check.load(ROOT/'coats/default.json')
body_bounds=json.loads((ROOT/'src/chonk-bounds.json').read_text())
persian_heads=json.loads((ROOT/'src/persian-heads.json').read_text())
KEYS=['fur','stripes','belly','paws','blaze','eyes','tail_tip','ear_inner']
def rgb(s): return [int(s[i:i+2],16)/255 for i in (1,3,5)]
def coat(c,m,file):
 if all(file[k]==DEFAULT[k] for k in DEFAULT if k!='name'): return c
 part,encoded,u,v=m
 part&=15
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
  light=(encoded >> 2)/63
  if file.get('breed')=='persian': light=1+(max(light,.75)-1)*.35
  return bytes([round(a*light*255) for a in target]+[c[3]])
 return bytes([round(max(.008,min(.98,(a*.88+.025)*shade))*255) for a in target]+[c[3]])
def chonk_source(x,y,cw,ch,mask_at,amount=.3,size=1,bounds=(0,0,0,0)):
 if amount==0 and size==0: amount=.3
 amount=max(0,min(1,amount))
 if amount==.3: return x,y
 strength=(amount-.3)/(.7 if amount>.3 else .3)
 x0,y0,x1,y1=bounds
 y1=min(y1+8*getattr(mask_at,"persian",False),155)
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
 if m[1]&4: return m[1]>>3&3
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
 lean=amount<.3 or getattr(mask_at,"persian",False)
 if region==1 or (lean and region==3): return sx,sy
 if region==2:
  if amount<.3 and art_region(x,y,mask_at)==1: return x,y
  g=mask_at(sx,sy)
  if g[0]>15 or (not g[0] and g[1]>127):
   for k in range(1,48):
    a=mask_at(sx,sy-k)
    if a[0] and a[1]&3==1: return sx,sy-k-3
  return -1,-1
 o=art_region(x,y,mask_at)
 if region!=0 and (o==1 or (lean and o==3)): return -1,-1
 return x,y

def breed_source(x,y,cw,ch,mask_at,breed):
 if breed not in ('persian','scottish-fold'): return x,y
 if breed!='scottish-fold': return x,y
 original=mask_at(x,y)
 near=original; offset=(0,0); best=100
 for j in (-1,0,1):
  for i in (-1,0,1):
   dx,dy=i*.024,j*.036
   m=mask_at(round(x+dx*cw),round(y+dy*ch))
   if m[0] and dx*dx+dy*dy<best:
    near=m; offset=(dx,dy); best=dx*dx+dy*dy
 if best==100: return x,y
 region=near[1]&3; u,v=near[2]/255+offset[0]/.24,near[3]/255-offset[1]/.32
 def smooth(a,b,x):
  t=max(0,min(1,(x-a)/(b-a))); return t*t*(3-2*t)
 if region==0 and v<.46: return x,y-.11*(1-smooth(0,.46,v))*ch
 return x,y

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
 mask_at.walk=n<16
 mask_at.persian=file.get('breed')=='persian'
 result=bytearray(cw*ch*4)
 for y in range(ch):
  for x in range(cw):
   bx,by=breed_source(x,y,cw,ch,mask_at,file.get("breed","house") if not (amount==0 and size==0) else "house")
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
       tx,ty=body_source(bx+2*i,by+2*j,cw,ch,mask_at,None,amount,size,body_bounds[n])
       g=fur_at(bx+2*i,by+2*j,cw,ch,mask_at,amount,size,body_bounds[n])
       if (tx<0 or at(atlas,tx,ty)[3]<128) and not (file.get('breed')=='persian' and not g[0] and g[2]>80): result[p:p+3]=bytes((74,38,20))
    o=at(mask,bx,by); leg=bytes((74,38,20,o[3])); near=False
    if amount<.3 and o[1]&3!=2: leg=bytes(4)
    if o[0]:
     leg=bytes(4)
     if o[1]&3==2:
      c=at(atlas,bx,by); leg=coat(c,o,file); near=c[3]>0 and c[0]/255>.79
    under=bytes(result[p:p+4])
    top,low=(leg,under) if near else (under,leg)
    result[p:p+4]=over([v/255 for v in top[:3]],top[3]/255,low)
 if file.get('breed') == 'persian' and not (amount==0 and size==0):
  persian(result,file,n,w,atlas,mask,layout,amount,size,at,mask_at)
 return result

def fur_at(x,y,cw,ch,mask_at,amount,size,bounds):
 """Mirror of fur() in src/coat.wgsl."""
 m=mask_at(*chonk_source(x,y,cw,ch,mask_at,amount,size,bounds))
 return mask_at(x,y) if not mask_at.walk and m[0] and m[1]&3==2 else m

def over(rgb,a,under):
 ua=under[3]/255; alpha=a+ua*(1-a)
 return bytes([round((rgb[k]*255*a+under[k]*ua*(1-a))/max(alpha,.001)) for k in range(3)]+[round(alpha*255)])

def persian(result,file,n,w,atlas,mask,layout,amount,size,at,mask_at):
 """Mirror of persian() in src/coat.wgsl."""
 cw,ch=layout['cell_px']; cols=layout['columns']
 first=next(a['first'] for a in layout['animations'] if a['name']=='persian_head')
 fur=[v*.95 for v in rgb(file['fur'])]; ink=[74/255,38/255,20/255]
 head=persian_heads[n]
 cells={}
 for y in range(ch):
  for x in range(cw):
   leg=leg_art(x,y,mask_at,lambda a,b:at(atlas,a,b))
   m=fur_at(x,y,cw,ch,mask_at,amount,size,body_bounds[n])
   p=(y*cw+x)*4
   out=bytes(result[p:p+4])
   o=mask_at(x,y)
   if n<16 and leg and not o[0] and o[3]: out=bytes((74,38,20,o[3]))
   if head:
    hx,hy,turn,scale,eyes=head
    dx,dy=x-hx,y-hy; c,s=math.cos(turn*math.tau/64),math.sin(turn*math.tau/64)
    px,py=(dx*c+dy*s)*128/scale,(dy*c-dx*s)*128/scale
    if not leg and (m[0]==0 or m[1]&3==0) and math.hypot(px-1,py+9)<40: out=bytes(4)
   if m[0]==0 and m[2]>0:
    e=3-m[2]/32; t=max(0,min(1,e+1.5))
    col=[a*(1-t)+b*t for a,b in zip(fur,ink)]; a=max(0,min(1,1.5-e))
    out=over([v/255 for v in out[:3]],out[3]/255,bytes([round(v*255) for v in col+[a]])) if leg and (n>=16 or o[0]) else over(col,a,out)
   if head:
    qx,qy=px+127.5,py+55.2
    if 0<=qx<=cw-1 and 0<=qy<=ch-1:
     cell=first+eyes; ox,oy=cell%cols*cw,cell//cols*ch
     def read(data,i,j):
      q=((oy+min(j,ch-1))*w+ox+min(i,cw-1))*4; return data[q:q+4]
     ix,iy=int(qx),int(qy); fx,fy=qx-ix,qy-iy
     taps=[(read(atlas,ix+i,iy+j),a*b) for i,a in ((0,1-fx),(1,fx)) for j,b in ((0,1-fy),(1,fy))]
     alpha=sum(c_[3]*g for c_,g in taps)
     if alpha>0:
      col=bytes([round(sum(c_[k]*c_[3]*g for c_,g in taps)/alpha) for k in range(3)]+[round(alpha)])
      col=coat(col,read(mask,round(qx),round(qy)),file)
      out=over([v/255 for v in col[:3]],col[3]/255,out)
   result[p:p+4]=out

def render(file,out,amount=.3):
 # Reuse identical stills across golden checks and media generation. All inputs
 # are content hashed; touching files cannot make a stale preview look current.
 digest=hashlib.sha256(json.dumps([file,amount],sort_keys=True).encode())
 for path in [Path(__file__), ROOT/'scripts/coat-image.py', ROOT/'scripts/check-coat.py',
              ROOT/'coats/default.json', ROOT/'src/cat-atlas.png', ROOT/'src/cat-mask.png', ROOT/'src/coat.wgsl',
              ROOT/'src/chonk-bounds.json', ROOT/'src/persian-heads.json', ROOT/'art/atlas-layout.json']:
  digest.update(path.read_bytes())
 cached=ROOT/'.lane/preview-cache'/f'{digest.hexdigest()}.png'
 if cached.exists():
  Path(out).parent.mkdir(parents=True,exist_ok=True)
  Path(out).write_bytes(cached.read_bytes())
  return
 w,h,atlas=image.read(ROOT/'src/cat-atlas.png'); mw,mh,mask=image.read(ROOT/'src/cat-mask.png'); assert (mw,mh)==(w,h)
 layout=json.loads((ROOT/'art/atlas-layout.json').read_text()); cw,ch=layout['cell_px']; sheet=bytearray(cw*5*ch*4)
 for col,name in enumerate(['sit','walk','nap','look_up','loaf']):
  n=next(a['first'] for a in layout['animations'] if a['name']==name)
  pixels=frame(file,n,w,atlas,mask,layout,amount)
  for y in range(ch):
   dest=(y*cw*5+col*cw)*4
   sheet[dest:dest+cw*4]=pixels[y*cw*4:(y+1)*cw*4]
 image.write(out,cw*5,ch,sheet)
 cached.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=cached.parent,delete=False) as temporary:
  temporary.write(Path(out).read_bytes())
 Path(temporary.name).replace(cached)
 if file==DEFAULT: print('default coat: identical to the atlas, 5 cells')
if __name__=='__main__':
 try: render(check.load(sys.argv[1]),sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else .3)
 except (ValueError,OSError) as e: sys.exit(str(e).replace('\n',' '))
