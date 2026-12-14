"""Visible outline and fringe must have explicit warp ownership in every cell."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mask_image', ROOT/'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)


def missing_labels(path):
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, h, atlas = image.read(ROOT/'src/cat-atlas.png')
    _, _, mask = image.read(path)
    cw, ch = layout['cell_px']
    missing, tail = [], []
    for y in range(h):
        for x in range(w):
            q = (y*w+x)*4
            if not atlas[q+3] or mask[q]:
                continue
            neighbours = []
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    xx, yy = x+dx, y+dy
                    if xx//cw != x//cw or yy//ch != y//ch:
                        continue
                    if not (0 <= xx < w and 0 <= yy < h):
                        continue
                    t = (yy*w+xx)*4
                    if 1 <= mask[t] & 15 <= 8:
                        neighbours.append(mask[t+1] & 3)
            if neighbours:
                missing.append((x, y))
                if mask[q+1] & 3 == 3 and 3 in neighbours:
                    tail.append((x, y))
    return missing, tail


def test_visible_borders_have_region_labels():
    missing, tail = missing_labels(ROOT/'src/cat-mask.png')
    assert not tail, f'{len(tail)} tail borders lack labels: {tail[:10]}'
    assert not missing, f'{len(missing)} painted borders lack labels: {missing[:10]}'


def test_sit_tail_tip_keeps_tail_ownership():
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, _, mask = image.read(ROOT/'src/cat-mask.png')
    cw, ch = layout['cell_px']
    for x, y in ((160, 150), (163, 152)):
        q = ((44//layout['columns']*ch+y)*w + 44%layout['columns']*cw+x)*4
        assert mask[q] == 9
        assert mask[q+1] & 3 == 3
