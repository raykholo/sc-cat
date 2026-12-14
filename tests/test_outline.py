#!/usr/bin/env python3
"""Every checked frame must be one eight-connected piece of clearly visible pixels (alpha >= ALPHA).

Faint antialiased fringe is left out, so a stray speck or a broken outline joined to the body only by
near-transparent pixels still counts as a separate piece."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


ALPHA = 128


def components(raw, width):
    remaining = {i for i, a in enumerate(raw[3::4]) if a >= ALPHA}
    groups = []
    while remaining:
        todo = [remaining.pop()]
        group = []
        while todo:
            i = todo.pop()
            group.append(i)
            x, y = i % width, i // width
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if not 0 <= x+dx < width or y+dy < 0:
                        continue
                    j = (y+dy)*width+x+dx
                    if j in remaining:
                        remaining.remove(j)
                        todo.append(j)
        groups.append(group)
    return groups


def failures(names, poses, amounts):
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
    _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
    found = []
    for name in names:
        coat = p.check.load(ROOT/f'coats/{name}.json')
        for pose in poses:
            a = next(a for a in layout['animations'] if a['name'] == pose)
            for n in range(a['first'], a['first']+a['frames']):
                for amount in amounts:
                    raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                    groups = sorted(components(raw, layout['cell_px'][0]), key=len, reverse=True)
                    if len(groups) != 1:
                        p.image.write(ROOT/f'.lane/outline-{name}-{n}-{amount}.png', *layout['cell_px'], raw)
                        parts = []
                        for g in groups[1:4]:
                            xs = [i % layout['cell_px'][0] for i in g]
                            ys = [i // layout['cell_px'][0] for i in g]
                            parts.append(f'{len(g)} px at x {min(xs)}-{max(xs)}, y {min(ys)}-{max(ys)}')
                        found.append(f'{name} {pose} frame {n} chonk {amount}: {len(groups)} pieces; ' + '; '.join(parts))
    return found


class OutlineTests(unittest.TestCase):
    # Known faults, each fixed by its own change; remove the marker with the fix (an unexpected pass fails).
    @unittest.expectedFailure
    def test_lean_house_cat_sits_in_one_piece(self):
        found = failures(('default', 'tuxedo', 'calico'), ('sit', 'loaf', 'groom'), (0,))
        self.assertFalse(found, '\n'+'\n'.join(found))

    @unittest.expectedFailure
    def test_persian_walks_in_one_piece(self):
        found = failures(('persian',), ('walk', 'run', 'look_up'), (0, .3, 1))
        self.assertFalse(found, '\n'+'\n'.join(found))


if __name__ == '__main__':
    unittest.main()
