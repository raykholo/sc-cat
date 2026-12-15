#!/usr/bin/env python3
"""Time cold baseline/current builds and verify all package bytes and regression checks.

Run from the worktree root through the build queue. Scratch stays under .lane.
"""
from pathlib import Path
import subprocess, shutil, time, json, sys, base64, zlib
root=Path.cwd(); lane=root/'.lane'; results={}
report=lane/'benchmark-results'; report.mkdir(parents=True,exist_ok=True)
files=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(part in ('.git','.lane','dist','__pycache__','.pytest_cache') for part in p.relative_to(root).parts)]
def baseline(path, index):
    if len(sys.argv)>index: return zlib.decompress(base64.b64decode(sys.argv[index]))
    return subprocess.check_output(['git','show',f'HEAD:{path}'])
for version in ('before','after'):
    dest=lane/version
    if dest.exists(): shutil.rmtree(dest)
    dest.mkdir()
    for name in files+['scripts/check-mask-render.py','scripts/benchmark-build.py','scripts/build-checks.py']:
        if not name or not (root/name).is_file(): continue
        target=dest/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/name,target)
    if version=='before':
        (dest/'art/coat_mask.py').write_bytes(baseline('art/coat_mask.py',1))
        (dest/'scripts/coat-preview.py').write_bytes(baseline('scripts/coat-preview.py',2))
        (dest/'build.sh').write_bytes(baseline('build.sh',3))
        for index, name in enumerate(('chonk-media', 'breed-media'),4):
            (dest/f'scripts/{name}.py').write_bytes(baseline(f'scripts/{name}.py',index))
    # Force a cold mask build, including in the baseline.
    (dest/'src/cat-mask.png').unlink()
    start=time.monotonic()
    with (report/f'{version}-build.log').open('w') as log:
        result=subprocess.run(['bash','build.sh'],cwd=dest,stdout=log,stderr=subprocess.STDOUT)
    results[version]={'seconds':time.monotonic()-start,'exit':result.returncode}
    (report/'timings.json').write_text(json.dumps(results,indent=2))
    if result.returncode:
        print((report/f'{version}-build.log').read_text()[-6000:],flush=True); raise SystemExit(result.returncode)
a=lane/'before'; b=lane/'after'
assert (a/'src/cat-mask.png').read_bytes()==(b/'src/cat-mask.png').read_bytes()
assert {p.name:p.read_bytes() for p in (a/'dist/pkg').iterdir()}=={p.name:p.read_bytes() for p in (b/'dist/pkg').iterdir()}
print('all mask and dist/pkg bytes identical',results,flush=True)
# Store representative visible crops alongside the timing report for review.
sys.path.insert(0,str(b/'art'))
import coat_mask
for label, directory in [('before',a),('after',b)]:
    w,h,pixels=coat_mask.image.read(directory/'docs/img/persian.png')
    cw=w//5
    crop=b''.join(pixels[y*w*4:(y*w+cw)*4] for y in range(h))
    coat_mask.image.write(report/f'build-speed-{label}.png',cw,h,crop)
print('benchmark byte comparison passed',flush=True)
for cmd in [['python3','scripts/check-mask-render.py']]:
    subprocess.run(cmd,cwd=b,check=True)
