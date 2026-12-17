#!/usr/bin/env python3
"""Small CPU mirror of placement; coordinates are view points, y increases down.

This checks placement geometry; animation timing and GPU rendering need host CI. Keep the
named mirrors in step with the shaders when changing placement rules.
"""
import json
from pathlib import Path

import argparse
parser = argparse.ArgumentParser()
parser.add_argument('--chonk', type=float, choices=(0, .3, 1), default=.3)
parser.add_argument("--breed", choices=("house","persian","scottish-fold"), default="house")
parser.add_argument('--size', type=float, default=1.0)
args = parser.parse_args()
chonk = args.chonk
# Chonk only changes samples inside the fixed cell, never placement geometry.
print(f'placement breed={args.breed} chonk={chonk}: fixed cell and ground anchors')

ROOT = Path(__file__).resolve().parent.parent
GROUND = json.loads((ROOT / 'art/atlas-layout.json').read_text())['ground_y_pt']


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


class Placement:
    def __init__(self, fixture):
        self.width, self.height = fixture['view']
        self.k = clamp(fixture['scale'], .25, 1.5)*args.size
        self.edges = fixture['edges'][:16]
        self.half = 170 * self.k / 2

    def cat_y(self):
        # src/cat-space.wgsl: cat_y
        bottom = self.height
        for _, (x, y, w, h) in self.edges:
            if x + w > self.width - 170*self.k - 16 and y > self.height*.5 and w > self.width*.5:
                bottom = min(bottom, y)
        return max(0, bottom - GROUND*self.k)

    def free_at(self, x):
        # src/cat-space.wgsl: free_at
        y = self.cat_y()
        paws = y + GROUND*self.k
        if x-self.half < 0 or x+self.half > self.width or 110*self.k+8 > self.height:
            return False
        return not any(x+self.half > rx-8 and x-self.half < rx+w+8
                       and paws > ry+1 and y < ry+h+8
                       for _, (rx, ry, w, h) in self.edges)

    def free_spot(self, beside):
        # src/cat-space.wgsl: free_spot (candidate order matters)
        right = self.width-self.half-8
        if self.free_at(right):
            return right
        if beside:
            for _, (x, y, w, h) in self.edges:
                if y < self.cat_y()+GROUND*self.k and y+h > self.cat_y():
                    for spot in (x-8.5-self.half, x+w+8.5+self.half):
                        if self.free_at(spot):
                            return spot
        candidates = [self.width*.5, self.half+.5, self.width-self.half-.5]
        for _, (x, y, w, h) in self.edges:
            candidates.extend((x-8.5-self.half, x+w+8.5+self.half))
        return next((x for x in candidates if self.free_at(x)), -1)

    def floor_obstacle(self, x, next_x):
        # src/cat-space.wgsl: floor_obstacle (lives here, not cat-climb)
        paws = self.cat_y()+GROUND*self.k
        hit, near = None, 1e9
        half = self.half+8
        for kind, r in self.edges:
            rx, ry, w, h = r
            if kind > 3 or w <= 0 or h <= 0 or paws <= ry+1 or ry+h <= self.cat_y():
                continue
            if max(x, next_x)+half <= rx or min(x, next_x)-half >= rx+w:
                continue
            d = abs(x-clamp(x, rx-half, rx+w+half))
            if d < near:
                hit, near = r, d
        return hit

    def floor_cross(self, x, next_x):
        # src/cat-climb.wgsl: floor_cross; return phase 14/11/12/13 waypoints.
        r = self.floor_obstacle(x, next_x)
        if r is None:
            return None
        rx, ry, w, h = r
        half = max(self.half, 101*self.k)+8
        start, end = (rx-half, rx+w+half) if next_x >= x else (rx+w+half, rx-half)
        if not self.free_at(start) or not self.free_at(end):
            return None
        floor = self.cat_y()+GROUND*self.k
        return [(start, floor), (start, ry), (end, ry), (end, floor)]

    def check_body(self, x, paws, name):
        # Conservative standing body envelope; crossing clearance includes leap art.
        top = paws-GROUND*self.k
        for kind, (rx, ry, w, h) in self.edges:
            if kind in (1, 3):
                assert not (x+self.half > rx+1e-7 and x-self.half < rx+w-1e-7
                            and paws > ry+1 and top < ry+h-1e-7), (
                                f'{name}: body overlaps kind {kind} at {(x, paws)}: {(rx, ry, w, h)}')

    def segment(self, a, b, name):
        # Sample every point of travel, including both endpoints.
        steps = max(1, int(max(abs(a[0]-b[0]), abs(a[1]-b[1])))+1)
        for i in range(steps+1):
            t = i/steps
            self.check_body(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, name)
        return b

    def run(self, name):
        # Independent interval witnesses ensure visibility isn't a vacuous check.
        witnesses = [self.half, self.width-self.half]
        for _, (x, y, w, h) in self.edges:
            witnesses.extend((x-8-self.half, x+w+8+self.half))
        exists = any(self.free_at(x) for x in witnesses)
        floor = self.cat_y()+GROUND*self.k
        for beside in (False, True):
            spot = self.free_spot(beside)
            assert (spot >= 0) == exists, f'{name}: hidden despite a free spot'
            if spot < 0:
                continue
            assert self.free_at(spot), f'{name}: resting spot overlaps an edge'
            for _, (rx, ry, w, h) in self.edges:
                assert not (spot+self.half > rx and spot-self.half < rx+w
                            and floor > ry+1 and self.cat_y() < ry+h), (
                                f'{name}: resting body overlaps {(rx, ry, w, h)}')
            self.check_body(spot, floor, name)
            for energy in (1, 0):
                pos = (spot, floor)
                # Pointer tour to both view walls and back; resting cats turn at obstacles.
                for aim in (self.half, self.width-self.half, self.half):
                    for _ in range(1000):
                        if abs(pos[0]-aim) < 1e-7:
                            break
                        next_x = pos[0]+clamp(aim-pos[0], -30, 30)
                        if self.floor_obstacle(pos[0], next_x) is not None:
                            route = self.floor_cross(pos[0], next_x) if energy else None
                            if route is None:
                                break
                            for point in route:
                                pos = self.segment(pos, point, name)
                        else:
                            pos = self.segment(pos, (next_x, floor), name)
                    else:
                        raise AssertionError(f'{name}: tour did not terminate')
                    assert self.free_at(pos[0]), f'{name}: resting tour endpoint overlaps an edge'
        print(f'PASS: {name}: tours, resting spots, and visibility')


if __name__ == '__main__':
    for fixture in json.loads((ROOT / 'scripts/placement-fixtures.json').read_text()):
        for setting in (.25, .66, 1.5):
            case = dict(fixture, scale=setting)
            Placement(case).run(f"{fixture['name']} size={setting}x{args.size}")
