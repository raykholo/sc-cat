"""Outline texels carry their own region in the mask, so the lean warp moves them with that part."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mask_image', ROOT/'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)
LAYOUT = json.loads((ROOT/'art/atlas-layout.json').read_text())


def label(mask, q):
    """Region of an untouched texel (R = 0) from G bit 2 and bits 3-4; None when unlabelled."""
    return mask[q+1] >> 3 & 3 if mask[q+1] & 4 else None


def tail_borders():
    """Visible untouched texels whose painted 8-neighbours are all tail, with their labels."""
    w, h, atlas = image.read(ROOT/'src/cat-atlas.png')
    _, _, mask = image.read(ROOT/'src/cat-mask.png')
    cw, ch = LAYOUT['cell_px']
    found = []
    for y in range(h):
        for x in range(w):
            q = (y*w+x)*4
            if not atlas[q+3] or mask[q]:
                continue
            regions = set()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    xx, yy = x+dx, y+dy
                    if not (0 <= xx < w and 0 <= yy < h) or xx//cw != x//cw or yy//ch != y//ch:
                        continue
                    t = (yy*w+xx)*4
                    if 1 <= mask[t] & 15 <= 8:
                        regions.add(mask[t+1] & 3)
            if regions == {3}:
                found.append((x, y, label(mask, q)))
    return found


def test_outline_next_to_the_tail_is_tail():
    found = tail_borders()
    assert found, 'no tail outline found'
    # Curled nap whiskers cross the tail; their drawn head owner wins over tail paint.
    # Ratchet the exact exception set so no other tail outline can change ownership.
    known = {tuple(v) for v in json.loads((ROOT/'tests/golden/nap-head-outlines.json').read_text())}
    exceptions = {(x, y, r) for x, y, r in found if r != 3}
    assert known <= exceptions, f'changed head-over-tail outlines: {known - exceptions}'
    wrong = sorted(exceptions - known)
    assert not wrong, f'{len(wrong)} of {len(found)} tail outline texels are not labelled tail: {wrong[:10]}'


def test_sit_tail_tip_outline_is_tail():
    # Default sit, frame 44: the lean warp left these tail-tip outline texels behind as a speck.
    w, _, mask = image.read(ROOT/'src/cat-mask.png')
    cw, ch = LAYOUT['cell_px']
    cols = LAYOUT['columns']
    for x, y in ((160, 150), (163, 152)):
        q = ((44//cols*ch+y)*w + 44 % cols*cw+x)*4
        assert mask[q] == 0, (x, y, mask[q])
        assert label(mask, q) == 3, (x, y, mask[q+1])
