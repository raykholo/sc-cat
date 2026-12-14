"""Small RGBA PNG codec for coat tools (stdlib only)."""
import struct, zlib
from pathlib import Path

def write(path,w,h,data):
 def chunk(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
 Path(path).parent.mkdir(parents=True,exist_ok=True)
 Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+data[y*w*4:(y+1)*w*4] for y in range(h)),9))+chunk(b'IEND',b''))

def read(path):
 # Pillow is an optional accelerator for the large atlas; retain the stdlib decoder.
 try:
  from PIL import Image
 except ImportError:
  pass
 else:
  with Image.open(path) as im:
   assert im.mode == 'RGBA'
   return im.width, im.height, bytearray(im.tobytes())
 b=Path(path).read_bytes(); pos=8; packed=b''
 while pos<len(b):
  n=struct.unpack('>I',b[pos:pos+4])[0]; t=b[pos+4:pos+8]; d=b[pos+8:pos+8+n]; pos+=12+n
  if t==b'IHDR': w,h,depth,kind,_,_,inter=struct.unpack('>2I5B',d); assert (depth,kind,inter)==(8,6,0)
  if t==b'IDAT': packed+=d
 raw=zlib.decompress(packed); out=bytearray(); prev=bytearray(w*4); pos=0
 for y in range(h):
  f=raw[pos]; row=bytearray(raw[pos+1:pos+1+w*4]); pos+=1+w*4
  for x in range(len(row)):
   a=row[x-4] if x>=4 else 0; c=prev[x-4] if x>=4 else 0; v=prev[x]
   p=a+v-c; ds=[abs(p-a),abs(p-v),abs(p-c)]; pa=[a,v,c][ds.index(min(ds))]
   row[x]=(row[x]+[0,a,v,(a+v)//2,pa][f])%256
  out.extend(row); prev=row
 return w,h,out
