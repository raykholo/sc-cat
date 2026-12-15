"""Deterministic mirror of yarn's substepped gravity, bounce, and drag.

The shader's collision constants are asserted here to catch accidental drift.
"""
import math
import random
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / 'src/cat-yarn.wgsl').read_text()
for constant in ('900.0*h', '0.004', '0.48', '35.0', 'exp(-3.0*h)'):
    assert constant in source, constant


def step(b, dt, edges):
    x, y, vx, vy = b
    for _ in range(math.ceil(dt / .004)):
        h = dt / math.ceil(dt / .004)
        ox, oy = x, y
        vy += 900*h
        x += vx*h
        y += vy*h
        if x < 10 or x > 790:
            x = max(10, min(790, x))
            vx *= -.58
        y = max(10, y)
        ground = 590
        for rx, ry, rw, rh in edges:
            if x+10 > rx and x-10 < rx+rw and oy+10 <= ry+.5:
                ground = min(ground, ry-10)
            if x+10 > rx and x-10 < rx+rw and y+10 > ry and y-10 < ry+rh and oy+10 > ry+.5:
                if oy-10 >= ry+rh:
                    y, vy = ry+rh+10, abs(vy)*.58
                else:
                    x = rx+rw+10 if ox > rx+rw*.5 else rx-10
                    vx *= -.58
        if y >= ground:
            y = ground
            vy = 0 if abs(vy) < 35 else -abs(vy)*.48
            vx *= math.exp(-3*h)
            if abs(vx) < 2:
                vx = 0
    return x, y, vx, vy


def test_throws():
    rng = random.Random(256)
    edges = [(250, 350, 220, 35), (550, 450, 120, 30)]
    for _ in range(200):
        b = (rng.uniform(10, 790), 30, rng.uniform(-1400, 1400), rng.uniform(-800, 800))
        for frame in range(3600):
            b = step(b, 1/60, edges)
            x, y, vx, vy = b
            assert all(map(math.isfinite, b))
            assert 10 <= x <= 790
            for rx, ry, rw, rh in edges:
                assert not (x+9.99 > rx and x-9.99 < rx+rw and y+9.99 > ry and y-9.99 < ry+rh), b
            if vx == vy == 0:
                assert y == 590 or any(abs(y-(ry-10)) < .01 and rx-10 <= x <= rx+rw+10 for rx, ry, rw, rh in edges)
                break
        else:
            raise AssertionError(('never rested', b))
    # Chase speed at default size: unobstructed floor targets across the view.
    for start in (60, 400, 740):
        for target in (60, 400, 740):
            cat = float(start)
            for frame in range(600):
                cat += max(-150/60, min(150/60, target-cat))
            assert abs(cat-target) < 1
    print('yarn: 200 random throws rested inside the view, outside edges, with finite state')


if __name__ == '__main__':
    test_throws()
