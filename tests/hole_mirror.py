#!/usr/bin/env python3
"""Runs the hole visit of src/cat-hole.wgsl in plain Python: the functions are read from the shader and put into
Python, so there's no second copy of the rules to keep up to date.  Standard library only.

A made-up plate with a round hole stands in for the part, and the frames are drawn as the host does it: the sprite is
drawn in a box from up to one picture of the dive before (see `hole_box` in src/cat-hole.wgsl).

    python3 tests/hole_mirror.py out.png [folder with the .wgsl sources]     draws the late frames of the dive
"""
import copy
import functools
import itertools
import math
import re
import struct
import sys
import zlib
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
VIEW = (480, 360)          # points
CENTER = (242.0, 182.0)    # the hole's middle, in points
SLANT = math.radians(35.264)   # how far the camera looks down: an isometric view
CELL_W, CELL_H, COLUMNS = 255, 165, 8


class Vec(list):
    """A WGSL vector: parts by name, and arithmetic part by part."""
    NAMES = {"x": 0, "y": 1, "z": 2, "w": 3, "r": 0, "g": 1, "b": 2, "a": 3}

    def __getattr__(self, name):
        try:
            parts = [self[self.NAMES[c]] for c in name]
        except KeyError:
            raise AttributeError(name) from None
        return parts[0] if len(parts) == 1 else Vec(parts)

    def __setattr__(self, name, value):
        self[self.NAMES[name]] = value

    def _with(self, other, op):
        return Vec(map(op, self, other if isinstance(other, list) else [other] * len(self)))

    def __add__(self, o): return self._with(o, lambda a, b: a + b)
    def __sub__(self, o): return self._with(o, lambda a, b: a - b)
    def __mul__(self, o): return self._with(o, lambda a, b: a * b)
    def __truediv__(self, o): return self._with(o, lambda a, b: a / b)
    __rmul__ = __mul__


def vec(size):
    def make(*parts):
        flat = [p for part in parts for p in (part if isinstance(part, list) else [part])]
        return Vec(flat * size if len(flat) == 1 else flat)
    return make


def to_python(source, name):
    """One WGSL function as Python source.  Knows just what the hole's functions use."""
    start = re.search(rf"\bfn {name}\(([^)]*)\)[^{{]*{{", source)
    at, depth = start.end(), 1
    while depth:
        depth += {"{": 1, "}": -1}.get(source[at], 0)
        at += 1
    body = re.sub(r"//[^\n]*", "", source[start.end():at - 1])
    body = re.sub(r"array<\w+,\s*\d+>\(", "arr(", body)
    body = re.sub(r"vec(\d)(?:f\b|<\w+>)", r"vec\1", body)
    body = re.sub(r"\b(\d+)u\b", r"\1", body)
    body = body.replace("&&", " and ").replace("||", " or ").replace("true", "True").replace("false", "False")
    body = re.sub(r"!(?!=)", " not ", body)
    lines, indent, steps = [f"def {name}({', '.join(p.split(':')[0].strip() for p in start[1].split(',') if p.strip())}):"], 1, []

    def put(text):
        lines.append("    " * indent + text)
    while body := body.strip():
        if body[0] == "}":
            step = steps.pop()
            if step:
                put(step)
            indent -= 1
            body = body[1:]
            continue
        loop = re.match(r"for \(var (\w+) = ([^;]+); ([^;]+); ([^{]+)\)\s*{", body)
        if loop:
            put(f"{loop[1]} = {loop[2]}")
            put(f"while {loop[3]}:")
            steps.append(loop[4].replace("++", " += 1"))
            indent += 1
            body = body[loop.end():]
            continue
        branch = re.match(r"(else if|if|else)\s*([^{]*){", body)
        if branch:
            put({"else if": "elif", "if": "if", "else": "else"}[branch[1]] + f" {' '.join(branch[2].split())}:")
            steps.append("")
            indent += 1
            body = body[branch.end():]
            continue
        line, body = body.split(";", 1)
        line = " ".join(line.split())
        line = re.sub(r"^let (\w+)(?:: \w+)? =", r"\1 =", line)
        line = re.sub(r"^var (\w+)(?:: \w+)? = (.*)$", r"\1 = copy(\2)", line)
        put(line)
    return "\n".join(lines) + "\n"


