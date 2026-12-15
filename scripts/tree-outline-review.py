#!/usr/bin/env python3
"""Measure tree and prop warp fragments and render changed frames for review.

Run through buildq. Output is kept under .lane/outline-review for retrieval.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
import test_outline as t

POSES = ('yarn', 'thread', 'toy', 'nook', 'tbat', 'side', 'corner')
AMOUNTS = (0, .6, 1)
OUT = ROOT/'.lane/outline-review'
OUT.mkdir(parents=True, exist_ok=True)


def measure():
    return {coat: t.warp_pieces(coat, POSES, AMOUNTS) for coat in ('default', 'persian')}


def rows(found):
    return {coat: [[*key, value] for key, value in sorted(parts.items())]
            for coat, parts in found.items()}


def main():
    if '--regenerate-baseline' in sys.argv:
        generator = ROOT/'art/coat_mask.py'
        proposed = generator.read_text()
        try:
            generator.write_text(proposed.replace("if name=='side':", "if False:  # baseline wall ownership"))
            subprocess.run([sys.executable, 'art/make_cat.py', '.lane', '--mask-only'], cwd=ROOT,
                           check=True, stdout=(OUT/'baseline-mask.log').open('w'))
            (ROOT/'src/cat-mask.png').write_bytes((ROOT/'.lane/cat-mask.png').read_bytes())
            subprocess.run([sys.executable, 'scripts/chonk-bounds.py'], cwd=ROOT, check=True)
        finally:
            generator.write_text(proposed)
        before_mask = (ROOT/'src/cat-mask.png').read_bytes()
        before_bounds = json.loads((ROOT/'src/chonk-bounds.json').read_text())
    else:
        before_mask = subprocess.check_output(['git', 'show', 'HEAD:src/cat-mask.png'], cwd=ROOT)
        before_bounds = json.loads(subprocess.check_output(['git', 'show', 'HEAD:src/chonk-bounds.json'], cwd=ROOT))
    (ROOT/'src/cat-mask.png').write_bytes(before_mask)
    t.p.body_bounds = before_bounds
    before = measure()
    (OUT/'before.json').write_text(json.dumps(rows(before), indent=2)+'\n')
    subprocess.run([sys.executable, 'art/make_cat.py', '.lane', '--mask-only'], cwd=ROOT, check=True,
                   stdout=(OUT/'mask.log').open('w'))
    (ROOT/'src/cat-mask.png').write_bytes((ROOT/'.lane/cat-mask.png').read_bytes())
    subprocess.run([sys.executable, 'scripts/chonk-bounds.py'], cwd=ROOT, check=True)
    # Reload the bounds that the preview loaded when imported.
    t.p.body_bounds = json.loads((ROOT/'src/chonk-bounds.json').read_text())
    after = measure()
    (OUT/'after.json').write_text(json.dumps(rows(after), indent=2)+'\n')
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, _, atlas = t.p.image.read(ROOT/'src/cat-atlas.png')
    old_path = OUT/'before-mask.png'
    old_path.write_bytes(before_mask)
    _, _, old = t.p.image.read(old_path)
    _, _, new = t.p.image.read(ROOT/'src/cat-mask.png')
    cw, ch = layout['cell_px']
    # Include every changed frame, at each measured weight, for both coats.
    cols = layout['columns']
    changed = []
    for pose in POSES:
        anim = next(a for a in layout['animations'] if a['name'] == pose)
        for n in range(anim['first'], anim['first']+anim['frames']):
            if any(old[((n//cols*ch+y)*w+n%cols*cw)*4:((n//cols*ch+y)*w+n%cols*cw+cw)*4] !=
                   new[((n//cols*ch+y)*w+n%cols*cw)*4:((n//cols*ch+y)*w+n%cols*cw+cw)*4] for y in range(ch)):
                changed.append(n)
    for name in before:
        coat = t.p.check.load(ROOT/f'coats/{name}.json')
        for n in changed:
            for amount in AMOUNTS:
                pair = bytearray(cw*2*ch*4)
                after_bounds = t.p.body_bounds
                for side, mask in enumerate((old, new)):
                    t.p.body_bounds = before_bounds if side == 0 else after_bounds
                    raw = t.p.frame(coat,n,w,atlas,mask,layout,amount)
                    for y in range(ch):
                        start = (y*cw*2+side*cw)*4
                        pair[start:start+cw*4] = raw[y*cw*4:(y+1)*cw*4]
                t.p.image.write(OUT/f'{name}-{n}-{amount}.png',cw*2,ch,pair)
    for name in ('cat-mask.png','chonk-bounds.json','chonk-bounds.wgsl','persian-heads.json'):
        (OUT/name).write_bytes((ROOT/'src'/name).read_bytes())
    print(json.dumps({'before': {k:len(v) for k,v in before.items()},
                      'after': {k:len(v) for k,v in after.items()}, 'changed':changed}))


if __name__ == '__main__':
    main()
