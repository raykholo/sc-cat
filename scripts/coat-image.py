"""Small RGBA PNG codec for coat tools (stdlib only)."""
import struct, zlib
from pathlib import Path

def write(path,w,h,data):
 def chunk(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
 if w <= 0 or h <= 0 or len(data) != w*h*4:
  raise ValueError('expected positive dimensions and exactly w*h*4 RGBA bytes')
 packed=[]; compressor=zlib.compressobj(9); prev=bytes(w*4)
 for y in range(h):
  row=data[y*w*4:(y+1)*w*4]
  candidates=[bytearray(row)]+[bytearray(len(row)) for _ in range(4)]
  for x,v in enumerate(row):
   a=row[x-4] if x>=4 else 0; b=prev[x]; c=prev[x-4] if x>=4 else 0
   p=a+b-c; pa=abs(p-a); pb=abs(p-b); pc=abs(p-c)
   predictor=a if pa<=pb and pa<=pc else b if pb<=pc else c
   for f,pred in enumerate((a,b,(a+b)//2,predictor),1):
    candidates[f][x]=(v-pred)&255
  # Try each filter with the same deflate history, measuring actual bytes.
  # Sync-flushing makes the row cost observable while retaining the dictionary.
  trials=[]
  for f,candidate in enumerate(candidates):
   trial=compressor.copy()
   encoded=trial.compress(bytes([f])+candidate)+trial.flush(zlib.Z_SYNC_FLUSH)
   trials.append((len(encoded),f,encoded,trial))
  _,_,encoded,compressor=min(trials,key=lambda item:item[:2])
  packed.append(encoded); prev=row
 packed.append(compressor.flush())
 Path(path).parent.mkdir(parents=True,exist_ok=True)
 Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,6,0,0,0))+chunk(b'IDAT',b''.join(packed))+chunk(b'IEND',b''))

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
 return read_stdlib(path)

def read_stdlib(path):
 """Decode every RGBA byte (including hidden RGB and alpha-zero mask data)."""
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

if __name__ == '__main__':
 import sys
 for name in sys.argv[1:]:
  write(name,*read(name))
