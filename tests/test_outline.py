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


def warp_pieces(name, poses, amounts, frames=None):
    """Pieces at each chonk amount that the unwarped render (chonk 0.3) does not have: whiskers and other
    strokes drawn apart from the body are pieces in the art itself and are left out."""
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
    _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
    width = layout['cell_px'][0]
    coat = p.check.load(ROOT/f'coats/{name}.json')
    found = {}
    for pose in poses:
        a = next(a for a in layout['animations'] if a['name'] == pose)
        for n in range(a['first'], a['first']+a['frames']):
            if frames is not None and n not in frames:
                continue
            base = sorted(components(p.frame(coat, n, w, atlas, mask, layout, .3), width), key=len, reverse=True)
            art = {i for g in base[1:] for i in g}
            for amount in amounts:
                groups = sorted(components(p.frame(coat, n, w, atlas, mask, layout, amount), width), key=len, reverse=True)
                new = [g for g in groups[1:] if not art.intersection(g)]
                if new:
                    found[pose, n, amount] = ', '.join(
                        f'{len(g)} px at x {min(i % width for i in g)}-{max(i % width for i in g)}, '
                        f'y {min(i // width for i in g)}-{max(i // width for i in g)}' for g in new[:3])
    return found


# Warp pieces the lean, grow, and groom-paw warps left before outline ownership; each fix removes its rows.
# Only these may remain, and none may be added.
KNOWN_WARP_PIECES = {
    ('sit', 45, 0.0),
    ('sit', 47, 0.0),
    ('sit', 53, 0.0),
    ('sit', 54, 0.0),
    ('groom', 67, 0.0),
    ('groom', 67, 1.0),
    ('groom', 69, 1.0),
    ('groom', 70, 0.6),
    ('groom', 71, 0.0),
    ('groom', 71, 0.6),
    ('groom', 71, 1.0),
    ('groom', 72, 0.0),
    ('groom', 72, 1.0),
    ('groom', 73, 0.0),
    ('groom', 73, 1.0),
    ('groom', 74, 0.0),
    ('groom', 74, 0.6),
    ('groom', 74, 1.0),
    ('groom', 75, 1.0),
}


# Persian pieces relative to the same frame at unwarped chonk 0.3.
# Measured at 0, 0.3 and 1; remove entries whenever mask repairs fix them.
PERSIAN_OTHER_POSES = ('stalk', 'pounce', 'pounce_push', 'stretch', 'nap', 'side', 'corner')
KNOWN_PERSIAN_OTHER_WARP_PIECES = {
    ('stalk', 24, 0),
    ('stalk', 25, 0),
    ('stalk', 26, 0),
    ('stalk', 27, 0),
    ('stalk', 28, 0),
    ('stalk', 29, 0),
    ('stalk', 30, 0),
    ('stalk', 31, 0),
    ('stalk', 27, 1),
    ('pounce', 32, 0),
    ('pounce', 33, 0),
    ('pounce', 37, 0),
    ('pounce', 38, 0),
    ('pounce', 39, 0),
    ('pounce', 40, 0),
    ('pounce', 41, 0),
    ('pounce', 42, 0),
    ('pounce', 43, 0),
    ('pounce', 32, 1),
    ('pounce', 34, 1),
    ('pounce', 37, 1),
    ('pounce_push', 93, 0),
    ('pounce_push', 93, 1),
    ('stretch', 76, 0),
    ('stretch', 77, 0),
    ('stretch', 78, 0),
    ('stretch', 79, 0),
    ('stretch', 80, 0),
    ('stretch', 81, 0),
    ('stretch', 82, 0),
    ('stretch', 83, 0),
    ('stretch', 79, 1),
    ('stretch', 80, 1),
    ('stretch', 81, 1),
    ('stretch', 82, 1),
    ('nap', 86, 0),
    ('nap', 87, 0),
    ('nap', 88, 0),
    ('nap', 89, 0),
    ('nap', 90, 0),
    ('nap', 91, 0),
    ('nap', 92, 0),
    ('corner', 110, 0),
    ('corner', 111, 0),
    ('corner', 112, 0),
    ('corner', 110, 1),
    ('corner', 111, 1),
    ('corner', 112, 1),
}


FOOD_POSES = ('eat', 'happy', 'lookup', 'treat', 'bowl', 'bat', 'watch', 'flick',
              'peer', 'duck', 'tail_up', 'peek')
