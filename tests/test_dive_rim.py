#!/usr/bin/env python3
"""The dive, the tail, and the peek are cut by the hole's front rim, as the host draws them: in a box from before.

Runs the shader's own functions over made-up plates (tests/hole_mirror.py).  Standard library only.
"""
import os
from pathlib import Path

import hole_mirror as mirror

FOLDER = Path(os.environ.get("CAT_SRC", mirror.ROOT / "src"))   # another folder of .wgsl sources to test
PLATES = {   # radius and depth of the hole in points (None: right through), and the cat's size
    "through": (26.0, None, 0.66), "blind": (26.0, 14.0, 0.66), "wide": (40.0, None, 0.66), "big cat": (40.0, None, 1.0),
}
NEAR = 2.0   # points


def check(plate, left, phase, frames, near=NEAR):
    """In each column the cat must end where a cut within `near` points of the front rim would end it.
    Returns how many columns the rim cuts."""
    radius, deep, size = PLATES[plate]
    shader = mirror.Shader(mirror.plate(radius, deep), size, FOLDER)
    act = shader.visit(left)
    middle, half = mirror.CENTER[0], int(radius)
    cut, wrong = 0, []
    for number in frames:
        look = shader.frame(act, phase, number)
        for step in range(-half, half):
            x = middle + step + .5
            rim = mirror.front_rim(x, radius)
            back = 2 * mirror.CENTER[1] - rim
            ink, shows = [], back
            for y in range(int(back), int(rim) + 24):
                seen = look(x, y + .5)
                if seen and mirror.ink(*seen[:3]) >= 128:
                    ink.append(y + .5)
                    if seen[3]()[0] > .5:
                        shows = y + .5
            high = max([y for y in ink if y <= rim - near], default=back)
            low = max([y for y in ink if y <= rim + near], default=back)
            cut += high < low < max(ink, default=back)
            if not high <= shows <= low:
                wrong.append((number, step, round(shows - rim, 1), round(high - rim, 1), round(low - rim, 1)))
    assert not wrong, f"{plate}, phase {phase}: {len(wrong)} columns, (frame, column, ends at, from, to, all from the rim): {wrong[:4]}"
    return cut


def dive(plate):
    for left in (True, False):
        cut = check(plate, left, 3, range(8, 18))
        print(f"{plate}, from the {'left' if left else 'right'}: the rim cuts {cut} columns")
        assert cut >= 60, "the cat hardly touches the rim"


def test_dive_through():
    dive("through")


def test_dive_blind():
    dive("blind")


def test_dive_wide():
    dive("wide")


def test_dive_big_cat():
    dive("big cat")


def test_tail():
    """It rises, swishes, and sinks behind the rim."""
    for left in (True, False):
        assert check("through", left, 5, (1, 3, 5, 9, 33, 35), 3.0) > 0


def test_peek():
    """The head leans over the rim with its paws on it, so it isn't cut by the curve: the late box must not move it,
    and nothing hangs down over the plate in front."""
    shader = mirror.Shader(mirror.plate(), folder=FOLDER)
    front = mirror.front_rim(mirror.CENTER[0])
    for left in (True, False):
        act = shader.visit(left)
        for number in (3, 5, 20, 41, 44):
            seen = []
            for late in (True, False):
                look = shader.frame(act, 7, number, late)
                points = set()
                for y in range(int(front) - 40, int(front) + 20, 2):
                    for x in range(int(mirror.CENTER[0]) - 30, int(mirror.CENTER[0]) + 30, 2):
                        at = look(x + .5, y + .5)
                        if at and mirror.ink(*at[:3]) >= 128 and at[3]()[0] > .5:
                            points.add((x, y))
                seen.append(points)
            # (Going down, the late box is a point too short under the rim.)
            moved = {(x, y) for x, y in seen[0] ^ seen[1] if y < front}
            assert not moved, f"peek, frame {number}: {len(moved)} points moved"
            assert all(y + .5 <= front + 3 for _, y in seen[0]), f"peek, frame {number}: it hangs over the plate"


def test_gone_means_gone():
    """The plate ends a little below the hole, as a flange does. The cat falls on behind it and must not come out again
    underneath: neither where there's no part at all, nor in front of another part farther down."""
    for size in (0.66, 1.0):
        for below in (None, 250):
            shader = mirror.Shader(mirror.plate(40.0, ends=60.0, below=below), size, FOLDER)
            for left in (True, False):
                act = shader.visit(left)
                for phase, frames in ((3, range(7, 18)), (5, (0, 1, 5, 20, 34, 35)), (7, (0, 3, 20, 44))):
                    for number in frames:
                        look = shader.frame(act, phase, number)
                        for y in range(int(mirror.front_rim(mirror.CENTER[0], 40.0)) + 6, mirror.VIEW[1], 4):
                            for x in range(int(mirror.CENTER[0]) - 100, int(mirror.CENTER[0]) + 100, 4):
                                seen = look(x + .5, y + .5)
                                if seen and mirror.ink(*seen[:3]) >= 128:
                                    assert seen[3]()[0] < .5, f"size {size}, below {below}, phase {phase}, frame {number}: the cat shows at {x}, {y}"


def test_a_late_box_changes_nothing():
    """The app draws in a box it read back some frames ago, how many varies: at most a picture of the dive.
    Every point of the cat must look the same in that box as in this frame's."""
    for size in (0.66, 1.0):
        shader = mirror.Shader(mirror.plate(40.0), size, FOLDER)
        act = shader.visit(True)
        for number in range(1, 18):
            looks = [shader.frame(act, 3, number, late) for late in (True, False)]
            for y in range(0, mirror.VIEW[1], 3):
                for x in range(0, mirror.VIEW[0], 3):
                    a, b = (look(x + .5, y + .5) for look in looks)
                    drawn = [seen[:3] if seen and mirror.ink(*seen[:3]) >= 128 else None for seen in (a, b)]
                    assert drawn[0] == drawn[1], f"size {size}, frame {number}: a late box changes the cat at {x}, {y}"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("dive rim: OK")
