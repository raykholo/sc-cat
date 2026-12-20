"""Byte contract in docs/coat-mask.md, checked against the shipped mask."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('doc_mask_image', ROOT/'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)


@pytest.fixture(scope='module')
def mask():
    w, h, data = image.read(ROOT/'src/cat-mask.png')
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    assert [w, h] == layout['size_px']
    assert (w, h) == image.read(ROOT/'src/cat-atlas.png')[:2]
    return w, h, data, layout


def belly_cell(x, y, layout):
    """Reserved cells 211-214 (Persian belly field) and 215 (head anchors)."""
    cw, ch = layout['cell_px']
    return 211 <= y // ch * layout['columns'] + x // cw <= 215


def check_anchors(mask):
    """Cell 215: one RGBA head anchor per animation cell along its first row, zero elsewhere."""
    w, _, data, layout = mask
    cw, ch = layout['cell_px']
    cell = 215
    ox, oy = cell % layout['columns'] * cw, cell // layout['columns'] * ch
    rows = [bytes(data[((oy+y)*w+ox)*4:((oy+y)*w+ox+cw)*4]) for y in range(ch)]
    assert not any(b for row in rows[1:] for b in row), 'head anchor cell beyond its first row'
    heads = [rows[0][i*4:i*4+4] for i in range(cw)]
    assert sum(1 for t in heads if t[3]) >= 24, 'too few head anchors'


def check_belly(mask):
    w, _, data, layout = mask
    cw, ch = layout['cell_px']
    packed = bytearray()
    for cell in range(211, 215):
        ox, oy = cell % layout['columns'] * cw, cell // layout['columns'] * ch
        for y in range(ch):
            q = ((oy+y)*w+ox)*4
            packed.extend(data[q:q+cw*4])
    used = 24*110*cw
    assert not any(packed[used:]), 'unused belly-field padding'
    for frame in range(32):
        start, rows = (frame*90, 90) if frame<24 else (2160+(frame-24)*60, 60)
        field = packed[start*cw:(start+rows)*cw]
        assert any(field), f'missing belly field {frame}'
        # The generator leaves a one-pixel cell border; y=164 is padding.
        assert not any(field[-cw:])
        assert not any(field[::cw]) and not any(field[cw-1::cw])


def test_byte_fields(mask):
    w, _, data, layout = mask
    check_belly(mask)
    check_anchors(mask)
    wrong = []
    counts = {'paint': 0, 'under': 0, 'outline': 0, 'fur': 0, 'ring': 0}
    for q in range(0, len(data), 4):
        if belly_cell(q//4 % w, q//4//w, layout):
            continue
        r, g, b, a = data[q:q+4]
        reason = None
        if r:
            counts['paint'] += 1
            if not 1 <= r & 15 <= 8 or r & ~31:
                reason = 'R material or reserved bits'
            elif r & 16 and g & 3 != 2:
                reason = 'R body-underlay flag outside leg paint'
            # G bits 2–7 are lightness here, including bit 2.
            assert 0 <= g >> 2 <= 63
            assert 0 <= g & 3 <= 3
            assert 0 <= b <= 255 and 0 <= a <= 255
            counts['under'] += bool(r & 16)
        else:
            counts['outline'] += bool(g & 4)
            counts['fur'] += bool(b)
            counts['ring'] += bool(a)
            if g & 96:
                reason = 'untouched G reserved bits 5–6'
            elif not g & 4 and g & 24:
                reason = 'outline region without outline flag'
            elif b and g & 3 not in (1, 3):
                reason = 'fur distance without body/tail region'
            elif g & 3 == 2:
                reason = 'untouched fur region is leg'
            if b:
                assert -4.96875 <= 3 - b / 32 <= 2.96875
        if reason and len(wrong) < 12:
            wrong.append((q//4 % w, q//4//w, (r, g, b, a), reason))
    assert not wrong, wrong
    assert all(counts.values()), counts


def test_no_tail_cut_leg_slivers(mask):
    """8-connected leg paint plus labelled outline, independently of the generator."""
    w, h, data, layout = mask
    check_belly(mask)
    cw, ch = layout['cell_px']
    wrong = []
    for oy in range(0, h, ch):
        for ox in range(0, w, cw):
            if belly_cell(ox, oy, layout):
                continue
            regions, painted = {}, set()
            for y in range(ch):
                for x in range(cw):
                    q = ((oy+y)*w+ox+x)*4
                    r, g = data[q:q+2]
                    if r:
                        regions[x, y] = g & 3
                        painted.add((x, y))
                    elif g & 4:
                        regions[x, y] = g >> 3 & 3
            unseen = {p for p, region in regions.items() if region == 2}
            while unseen:
                start = unseen.pop()
                todo = [start]
                size, tail, body = 0, False, False
                while todo:
                    x, y = todo.pop()
                    size += (x, y) in painted
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            p = x+dx, y+dy
                            region = regions.get(p)
                            tail |= region == 3
                            body |= region == 1 and p in painted
                            if p in unseen:
                                unseen.remove(p)
                                todo.append(p)
                if size < 40 and tail and not body:
                    wrong.append((ox//cw, oy//ch, start, size))
    assert not wrong, f'leg slivers (cell column, row, local start, paint count): {wrong[:12]}'
