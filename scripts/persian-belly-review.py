#!/usr/bin/env python3
"""Compare the lower-body Persian ink against HEAD at all three weights."""
import importlib.util
import json
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
before = types.ModuleType('before')
before.__file__ = str(ROOT/'scripts/coat-preview.py')
exec(compile(Path(sys.argv[1]).read_bytes(), before.__file__, 'exec'), before.__dict__)
w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
_, _, mask = p.image.read(ROOT/'src/cat-mask.png')
oldmask = mask  # The reserved field does not change the original mask bytes.
layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
coat = p.check.load(ROOT/'coats/persian.json')
cw, ch = layout['cell_px']
for frame in (8, 20):
    # Left: before; right: after. Rows: lean, default, maximum weight.
    width, height = 220, 210
    sheet = bytearray(width*height*4)
    for row, amount in enumerate((0, .3, 1)):
        for col, module, data in ((0, before, oldmask), (1, p, mask)):
            raw = module.frame(coat, frame, w, atlas, data, layout, amount)
            for y in range(70):
                start = ((y+90)*cw+85)*4
                dest = ((row*70+y)*width+col*110)*4
                sheet[dest:dest+440] = raw[start:start+440]
    p.image.write(ROOT/f'.lane/review/persian-belly-{frame}.png', width, height, sheet)
