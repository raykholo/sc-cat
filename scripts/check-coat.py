#!/usr/bin/env python3
"""Validate coat files using the shipped schema, without third party packages."""
import json, math, re, sys
from pathlib import Path
SCHEMA=json.loads((Path(__file__).resolve().parents[1]/'coats/coat.schema.json').read_text())
def validate(v,s,p='coat'):
 def fail(message): raise ValueError(p+': '+message)
 if 'anyOf' in s:
  for option in s['anyOf']:
   try: validate(v,option,p); return
   except ValueError: pass
  fail('use a colour like "#a85a1c" or null')
 t=s.get('type'); ok={'object':type(v)==dict,'array':type(v)==list,'string':type(v)==str,'integer':type(v)==int,'number':type(v) in (int,float) and math.isfinite(v),'null':v is None}
 if t and not ok[t]: fail('expected '+t)
 if 'const' in s and v!=s['const']: fail('This coat needs a newer SolidCat' if type(v)==int and v>1 else 'must be 1')
 if 'enum' in s and v not in s['enum']: fail('choose '+', '.join(s['enum']))
 if t=='object':
  for k in v:
   if k not in s['properties']: raise ValueError(p+'.'+k+': unknown key')
  for k in s['required']:
   if k not in v: raise ValueError(p+'.'+k+': required')
  for k,x in v.items(): validate(x,s['properties'][k],p+'.'+k)
 if t in ('array','string'):
  for key,bad in [('minItems',len(v)<s.get('minItems',0)),('maxItems',len(v)>s.get('maxItems',10**9)),('minLength',len(v)<s.get('minLength',0)),('maxLength',len(v)>s.get('maxLength',10**9))]:
   if bad: fail('length must satisfy '+key+' '+str(s[key]))
 if t=='array':
  for i,x in enumerate(v): validate(x,s['items'],f'{p}[{i}]')
 if p.endswith('.name') and not v.isprintable(): fail('use printable text')
 if t=='string' and 'pattern' in s and not re.fullmatch(s['pattern'],v): fail('use printable text' if p.endswith('name') else 'use a colour like "#a85a1c"')
 if t=='number' and not s.get('minimum',-math.inf)<=v<=s.get('maximum',math.inf): fail('choose a value from '+str(s.get('minimum'))+' to '+str(s.get('maximum')))
def load(path):
 data=Path(path).read_bytes()
 if len(data)>8192: raise ValueError('coat: file must be at most 8 KiB')
 def pairs(items):
  d={}
  for k,v in items:
   if k in d: raise ValueError(k+': duplicate key')
   d[k]=v
  return d
 v=json.loads(data,object_pairs_hook=pairs)
 if isinstance(v, dict) and isinstance(v.get('breed'), str) and v['breed'] not in SCHEMA['properties']['breed']['enum']:
  v['breed'] = 'house'
 validate(v,SCHEMA); return v
if __name__=='__main__':
 try:
  for p in sys.argv[1:]: load(p)
 except (ValueError,OSError) as e: print(str(e).replace('\n',' '),file=sys.stderr); sys.exit(1)