# Measured before excluding prop cells from the coat mask: 40 default and 18 Persian rows.
# The two lean treat rows per coat are fixed; remove other rows as their data improves.
KNOWN_FOOD_WARP_PIECES = {
    'default': {
        ('bat', 157, 0),
        ('bat', 158, 0),
        ('bat', 158, 0.6),
        ('bat', 158, 1),
        ('bat', 159, 0.6),
        ('bat', 159, 1),
        ('bat', 160, 0),
        ('bat', 160, 0.6),
        ('bat', 160, 1),
        ('duck', 144, 0),
        ('duck', 145, 0),
        ('duck', 146, 1),
        ('eat', 167, 0),
        ('eat', 167, 0.6),
        ('eat', 167, 1),
        ('eat', 168, 0),
        ('eat', 168, 0.6),
        ('eat', 168, 1),
        ('eat', 169, 0),
        ('eat', 169, 0.6),
        ('eat', 169, 1),
        ('flick', 164, 0),
        ('flick', 165, 0),
        ('happy', 170, 0),
        ('happy', 171, 0),
        ('lookup', 174, 0),
        ('peer', 140, 0),
        ('peer', 140, 0.6),
        ('peer', 140, 1),
        ('peer', 141, 0),
        ('peer', 141, 0.6),
        ('peer', 141, 1),
        ('peer', 142, 0),
        ('peer', 142, 0.6),
        ('peer', 142, 1),
        ('watch', 161, 0),
        ('watch', 162, 0),
        ('watch', 163, 0),
    },
    'persian': {
        ('bat', 158, 0),
        ('bat', 158, 0.6),
        ('bat', 158, 1),
        ('duck', 144, 0),
        ('duck', 147, 1),
        ('eat', 167, 0),
        ('eat', 167, 1),
        ('eat', 168, 0),
        ('eat', 168, 1),
        ('eat', 169, 0),
        ('eat', 169, 1),
        ('flick', 165, 0),
        ('happy', 171, 0),
        ('peer', 140, 0),
        ('peer', 141, 0),
        ('peer', 142, 0),
    },
}


