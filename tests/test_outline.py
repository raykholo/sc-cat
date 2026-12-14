#!/usr/bin/env python3
"""All moving silhouettes must be a single eight-connected component."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def components(raw, width):
    remaining = {i for i, a in enumerate(raw[3::4]) if a}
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


class OutlineTests(unittest.TestCase):
    def test_connected_frames(self):
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        failures = []
        for names, poses, amounts in (
            (('default', 'tuxedo', 'calico'), ('sit', 'loaf', 'groom'), (0,)),
            (('persian',), ('walk', 'run', 'look_up'), (0, .3, 1)),
        ):
            for name in names:
                coat = p.check.load(ROOT/f'coats/{name}.json')
                for pose in poses:
                    a = next(a for a in layout['animations'] if a['name'] == pose)
                    for n in range(a['first'], a['first']+a['frames']):
                        for amount in amounts:
                            raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                            p.image.write(ROOT/f'.lane/outline-{name}-{n}-{amount}.png', *layout['cell_px'], raw)
                            groups = components(raw, layout['cell_px'][0])
                            if len(groups) != 1:
                                print(name, pose, n, amount, sorted(map(len, groups), reverse=True), flush=True)
                                failures.append(f'{name} {pose} frame {n} chonk {amount}: {len(groups)} components ({sorted(map(len, groups), reverse=True)})')
        self.assertFalse(failures, '\n'+'\n'.join(failures))


if __name__ == '__main__':
    unittest.main()
