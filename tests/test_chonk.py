#!/usr/bin/env python3
"""Chonk must preserve a continuous silhouette and its ground and cell anchors."""
import importlib.util
from pathlib import Path
import sys
import unittest
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class ChonkTests(unittest.TestCase):
    def test_lean_keeps_leg_join_heights(self):
        for bounds in p.body_bounds:
            for amount in (0, .15):
                for x in range(256):
                    for y in (bounds[1], bounds[3], 100, 140, 156):
                        self.assertAlmostEqual(p.chonk_source(x,y,255,165,None,amount,1,bounds)[1],y)

    def test_max_keeps_legs_in_front_at_original_height(self):
        leg = lambda x,y: bytes((1,2,100,100))
        for bounds in p.body_bounds:
            for y in (100,120,140,156):
                self.assertEqual(p.chonk_source(120,y,255,165,leg,1,1,bounds)[1],y)

    def test_anchors_and_continuity_in_every_cell(self):
        for bounds in p.body_bounds:
            for amount in (0, .15, .3, .65, 1):
                def warp(x, y, mask=lambda x,y: bytes(4)):
                    return p.chonk_source(x,y,255,165,mask,amount,1,bounds)
                self.assertAlmostEqual(warp(0,156)[0],0)
                self.assertAlmostEqual(warp(255,156)[0],255)
                previous = -1
                for x in range(256):
                    sx,sy = warp(x,156)
                    self.assertAlmostEqual(sy,156)
                    self.assertGreater(sx,previous)
                    previous = sx
                # Lean keeps its continuous original warp; max layers legs.
                if amount > .3:
                    continue
                for mask in (bytes((1,1,100,100)), bytes((1,2,100,100)), bytes((1,0,100,100))):
                    self.assertEqual(warp(100,100),warp(100,100,lambda x,y: mask))

if __name__ == '__main__':
    unittest.main()