class OutlineTests(unittest.TestCase):
    def test_outline_colour_every_coat_and_pose(self):
        """Opaque dark silhouette texels should use the shared brown ink.

        Ignore faint coverage and bright fur: those are blends with the background,
        rather than outline-weight samples. Report cell coordinates for review.
        """
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        width, height = layout['cell_px']
        ink = (74, 38, 20)
        failures = []
        for path in sorted((ROOT/'coats').glob('*.json')):
            if path.name == 'coat.schema.json':
                continue
            coat = p.check.load(path)
            for animation in layout['animations']:
                if animation['name'] in ('treat', 'bowl'):
                    continue  # Props have their own ink.
                n = animation['first']
                for amount in (0, .3, 1):
                    raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                    bad = []
                    for y in range(1, height-1):
                        for x in range(1, width-1):
                            i = (y*width+x)*4
                            r, g, b, a = raw[i:i+4]
                            if a < 240 or max(r, g, b) > 170 or .2126*r+.7152*g+.0722*b > 105:
                                continue
                            if not any(raw[((y+dy)*width+x+dx)*4+3] < 128
                                       for dx, dy in ((-1,0),(1,0),(0,-1),(0,1))):
                                continue
                            if max(abs(c-k) for c, k in zip((r,g,b), ink)) > 40:
                                bad.append((x, y, r, g, b))
                    if bad:
                        failures.append(f'{path.stem} {animation["name"]} frame {n} chonk {amount}: '
                                        f'{len(bad)} texels; {bad[:3]}')
        self.assertFalse(failures, '\n'+'\n'.join(failures))

    def test_lean_tail_root_is_closed(self):
        from tail_root import contacts, join_pixels
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        width, height = layout['cell_px']
        checked = 0
        for animation in layout['animations']:
            for n in range(animation['first'], animation['first']+animation['frames']):
                joins = contacts(mask, w, layout, n, atlas)
                if not joins:
                    continue
                checked += 1
                points = join_pixels(p, joins, width, height, 0, p.body_bounds[n])
                for name in ('default', 'tuxedo', 'persian'):
                    raw = p.frame(p.check.load(ROOT/f'coats/{name}.json'), n, w,
                                  atlas, mask, layout, 0)
                    gaps = [(x, y) for x, y in points if raw[(y*width+x)*4+3] < ALPHA]
                    self.assertFalse(gaps, f'{name} {animation["name"]} frame {n}: {gaps[:10]}')
        self.assertGreater(checked, 0, 'mask must contain tail/body contacts')

    def test_reduced_motion_still_adds_no_pieces(self):
        # cat-still.wgsl selects NAP.x + 2, the fully curled cell, for every coat.
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        nap = next(a for a in layout['animations'] if a['name'] == 'nap')
        still = nap['first'] + 2
        for path in sorted((ROOT/'coats').glob('*.json')):
            if path.name == 'coat.schema.json':
                continue
            with self.subTest(coat=path.stem):
                self.assertFalse(warp_pieces(path.stem, ('nap',), (0, .6, 1), frames=(still,)))


    # Known faults, each fixed by its own change; remove the marker with the fix (an unexpected pass fails).
    def test_lean_sit_tail_tip_leaves_no_paw_speck(self):
        # The tail is drawn across the front paw; the cut-off paw tip now leans with the tail.
        for name in ('default', 'tuxedo', 'calico'):
            found = {k: v for k, v in warp_pieces(name, ('sit',), (0,)).items() if k not in KNOWN_WARP_PIECES}
            self.assertFalse(found, f'{name}: {found}')

    def test_lean_and_grow_add_no_pieces(self):
        found = warp_pieces('default', ('sit', 'loaf', 'groom'), (0, .6, 1))
        added = {k: v for k, v in found.items() if k not in KNOWN_WARP_PIECES}
        self.assertFalse(added, '\n'+'\n'.join(f'{k}: {v}' for k, v in sorted(added.items())))
        gone = sorted(KNOWN_WARP_PIECES - found.keys())
        self.assertFalse(gone, f'fixed, remove from KNOWN_WARP_PIECES: {gone}')

    def test_persian_other_poses_add_no_pieces(self):
        found = warp_pieces('persian', PERSIAN_OTHER_POSES, (0, .3, 1))
        added = {k: v for k, v in found.items() if k not in KNOWN_PERSIAN_OTHER_WARP_PIECES}
        self.assertFalse(added, str(added))
        gone = sorted(KNOWN_PERSIAN_OTHER_WARP_PIECES - found.keys())
        self.assertFalse(gone, f'fixed, remove from KNOWN_PERSIAN_OTHER_WARP_PIECES: {gone}')

    def test_tree_and_prop_warps_add_no_pieces(self):
        # Baseline measurements are retained for review; this smaller list is the ratchet.
        known = json.loads((ROOT/'tests/tree-warp-after.json').read_text())
        for name in ('default', 'persian'):
            found = warp_pieces(name, ('yarn', 'thread', 'toy', 'side', 'corner', 'nook', 'tbat'), (0, .6, 1))
            expected = {tuple(row[:3]) for row in known[name]}
            self.assertFalse(found.keys() - expected, f'{name}: new pieces: {found.keys() - expected}')
            self.assertFalse(expected - found.keys(), f'{name}: fixed, remove from tree ratchet: {expected - found.keys()}')

    def test_food_and_attention_warp_piece_ratchet(self):
        for name, known in KNOWN_FOOD_WARP_PIECES.items():
            found = warp_pieces(name, FOOD_POSES, (0, .6, 1))
            self.assertEqual(set(found), known, f'{name}: {found}')

    def test_props_stay_at_their_unwarped_pixels(self):
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        for name in ('default', 'persian'):
            coat = p.check.load(ROOT/f'coats/{name}.json')
            for pose in ('treat', 'bowl'):
                a = next(a for a in layout['animations'] if a['name'] == pose)
                for n in range(a['first'], a['first']+a['frames']):
                    base = p.frame(coat, n, w, atlas, mask, layout, .3)
                    for amount in (0, .6, 1):
                        self.assertEqual(p.frame(coat, n, w, atlas, mask, layout, amount),
                                         base, (name, pose, n, amount))

    def test_persian_walks_in_one_piece(self):
        found = warp_pieces('persian', ('walk', 'run', 'look_up'), (0, .3, 1))
        self.assertFalse(found, found)


if __name__ == '__main__':
    unittest.main()