class Shader:
    """The hole's functions over one depth picture, at one cat size."""
    FUNCTIONS = ("dep", "hole_test", "hole_plane", "hole_measure", "hole_centre_pt", "hole_run", "hole_start", "hole_draw",
                 "dep_f", "hole_visible", "hole_box")

    def __init__(self, picture, size=0.66, folder=ROOT / "src"):
        self.picture = picture
        hole = (Path(folder) / "cat-hole.wgsl").read_text()
        act = (Path(folder) / "cat-act.wgsl").read_text()
        width, height = len(picture[0]), len(picture)
        zero = lambda: SimpleNamespace(**{k: Vec([0.0] * 4) for k in "apeghqm"})

        def act_at(ac, x, y):
            ac = copy.deepcopy(ac)
            ac.p = Vec([x, y, 0.0, 0.0])
            return ac
        env = self.env = {
            "vec2": vec(2), "vec3": vec(3), "vec4": vec(4), "arr": lambda *a: a, "copy": copy.deepcopy, "abs": abs,
            "f32": float, "i32": int, "u32": int, "round": round, "floor": math.floor, "sin": math.sin, "cos": math.cos,
            "length": lambda v: math.hypot(*v), "min": min, "max": max,
            "clamp": lambda v, lo, hi: max(lo, min(hi, v)), "select": lambda no, yes, test: yes if test else no,
            "sc_depth": None, "textureDimensions": lambda t: Vec([width, height]),
            "textureLoad": lambda t, at, level: Vec([picture[at[1]][at[0]] / 255]),
            "sc": SimpleNamespace(edge_count=0), "depth_ok": lambda: True, "act_zero": zero, "act_at": act_at,
            "act_pos": lambda ac: Vec(ac.p[:2]), "cat_k": lambda: size, "ride_scale": lambda: size / 0.66,
            "A_HOLE": 3.0, "CELL_PT": Vec([170.0, 110.0]), "GROUND": 104.0,
            "gait": lambda *a: 0.0, "snap": lambda x, *a: x, "WALK": None, "WALK_STRIDE": 0.0,
            "Draw": lambda *a: SimpleNamespace(**dict(zip(("cell", "aw", "ac", "rot", "stretch", "fx", "fy", "kk", "show", "occl", "pp", "fade"), a))),
        }
        for name, first in (("PEER", 140.0), ("POUNCE", 32.0), ("POUNCE_PUSH", 93.0), ("DUCK", 143.0), ("TAIL_UP", 148.0), ("PEEK", 152.0)):
            env[name] = Vec([first, 0.0, 0.0])
        for name, value in re.findall(r"^const (HOLE_\w+) = ([\d./]+);", hole, re.M):
            env[name] = eval(value)
        env["hole_shape"] = lambda n: Vec([(6.0, 9.0, 13.0, 19.0)[n // 3], (6.0, 9.0, 13.0, 19.0)[n // 3] * (0.5, 0.7, 1.0)[n % 3]])
        for name in ("draw_new", "draw_stand", "draw_hidden", "draw_box"):
            exec(to_python(act, name), env)
        for name in self.FUNCTIONS:
            if f"fn {name}(" in hole:
                exec(to_python(hole, name), env)
        overlay = (Path(folder) / "pointer-cat.wgsl").read_text()
        for line in ("let at = px.position/sc.scale;", "uv = (at-box.xy)/box.zw;", "hole_visible(ac,d,at)", "box = hole_box(ac,d);",
                     "if (!d.show) { return vec4f(0.); }"):
            assert line in overlay, f"overlay or place changed: {line!r} is gone; update this mirror"

    def visit(self, from_left):
        """The act of a visit to the plate's hole, as the scan and `hole_start` begin it."""
        best = Vec([0.0] * 4)
        cx, cy = int(CENTER[0] / 4), int(CENTER[1] / 4)
        for shape in range(12):
            sh = self.env["hole_shape"](shape)
            for j in range(cy - 2, cy + 3):
                for i in range(cx - 2, cx + 3):
                    score = self.env["hole_test"](i, j, sh.x, sh.y)
                    if score > best.w:
                        best = Vec([float(i), float(j), shape + 1.0, score])
        act = self.env["hole_start"](best, Vec(map(float, VIEW)), from_left)
        assert act.a.x == 3.0, "the cat doesn't take this hole"
        return act

    def frame(self, act, phase, number, late=True):
        """What the host draws: a function from a screen point to (cell, x, y in the cell, share that shows, shade)."""
        def at(n):
            ac = copy.deepcopy(act)
            ac.a.y, ac.a.z = float(phase), (n + 0.5) / 15
            return ac
        now = at(number)
        before = at(number - 1) if late and number else now
        draw, box_of = self.env["hole_draw"], self.env["draw_box"]
        d = draw(now)
        shown, box = self.env["hole_box"](before, draw(before)), box_of(d)

        def look(x, y):
            if not (shown.x <= x <= shown.x + shown.z and shown.y <= y <= shown.y + shown.w):
                return None
            uv = Vec([(x - box.x) / box.z, (y - box.y) / box.w])
            if not (0 <= uv.x <= 1 and 0 <= uv.y <= 1):
                return None
            q = (uv.x if d.fx > 0 else 1 - uv.x, uv.y)

            def hide():
                share, shade = self.env["hole_visible"](now, d, Vec([x, y]))
                return share, shade
            return int(d.cell), q[0] * CELL_W, q[1] * CELL_H, hide
        return look


def plate(radius=26.0, deep=None, ends=None, below=None):
    """The depth picture of a plate seen from above at a slant, with a round hole: through it, or `deep` points deep.
    Its range is that of the bolted flange sample: about 2.17 points a level.
    It can end `ends` points below the hole's middle on the screen. Below that is nothing, or a part of depth `below`."""
    sin, cos = math.sin(SLANT), math.cos(SLANT)
    rows = []
    for j in range(VIEW[1] // 4):
        row = []
        for i in range(VIEW[0] // 4):
            x, y = i * 4 + 2 - CENTER[0], j * 4 + 2 - CENTER[1]
            far = -y * cos / sin
            flat = y / sin                       # along the plate, toward the camera
            if x * x + flat * flat < radius * radius:
                run = flat + math.sqrt(radius * radius - x * x)   # over the hole to its far wall
                drop = run * sin / cos
                far += (min(drop, deep) if deep else drop) / sin
            row.append(round(128 + far / 2.17) if ends is None or y < ends else below or 0)
        rows.append(row)
    return rows


def front_rim(x, radius=26.0):
    """Height of the hole's front edge at screen column x."""
    return CENTER[1] + math.sin(SLANT) * math.sqrt(max(0.0, radius * radius - (x - CENTER[0]) ** 2))


@functools.lru_cache(None)
def sheet(channel=3):
    """One channel of the picture sheet, as rows of bytes, down to the last cell the visit uses."""
    data, at, packed = (ROOT / "src/cat-atlas.png").read_bytes(), 8, b""
    while at < len(data):
        n, kind = struct.unpack(">I4s", data[at:at + 8])
        if kind == b"IHDR":
            width, _, *form = struct.unpack(">2I5B", data[at + 8:at + 8 + n])
            assert form == [8, 6, 0, 0, 0]
        if kind == b"IDAT":
            packed += data[at + 8:at + 8 + n]
        at += n + 12
    line = 1 + width * 4
    raw = zlib.decompressobj().decompress(packed, line * CELL_H * 20)
    rows, up = [], bytes(width)
    for start in range(0, len(raw), line):
        kind, new = raw[start], raw[start + 1 + channel:start + line:4]
        if kind == 1:
            new = bytes(itertools.accumulate(new, lambda a, b: a + b & 255))
        elif kind == 2:
            new = bytes(a + b & 255 for a, b in zip(new, up))
        elif kind > 2:
            out, a, c = bytearray(), 0, 0
            for v, b in zip(new, up):
                if kind == 3:
                    guess = a + b >> 1
                else:
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    guess = a if pa <= pb and pa <= pc else b if pb <= pc else c
                a, c = v + guess & 255, b
                out.append(a)
            new = bytes(out)
        rows.append(new)
        up = new
    return rows


def ink(cell, x, y, channel=3):
    row, column = divmod(cell, COLUMNS)
    return sheet(channel)[row * CELL_H + min(CELL_H - 1, int(y))][column * CELL_W + min(CELL_W - 1, int(x))]


def picture(path, folder):
    """Rows: from the left over a through hole, from the right over a blind one; frames 10 to 14 of the dive."""
    frames, w, h, zoom = range(10, 15), 84, 78, 2
    wide = w * zoom * len(frames)
    rows = []
    for deep, left in ((None, True), (14, False)):
        shader = Shader(plate(deep=deep), folder=folder)
        act = shader.visit(left)
        looks = [shader.frame(act, 3, number) for number in frames]
        for j in range(h * zoom):
            row = bytearray()
            for i in range(wide):
                x, y = CENTER[0] - w / 2 + (i % (w * zoom) + .5) / zoom, CENTER[1] - 54 + (j + .5) / zoom
                inside = (x - CENTER[0]) ** 2 + ((y - CENTER[1]) / math.sin(SLANT)) ** 2 < 26 ** 2
                color = [112, 107, 98] if inside else [189, 181, 168]
                seen = looks[i // (w * zoom)](x, y)
                if seen and ink(*seen[:3]):
                    share, shade = seen[3]()
                    a = ink(*seen[:3]) / 255 * share
                    color = [round(c * (1 - a) + ink(*seen[:3], n) * shade * a) for n, c in enumerate(color)]
                row += bytes(color)
            rows.append(row)
    packed = b"".join(b"\2" + bytes(a - b & 255 for a, b in zip(row, up)) for row, up in zip(rows, [bytes(wide * 3)] + rows))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", wide, len(rows), 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(packed, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    picture(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ROOT / "src")
