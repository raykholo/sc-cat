"""Body paint alone supplies the padded bounds shipped to the chonk warp."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import types

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bounds_image', ROOT/'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)
LAYOUT = json.loads((ROOT/'art/atlas-layout.json').read_text())
FRAMES = [(a['first'] + i, f"{a['name']}[{i}]")
          for a in LAYOUT['animations'] for i in range(a['frames'])]


def body_bounds(mask, width, cell, columns, frame):
    """Independent reference, retaining the paint texel responsible for each edge."""
    cw, ch = cell
    ox, oy = frame % columns * cw, frame // columns * ch
    paint = []
    for y in range(ch):
        for x in range(cw):
            q = ((oy + y)*width + ox + x)*4
            if mask[q] > 0 and mask[q+1] & 3 == 1:
                paint.append((x, y))
    if not paint:
        return [0, 0, 0, 0], [None]*4
    witnesses = [min(paint, key=lambda p: p[0]), min(paint, key=lambda p: p[1]),
                 max(paint, key=lambda p: p[0]), max(paint, key=lambda p: p[1])]
    return [max(0, witnesses[0][0]-2), max(0, witnesses[1][1]-2),
            min(cw-1, witnesses[2][0]+2), min(ch-1, witnesses[3][1]+2)], witnesses


def assert_bounds(actual, expected, witnesses, frame):
    assert len(actual) == 4, f'{frame}: expected four bound coordinates, got {actual}'
    for edge, got, want, texel in zip(('left', 'top', 'right', 'bottom'),
                                     actual, expected, witnesses):
        assert got == want, (f'{frame}: {edge} bound {got}, expected {want}; '
                             f'paint texel {texel} (cell coordinates; None means no body paint)')


def wgsl_bounds(path):
    text = path.read_text()
    count = int(re.search(r'const CHONK_BOUNDS_COUNT = (\d+);', text)[1])
    match = re.search(r'const CHONK_BOUNDS = array<u32, (\d+)>\(([^)]*)\);', text)
    words = [int(v) for v in match[2].split(',') if v.strip()]
    assert count == int(match[1]) == len(words), 'WGSL bounds count disagrees'
    return [[word >> shift & 255 for shift in (0, 8, 16, 24)] for word in words]


@pytest.fixture(scope='module')
def shipped():
    width, height, mask = image.read(ROOT/'src/cat-mask.png')
    assert [width, height] == LAYOUT['size_px']
    return mask, width, json.loads((ROOT/'src/chonk-bounds.json').read_text())


def test_generated_bounds_use_body_paint_only(shipped):
    mask, width, bounds = shipped
    assert len(bounds) == len(FRAMES)
    for frame, name in FRAMES:
        expected, witnesses = body_bounds(mask, width, LAYOUT['cell_px'], LAYOUT['columns'], frame)
        assert_bounds(bounds[frame], expected, witnesses, f'frame {frame} {name}')


def test_json_and_wgsl_agree(shipped):
    mask, width, bounds = shipped
    packed = wgsl_bounds(ROOT/'src/chonk-bounds.wgsl')
    assert len(packed) == len(bounds) == len(FRAMES)
    for frame, name in FRAMES:
        _, witnesses = body_bounds(mask, width, LAYOUT['cell_px'], LAYOUT['columns'], frame)
        assert_bounds(packed[frame], bounds[frame], witnesses, f'frame {frame} {name} WGSL vs JSON')


@pytest.mark.parametrize('untouched_g', [1, 3, 4, 12, 20, 28, 133, 141])
def test_generator_ignores_outline_and_fur_fields(monkeypatch, untouched_g):
    # Exercise the actual generator against a tiny atlas. All ignored fields sit
    # outside the paint bounds; accepting even one moves an edge. Cell 1 has no paint.
    # Keep temporary outputs in the lane, with no writes to shipped assets.
    import tempfile
    scratch = tempfile.mkdtemp(dir=ROOT/'.lane')
    root = Path(scratch)
    (root/'art').mkdir()
    (root/'src').mkdir()
    layout = {'size_px': [24, 12], 'cell_px': [12, 12], 'columns': 2,
              'animations': [{'first': 0, 'frames': 2}]}
    (root/'art/atlas-layout.json').write_text(json.dumps(layout))
    mask = bytearray(24*12*4)

    def put(x, y, rgba):
        q = (y*24+x)*4
        mask[q:q+4] = bytes(rgba)

    # Upper G bits are form lightness, and R can include underlying-body bit 4.
    put(4, 4, (1, 249, 0, 0))
    put(7, 7, (17, 1, 255, 255))
    for offset in (0, 12):
        for x, y in ((0, 0), (11, 0), (0, 11), (11, 11)):
            put(offset+x, y, (0, untouched_g, 255, 255))
    # Painted head, legs (including underlying body), and tail stay excluded.
    for x, region in enumerate((0, 2, 3)):
        put(x+1, 1, (17, region, 255, 255))
    monkeypatch.setattr(subprocess, 'check_output', lambda *args, **kwargs: bytes(mask))
    fake_art = types.ModuleType('make_cat')
    fake_art.head_anchors = lambda: [None, None]
    monkeypatch.setitem(sys.modules, 'make_cat', fake_art)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    monkeypatch.setattr(sys, 'dont_write_bytecode', True)
    source = (ROOT/'scripts/chonk-bounds.py').read_text()
    exec(compile(source, 'chonk-bounds.py', 'exec'),
         {'__file__': str(root/'scripts/chonk-bounds.py')})
    generated = json.loads((root/'src/chonk-bounds.json').read_text())
    assert generated == [[2, 2, 9, 9], [0, 0, 0, 0]], (
        f'outline/fur G={untouched_g}: frame 0 paint texels (4, 4), (7, 7); '
        f'frame 1 has no paint; got {generated}')
    assert wgsl_bounds(root/'src/chonk-bounds.wgsl') == generated
