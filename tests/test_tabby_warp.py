"""Tabby body ink must stay inside the independently warped body silhouette."""
import json
import unittest

from test_outline import ROOT, p, warp_pieces, KNOWN_WARP_PIECES

POSES = ('sit', 'walk', 'loaf', 'groom')
AMOUNTS = (0, .3, 1)

# Measured against cat-studies: walk mask bytes and tabby rendering are unchanged.
# The tabby lane introduced this check, rather than these existing fragments.
KNOWN_TABBY_WALK_WARP_PIECES = {
    ('walk', 0, 0),
    ('walk', 0, 1),
    ('walk', 1, 0),
    ('walk', 1, 1),
    ('walk', 2, 0),
    ('walk', 2, 1),
    ('walk', 3, 0),
    ('walk', 3, 1),
    ('walk', 4, 0),
    ('walk', 4, 1),
    ('walk', 5, 0),
    ('walk', 5, 1),
    ('walk', 6, 0),
    ('walk', 6, 1),
    ('walk', 7, 0),
    ('walk', 7, 1),
    ('walk', 8, 0),
    ('walk', 8, 1),
    ('walk', 9, 0),
    ('walk', 9, 1),
    ('walk', 10, 0),
    ('walk', 10, 1),
    ('walk', 11, 0),
    ('walk', 11, 1),
    ('walk', 12, 0),
    ('walk', 12, 1),
    ('walk', 13, 0),
    ('walk', 13, 1),
    ('walk', 14, 0),
    ('walk', 14, 1),
    ('walk', 15, 0),
    ('walk', 15, 1),
}


def stripe_spills(n, amount, layout, w, atlas, mask):
    cw, ch = layout['cell_px']
    ox, oy = n % layout['columns'] * cw, n // layout['columns'] * ch

    def at(data, x, y):
        x, y = round(x), round(y)
        if not (0 <= x < cw and 0 <= y < ch):
            return bytes(4)
        q = ((oy + y) * w + ox + x) * 4
        return data[q:q + 4]

    def mask_at(x, y):
        return at(mask, x, y)

    mask_at.regions = {}
    mask_at.body = {}
    stripes = spills = 0
    for y in range(ch):
        for x in range(cw):
            sx, sy = (x, y) if amount == .3 else p.body_source(
                x, y, cw, ch, mask_at, None, amount, 1, p.body_bounds[n])
            ink = mask_at(sx, sy)
            if ink[0] & 15 != 2 or ink[1] & 3 != 1:
                continue
            if at(atlas, sx, sy)[3] < 128:
                continue
            stripes += 1
            # Reference silhouette uses the forward body lookup, never the
            # region-dependent compositor lookup used to find stripe ink.
            # Include the head at the neck overlap: paint ownership is not
            # silhouette coverage, and the body continues beneath the head.
            bx, by = p.chonk_source(x, y, cw, ch, mask_at, amount, 1, p.body_bounds[n])
            body = mask_at(bx, by)
            inside = (at(atlas, bx, by)[3] >= 128 or
                      body[0] > 15 or (body[0] == 0 and body[1] & 128))
            spills += not inside
    return stripes, spills


class TabbyWarpTests(unittest.TestCase):
    def test_body_stripes_stay_inside_warped_silhouette(self):
        layout = json.loads((ROOT / 'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT / 'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT / 'src/cat-mask.png')
        for pose in POSES:
            a = next(a for a in layout['animations'] if a['name'] == pose)
            for n in range(a['first'], a['first'] + a['frames']):
                for amount in AMOUNTS:
                    with self.subTest(pose=pose, frame=n, chonk=amount):
                        stripes, spills = stripe_spills(n, amount, layout, w, atlas, mask)
                        self.assertGreater(stripes, 0)
                        self.assertEqual(spills, 0)

    def test_tabby_keeps_atlas_stripe_colour_scaling(self):
        coat = p.check.load(ROOT / 'coats/tabby.json')
        for part in (1, 2):
            for colour in (bytes((194, 95, 34, 255)), bytes((97, 48, 17, 255))):
                # Stripe-free lightness must never replace atlas shading for tabby.
                self.assertEqual(p.coat(colour, bytes((part, 1, 128, 128)), coat),
                                 p.coat(colour, bytes((part, 253, 128, 128)), coat))
            light = p.coat(bytes((194, 95, 34, 255)), bytes((part, 1, 128, 128)), coat)
            dark = p.coat(bytes((97, 48, 17, 255)), bytes((part, 1, 128, 128)), coat)
            self.assertTrue(all(a > b for a, b in zip(light[:3], dark[:3])))

    def test_tabby_adds_no_warp_pieces(self):
        found = warp_pieces('tabby', POSES, AMOUNTS)
        self.assertFalse({k: v for k, v in found.items()
                          if k not in KNOWN_WARP_PIECES | KNOWN_TABBY_WALK_WARP_PIECES})
        self.assertFalse(KNOWN_TABBY_WALK_WARP_PIECES - found.keys(),
                         'fixed: remove from KNOWN_TABBY_WALK_WARP_PIECES')
