#!/usr/bin/env python3
"""The dive into a hole: what crosses the hole's rim stays over the hole, whichever way the cat faces.

Reads the picture sheet and works out, for each picture of the dive, which part of the cat is at the rim's height.
The numbers are those of `hole_draw`, phase 3, in src/cat-hole.wgsl; the test fails when its lines change.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("coat_image", ROOT / "scripts/coat-image.py")
coat_image = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coat_image)
SOURCE = (ROOT / "src/cat-hole.wgsl").read_text()
for line in ("clamp(79.-6.*fr,-4.,13.)*rs", "array<f32,18>(5.,6.,6.,7.,7.,0.,1.,1.,2.,2.,3.,3.,4.,4.,4.,4.,4.,4.)",
             "let yoff = (-26.*4.*s*(1.-s)+1.4*kk*kk)*rs;", "d.kk = k*select(1.,1.366,duck);"):
    assert line in SOURCE, f"hole_draw changed: {line!r} is gone; update this test"
CELLS = [5, 6, 6, 7, 7, 0, 1, 1, 2, 2, 3, 3, 4, 4, 4, 4, 4, 4]
DUCK, GROUND, MIDDLE, SCALE = 143, 104, 85, 0.66 * 1.366
HALF_HOLE = 26  # the flange's bolt holes in the sample's first view, in points


def test_the_cat_goes_through_the_middle_of_the_hole():
    width, _, pixels = coat_image.read_stdlib(ROOT / "src/cat-atlas.png")
    checked = 0
    for frame in range(8, 18):
        row, column = divmod(DUCK + CELLS[frame], 8)
        sunk = 1.4 * (frame - 7) ** 2
        at_rim = round((GROUND - sunk / SCALE) * 1.5)
        if not 0 <= at_rim < 165:
            continue
        body = [x for x in range(255) if pixels[((row * 165 + at_rim) * width + column * 255 + x) * 4 + 3] > 40]
        if not body:
            continue
        aim = max(-4, min(13, 79 - 6 * frame))
        left, right = ((x / 1.5 - MIDDLE) * SCALE - aim for x in (body[0], body[-1]))
        print(f"picture {frame}: at the rim from {left:.0f} to {right:.0f} points beside the hole's middle")
        assert -HALF_HOLE <= left and right <= HALF_HOLE, "the cat goes in beside the hole"
        checked += 1
    assert checked >= 6, checked
    print("dive: OK")


if __name__ == "__main__":
    test_the_cat_goes_through_the_middle_of_the_hole()
