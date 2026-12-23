#!/usr/bin/env python3
"""The dive into a hole: what crosses the hole's rim stays over the hole, whichever way the cat faces.

Reads the picture sheet and works out, for each picture of the dive, which part of the cat is at the rim's height.
The numbers are those of `hole_draw`, phase 3, in src/cat-hole.wgsl; the test fails when its lines change.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/cat-hole.wgsl").read_text()
for line in ("clamp(79.-6.*fr,-4.,13.)*rs", "array<f32,18>(5.,6.,6.,7.,7.,0.,1.,1.,2.,2.,3.,3.,4.,4.,4.,4.,4.,4.)",
             "let yoff = (-26.*4.*s*(1.-s)+1.4*kk*kk)*rs;", "d.kk = k*select(1.,1.366,duck);"):
    assert line in SOURCE, f"hole_draw changed: {line!r} is gone; update this test"
CELLS = [5, 6, 6, 7, 7, 0, 1, 1, 2, 2, 3, 3, 4, 4, 4, 4, 4, 4]
DUCK, GROUND, MIDDLE, SCALE = 143, 104, 85, 0.66 * 1.366
HALF_HOLE = 26  # the flange's bolt holes in the sample's first view, in points


def test_the_cat_goes_through_the_middle_of_the_hole():
    sheet = np.array(Image.open(ROOT / "src/cat-atlas.png").convert("RGBA"))[..., 3]
    checked = 0
    for frame in range(8, 18):
        row, column = divmod(DUCK + CELLS[frame], 8)
        cell = sheet[row * 165:(row + 1) * 165, column * 255:(column + 1) * 255]
        sunk = 1.4 * (frame - 7) ** 2
        at_rim = round((GROUND - sunk / SCALE) * 1.5)
        if not 0 <= at_rim < 165:
            continue
        body = np.nonzero(cell[at_rim] > 40)[0]
        if not len(body):
            continue
        aim = max(-4, min(13, 79 - 6 * frame))
        left, right = ((x / 1.5 - MIDDLE) * SCALE - aim for x in (body.min(), body.max()))
        print(f"picture {frame}: at the rim from {left:.0f} to {right:.0f} points beside the hole's middle")
        assert -HALF_HOLE <= left and right <= HALF_HOLE, "the cat goes in beside the hole"
        checked += 1
    assert checked >= 6, checked
    print("dive: OK")


if __name__ == "__main__":
    test_the_cat_goes_through_the_middle_of_the_hole()
