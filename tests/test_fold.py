"""Fold ears follow the head rig in every animation and at every girth."""
import json
import math
import unittest
from unittest.mock import patch
from test_outline import ROOT, p, warp_pieces


class FoldTests(unittest.TestCase):
    def test_house_ears_do_not_show_behind_fold(self):
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        coat = p.check.load(ROOT/'coats/scottish-fold.json')
        cw, ch = layout['cell_px']
        for a in layout['animations']:
            if a['name'] == 'persian_head':
                continue
            for n in range(a['first'], a['first']+a['frames']):
                for amount in (0, .3, 1):
                    # A marker in the actual compositor detects sampled ear-inner texels,
                    # even where coat colouring normally hides the house ear's pink ink.
                    def marker(c, m, file):
                        return bytes((255, 0, 255, c[3])) if m[0]&15 == 8 else bytes((0, 0, 0, c[3]))
                    with patch.object(p, 'coat', marker):
                        raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                    q = ((215//layout['columns']*ch)*w+215%layout['columns']*cw+n)*4
                    head = mask[q:q+4]
                    def at(x, y):
                        x, y = round(x), round(y)
                        if not (0 <= x < cw and 0 <= y < ch):
                            return bytes(4)
                        q = ((n//layout['columns']*ch+y)*w+n%layout['columns']*cw+x)*4
                        return mask[q:q+4]
                    at.fold_head = head
                    leaks = []
                    for i in range(cw*ch):
                        if raw[i*4:i*4+3] != bytes((255, 0, 255)) or raw[i*4+3] < 128:
                            continue
                        x, y = i % cw, i // cw
                        # Pink mouth and tongue ink also uses part 8. Only the
                        # upper head is ear ink; the head rig distinguishes them.
                        hx, hy, turn, scale = head
                        angle = turn*math.tau/256
                        local_y = ((y-hy)*math.cos(angle)-(x-hx)*math.sin(angle))*64/max(scale, 1)
                        if local_y >= -6:
                            continue
                        if p.breed_source(x, y, cw, ch, at, 'scottish-fold') == (x, y):
                            leaks.append((x, y))
                    self.assertFalse(leaks, (a['name'], n, amount, leaks[:8]))

    def test_outline_piece_ratchet(self):
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        poses = [a['name'] for a in layout['animations'] if a['name'] != 'persian_head']
        found = warp_pieces('scottish-fold', poses, (0, .3, 1))
        known = json.loads((ROOT/'tests/fold-warp-pieces.json').read_text())
        self.assertEqual(set(found), {tuple(row) for row in known}, str(found))


if __name__ == '__main__':
    unittest.main()
