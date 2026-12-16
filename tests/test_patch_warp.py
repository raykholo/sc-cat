"""Markings must remain inside the same warped silhouette as the house coat."""
import json
import unittest

from test_outline import ROOT, p


class PatchWarpTests(unittest.TestCase):
    def test_markings_stay_inside_warped_silhouette(self):
        layout = json.loads((ROOT / 'art/atlas-layout.json').read_text())
        w, _, atlas = p.image.read(ROOT / 'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT / 'src/cat-mask.png')
        default = p.check.load(ROOT / 'coats/default.json')
        coats = {name: p.check.load(ROOT / f'coats/{name}.json')
                 for name in ('calico', 'tuxedo')}
        measured = {name: 0 for name in coats}
        for pose in ('sit', 'walk', 'loaf', 'groom'):
            animation = next(a for a in layout['animations'] if a['name'] == pose)
            for n in range(animation['first'], animation['first'] + animation['frames']):
                for amount in (0, .3, 1):
                    silhouette = p.frame(default, n, w, atlas, mask, layout, amount)
                    for name, coat in coats.items():
                        with self.subTest(coat=name, pose=pose, frame=n, chonk=amount):
                            raw = p.frame(coat, n, w, atlas, mask, layout, amount)
                            outside = 0
                            for i in range(0, len(raw), 4):
                                # Count recoloured texels, including antialiased edges.
                                if raw[i:i+3] != silhouette[i:i+3] and raw[i+3]:
                                    measured[name] += 1
                                    outside += raw[i+3] > silhouette[i+3]
                            self.assertEqual(outside, 0, 'patch texels outside warped silhouette')
                            self.assertEqual(raw[3::4], silhouette[3::4])
        for name, count in measured.items():
            self.assertGreater(count, 0, f'{name} measurement must include visible markings')

