#!/usr/bin/env python3
"""Retired host breed choices must render the house cat."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class BreedFallbackTests(unittest.TestCase):
    def test_retired_coats_load_as_house(self):
        self.assertEqual(p.check.SCHEMA['properties']['breed']['enum'],
                         ['house', 'persian', 'scottish-fold'])
        with tempfile.TemporaryDirectory(dir=ROOT/'.lane') as scratch:
            path = Path(scratch)/'coat.json'
            for breed in ('lion', 'tiger'):
                path.write_text(json.dumps(dict(p.DEFAULT, breed=breed)))
                self.assertEqual(p.check.load(path), dict(p.DEFAULT, breed='house'))

    def test_retired_host_choices_render_house(self):
        w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
        _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
        layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
        n = next(a['first'] for a in layout['animations'] if a['name'] == 'sit')
        for amount in (0, .3, 1):
            expected = p.frame(dict(p.DEFAULT, breed='house'), n, w, atlas, mask, layout, amount)
            for breed in ('lion', 'tiger'):
                self.assertEqual(p.frame(dict(p.DEFAULT, breed=breed), n, w, atlas, mask, layout, amount), expected)

    def test_shader_accepts_only_supported_shape_ids(self):
        shader = (ROOT/'src/coat.wgsl').read_text()
        self.assertIn('if breed != 1. && breed != 2. { return fuv; }', shader)
        self.assertIn('if settings.z == 0. || settings.y != 1. { return c; }', shader)
        self.assertNotIn('== 3.', shader)
        self.assertNotIn('== 4.', shader)


if __name__ == '__main__':
    unittest.main()
