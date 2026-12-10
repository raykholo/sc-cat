#!/usr/bin/env python3
"""Draw the Cat chases mouse sprites: one SVG per frame from a simple anatomical rig, then a PNG atlas.

Original drawing, CC0-1.0. Units are points in a 170 x 110 cell; the ground is at y = 104.
The walk, trot, and stalk are computed from limb kinematics (see art/GAIT.md): every planted paw
moves back through the cell at exactly the animation's ground speed, which atlas-layout.json states
(speed, frames, fps) and the checks at the top of main() assert.
Frame order, counts, and fps come from art/atlas-layout.json.
usage: make_cat.py OUTDIR   (writes OUTDIR/frames/*.svg, *.png and OUTDIR/cat-atlas.png)
"""
import json, math, os, subprocess, sys

W, H, GROUND = 170.0, 110.0, 104.0
S = 1.5  # atlas scale (px per point); keep in step with art/atlas-layout.json

# palette: ginger tabby, white chest and paws, green eyes, warm dark outline
LINE = "#4a2614"
FUR_TOP, FUR_BOT = "#f3a052", "#df7a2c"
FUR_FAR = "#c56a32"
LEG_TOP, LEG_BOT = "#e08a44", "#cf7535"   # legs a little darker and flatter than the body: secondary
LEG_LINE, LEG_LW = "#a0684a", 0.7   # muted warm outline for legs and paws, thinner than the body's
LEGK = 0.61   # leg length relative to the first walk rig: short legs, body close to the ground
STRIPE = "#c25f22"
WHITE, WHITE_FAR = "#fff6ea", "#e9dccb"
PINK, NOSE = "#f2a3a3", "#e07b84"
EYE, EYE_RIM, PUPIL = "#8fd06a", "#3f7d2e", "#1d140e"
LW = 1.25  # outline width (pt)


# ---------- geometry helpers ----------
def lerp(a, b, t):
    return a + (b - a) * t


def catmull(pts, n=10, closed=False):
    """Dense points along a Catmull-Rom spline through pts."""
    out = []
    P = pts[:]
    if closed:
        P = [P[-1]] + P + [P[0], P[1]]
    else:
        P = [P[0]] + P + [P[-1]]
    segs = len(P) - 3
    for i in range(segs):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out


def path_from(points, closed=True):
    """A smooth SVG path through points (Catmull-Rom converted to cubic beziers)."""
    P = points
    n = len(P)
    if n < 3:
        return ""
    d = [f"M{P[0][0]:.2f},{P[0][1]:.2f}"]
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = P[(i - 1) % n] if closed or i > 0 else P[0]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        p3 = P[(i + 2) % n] if closed or i + 2 < n else P[-1]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.2f},{c1[1]:.2f} {c2[0]:.2f},{c2[1]:.2f} {p2[0]:.2f},{p2[1]:.2f}")
    if closed:
        d.append("Z")
    return " ".join(d)


def tube(center, widths, n=8):
    """Outline of a tapered tube along a polyline (round caps), as a smooth closed path."""
    pts = catmull(center, n)
    m = len(pts)
    ws = []
    for i in range(m):
        t = i / (m - 1) * (len(widths) - 1)
        j = min(int(t), len(widths) - 2)
        ws.append(lerp(widths[j], widths[j + 1], t - j) / 2)
    left, right = [], []
    for i in range(m):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, m - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        left.append((pts[i][0] + nx * ws[i], pts[i][1] + ny * ws[i]))
        right.append((pts[i][0] - nx * ws[i], pts[i][1] - ny * ws[i]))

    def cap(c, r, a0, a1, k=6):
        return [(c[0] + r * math.cos(lerp(a0, a1, s / k)), c[1] + r * math.sin(lerp(a0, a1, s / k))) for s in range(1, k)]

    def ang(p, c):
        return math.atan2(p[1] - c[1], p[0] - c[0])

    end, start = pts[-1], pts[0]
    a0 = ang(left[-1], end)
    a1 = ang(right[-1], end)
    if (a1 - a0) % (2 * math.pi) < math.pi:  # go round the far side
        a1 -= 2 * math.pi
    else:
        a1 = a0 - ((a0 - a1) % (2 * math.pi))
    tip = cap(end, ws[-1], a0, a1)
    b0 = ang(right[0], start)
    b1 = ang(left[0], start)
    b1 = b0 - ((b0 - b1) % (2 * math.pi))
    tail = cap(start, ws[0], b0, b1)
    ring = left + tip + right[::-1] + tail
    # thin the ring for a lighter path
    ring = ring[::2] if len(ring) > 60 else ring
    return path_from(ring)


def ellipse_pts(cx, cy, rx, ry, rot=0.0, k=16, squash=None):
    out = []
    for i in range(k):
        a = 2 * math.pi * i / k
        x, y = rx * math.cos(a), ry * math.sin(a)
        if squash:
            y *= squash(a)
        c, s = math.cos(rot), math.sin(rot)
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def two_bone(hip, foot, l1, l2, bend):
    """Knee for a two-segment leg; bend=+1 knee forward (+x), -1 knee back."""
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    d = min(math.hypot(dx, dy), l1 + l2 - 0.01)
    a = math.atan2(dy, dx)
    cosk = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    k = math.acos(max(-1, min(1, cosk)))
    ka = a - bend * k
    return (hip[0] + l1 * math.cos(ka), hip[1] + l1 * math.sin(ka))


class _Body(list):
    """The drawing list: everything appended while svg.dy is set is drawn that much lower."""
    def __init__(self, svg):
        super().__init__()
        self.svg = svg

    def append(self, x):
        dy = self.svg.dy
        super().append(f'<g transform="translate(0 {dy:.2f})">{x}</g>' if dy else x)


class Svg:
    def __init__(self):
        self.dy = 0.0
        self.body_at = None   # where the last body() began: near legs put their outline behind it
        self.defs, self.body, self.n = [], _Body(self), 0

    def uid(self, p):
        self.n += 1
        return f"{p}{self.n}"

    def path(self, d, fill, stroke=LINE, sw=LW, extra=""):
        s = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"' if stroke else ""
        self.body.append(f'<path d="{d}" fill="{fill}"{s} {extra}/>')

    def grad(self, top, bot, x1=0, y1=0, x2=0, y2=1):
        g = self.uid("g")
        self.defs.append(f'<linearGradient id="{g}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bot}"/></linearGradient>')
        return f"url(#{g})"

    def clip(self, d):
        c = self.uid("c")
        self.defs.append(f'<clipPath id="{c}"><path d="{d}"/></clipPath>')
        return c

    def group(self, inner, attrs=""):
        self.body.append(f"<g {attrs}>" + "".join(inner) + "</g>")

    def text(self, scale=1.0, pivot_x=85.0):
        g = f'transform="translate({W/2:.2f} {GROUND}) scale({scale}) translate({-pivot_x:.2f} {-GROUND})"'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(W*S)}" height="{int(H*S)}" viewBox="0 0 {W} {H}">'
                f'<defs>{"".join(self.defs)}</defs><g {g}>{"".join(self.body)}</g></svg>')


# ---------- parts ----------
SOFT = 0.62   # how far each joint is drawn toward the hip-to-paw line: soft legs, no visible knee or hock


def soften(pts, k=SOFT):
    """Pull the inner joints of a leg toward the straight hip-to-paw line, so it reads as one smoothly
    bending tapered tube rather than a jointed limb.  The paw (the planted point) never moves."""
    a, b = pts[0], pts[-1]
    out = [a]
    for p in pts[1:-1]:
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy or 1.0
        u = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2
        q = (a[0] + u * dx, a[1] + u * dy)
        out.append((lerp(p[0], q[0], k), lerp(p[1], q[1], k)))
    out.append(b)
    return out


def leg(svg, hip, foot, l1, l2, bend, w, far, paw_dir=1.0, reach=False):
    foot = (foot[0], min(foot[1], GROUND - 3.6))  # the sole, not the leg's center line, meets the ground
    hip = (hip[0], hip[1] + svg.dy)                 # the body above it was drawn svg.dy lower
    d = math.hypot(foot[0] - hip[0], foot[1] - hip[1])
    l1, l2 = max(l1 * LEGK, d * 0.56), max(l2 * LEGK, d * 0.56)
    if reach:   # a leap: the leg stretches out nearly straight, longer than it stands
        l1 = l2 = d * 0.505
    knee = two_bone(hip, foot, l1, l2, bend)
    fur = FUR_FAR if far else svg.grad(LEG_TOP, LEG_BOT)
    hip_, knee_, foot_ = soften([hip, knee, foot])
    keep, svg.dy = svg.dy, 0.0
    leg_path(svg, tube([hip_, knee_, foot_], [w * 1.3, w * 0.95, w * 0.72]), fur, far)
    paw(svg, foot, w * 0.62, far, paw_dir)
    svg.dy = keep


def paw(svg, foot, r, far=False, d=1.0, lift=0.0):
    """A mitten-shaped paw: flat sole, rounded top, two toe lines; d=1 points right."""
    x0, y0 = foot[0], foot[1] + 1.0
    pts = [(-0.85, 0.0), (-0.95, -0.55), (-0.45, -1.0), (0.35, -0.98), (1.05, -0.62), (1.25, -0.15), (1.0, 0.05), (0.0, 0.1)]
    rot = math.radians(-lift)
    q = []
    for px, py in pts:
        px *= d
        x, y = px * r, py * r
        q.append((x0 + x * math.cos(rot) - y * math.sin(rot), y0 + x * math.sin(rot) + y * math.cos(rot)))
    svg.path(path_from(q), WHITE_FAR if far else WHITE, stroke=LEG_LINE, sw=LEG_LW)
    if not far:
        for tx in (0.35, 0.8):
            a = (x0 + tx * r * d, y0 - 0.05 * r)
            b = (x0 + (tx - 0.08) * r * d, y0 - 0.5 * r)
            svg.body.append(f'<path d="M{a[0]:.2f},{a[1]:.2f} L{b[0]:.2f},{b[1]:.2f}" stroke="{LEG_LINE}" stroke-width="0.5" stroke-linecap="round" opacity="0.75"/>')


def tail(svg, base, ctrl, w=6.0, stripes=True):
    d = tube([base] + ctrl, [w, w * 0.95, w * 0.85, w * 0.75][: len(ctrl) + 1] + [w * 0.7] * max(0, len(ctrl) + 1 - 4))
    svg.path(d, svg.grad(FUR_TOP, FUR_BOT))
    if stripes:
        c = svg.clip(d)
        pts = catmull([base] + ctrl, 6)
        bands = []
        for t in (0.35, 0.55, 0.75, 0.92):
            i = int(t * (len(pts) - 1))
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * w, dx / L * w
            p = pts[i]
            bands.append(f'<path d="M{p[0]+nx:.2f},{p[1]+ny:.2f} L{p[0]-nx:.2f},{p[1]-ny:.2f}" stroke="{STRIPE}" stroke-width="{w*0.32:.2f}" stroke-linecap="round"/>')
        svg.group(bands, f'clip-path="url(#{c})"')
        svg.path(d, "none")


def body(svg, pts, widths, chest=True, stripes=True):
    svg.body_at = len(svg.body)
    d = tube(pts, widths, 10)
    svg.path(d, svg.grad(FUR_TOP, FUR_BOT))
    c = svg.clip(d)
    inner = []
    # soft belly shadow
    mid = pts[len(pts) // 2]
    inner.append(f'<ellipse cx="{mid[0]:.2f}" cy="{mid[1]+widths[1]*0.55:.2f}" rx="{abs(pts[-1][0]-pts[0][0])*0.55+6:.2f}" ry="{widths[1]*0.32:.2f}" fill="{FUR_FAR}" opacity="0.35"/>')
    if stripes:
        # tabby stripes across the back
        for k in range(4):
            t = 0.18 + k * 0.17
            p = catmull(pts, 10)
            i = int(t * (len(p) - 1))
            q = p[i]
            w = widths[0] * 0.55
            inner.append(f'<path d="M{q[0]-1.5:.2f},{q[1]-w-1:.2f} Q{q[0]+2.5:.2f},{q[1]-w*0.35:.2f} {q[0]+0.5:.2f},{q[1]-w*0.05:.2f}" stroke="{STRIPE}" stroke-width="2.6" fill="none" stroke-linecap="round"/>')
    if chest:
        f = pts[-1]
        inner.append(f'<ellipse cx="{f[0]+2:.2f}" cy="{f[1]+widths[-1]*0.28:.2f}" rx="{widths[-1]*0.38:.2f}" ry="{widths[-1]*0.42:.2f}" fill="{WHITE}"/>')
    svg.group(inner, f'clip-path="url(#{c})"')
    svg.path(d, "none")


def head(svg, cx, cy, tilt=0.0, eyes="open", ear_l=0.0, ear_r=0.0, scale=1.0, mouth=False, tongue=False):
    r = 13.5 * scale
    rot = f'transform="rotate({tilt:.2f} {cx:.2f} {cy:.2f})"'
    parts = Svg()
    parts.n = svg.n + 1000

    def ear(sx, a, far):
        base_l = (cx + (sx - 7.5) * scale, cy - r * 0.55)
        base_r = (cx + (sx + 4.5) * scale, cy - r * 0.78)
        tip = (cx + (sx - 2.0) * scale + a * 0.12, cy - r * 1.55 + abs(a) * 0.05)
        d = path_from([base_l, (lerp(base_l[0], tip[0], 0.55) - 1.2, lerp(base_l[1], tip[1], 0.55)), tip, (lerp(base_r[0], tip[0], 0.5) + 1.0, lerp(base_r[1], tip[1], 0.5)), base_r, (cx + sx * scale, cy - r * 0.5)])
        rotate = f'transform="rotate({a:.2f} {tip[0]:.2f} {base_l[1]:.2f})"'
        fill = FUR_FAR if far else FUR_TOP
        inner_d = path_from([(lerp(base_l[0], tip[0], 0.25) + 1.2, lerp(base_l[1], tip[1], 0.25)), (lerp(base_l[0], tip[0], 0.75) + 0.4, lerp(base_l[1], tip[1], 0.75)), (lerp(base_r[0], tip[0], 0.7) - 0.3, lerp(base_r[1], tip[1], 0.7)), (lerp(base_r[0], tip[0], 0.2) - 1.0, lerp(base_r[1], tip[1], 0.2))])
        return f'<g {rotate}><path d="{d}" fill="{fill}" stroke="{LINE}" stroke-width="{LW}" stroke-linejoin="round"/><path d="{inner_d}" fill="{PINK}" opacity="{0.6 if far else 0.9}"/></g>'

    out = [ear(-2.0, ear_l, True), ear(9.0, ear_r, False)]
    # head shape: round with cheek fluff
    hp = ellipse_pts(cx, cy, r * 1.08, r * 0.95, 0, 20, squash=lambda a: 1.08 if math.sin(a) > 0.2 else 1.0)
    # cheek tufts
    hp[5] = (hp[5][0] + 1.6 * scale, hp[5][1] + 1.4 * scale)
    hp[7] = (hp[7][0] - 1.0 * scale, hp[7][1] + 1.6 * scale)
    hd = path_from(hp)
    gid = svg.grad(FUR_TOP, FUR_BOT)
    out.append(f'<path d="{hd}" fill="{gid}" stroke="{LINE}" stroke-width="{LW}" stroke-linejoin="round"/>')
    cid = svg.clip(hd)
    marks = []
    for k, dx in enumerate((-3.0, 1.0, 5.0)):
        marks.append(f'<path d="M{cx+dx*scale:.2f},{cy-r*1.0:.2f} Q{cx+(dx+0.8)*scale:.2f},{cy-r*0.72:.2f} {cx+(dx+0.2)*scale:.2f},{cy-r*0.5:.2f}" stroke="{STRIPE}" stroke-width="{2.0*scale:.2f}" fill="none" stroke-linecap="round"/>')
    # white muzzle
    mx, my = cx + 7.5 * scale, cy + 4.5 * scale
    marks.append(f'<ellipse cx="{mx:.2f}" cy="{my:.2f}" rx="{6.8*scale:.2f}" ry="{5.0*scale:.2f}" fill="{WHITE}"/>')
    out.append(f'<g clip-path="url(#{cid})">' + "".join(marks) + "</g>")
    # eye
    ex, ey = cx + 5.0 * scale, cy - 1.5 * scale
    if eyes == "open":
        ed = path_from([(ex - 3.4 * scale, ey), (ex, ey - 2.9 * scale), (ex + 3.4 * scale, ey - 0.3 * scale), (ex, ey + 2.6 * scale)])
        out.append(f'<path d="{ed}" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="0.7"/>')
        out.append(f'<ellipse cx="{ex+0.6*scale:.2f}" cy="{ey-0.1*scale:.2f}" rx="{0.95*scale:.2f}" ry="{2.3*scale:.2f}" fill="{PUPIL}"/>')
        out.append(f'<circle cx="{ex+1.2*scale:.2f}" cy="{ey-1.2*scale:.2f}" r="{0.6*scale:.2f}" fill="#ffffff"/>')
        out.append(f'<path d="M{ex-3.6*scale:.2f},{ey-0.2*scale:.2f} Q{ex:.2f},{ey-3.6*scale:.2f} {ex+3.6*scale:.2f},{ey-0.6*scale:.2f}" stroke="{LINE}" stroke-width="0.9" fill="none" stroke-linecap="round"/>')
    elif eyes == "half":
        out.append(f'<path d="M{ex-3.4*scale:.2f},{ey:.2f} Q{ex:.2f},{ey+1.8*scale:.2f} {ex+3.4*scale:.2f},{ey-0.2*scale:.2f}" stroke="{LINE}" stroke-width="1.0" fill="none" stroke-linecap="round"/>')
        out.append(f'<path d="M{ex-3.0*scale:.2f},{ey-0.4*scale:.2f} Q{ex:.2f},{ey-1.2*scale:.2f} {ex+3.0*scale:.2f},{ey-0.6*scale:.2f}" stroke="{LINE}" stroke-width="0.7" fill="none" stroke-linecap="round"/>')
    else:  # closed: a happy curve
        out.append(f'<path d="M{ex-3.4*scale:.2f},{ey-0.2*scale:.2f} Q{ex:.2f},{ey+2.2*scale:.2f} {ex+3.4*scale:.2f},{ey-0.4*scale:.2f}" stroke="{LINE}" stroke-width="1.1" fill="none" stroke-linecap="round"/>')
    # nose and mouth
    nx, ny = cx + 13.4 * scale, cy + 2.6 * scale
    out.append(f'<path d="M{nx-1.6*scale:.2f},{ny-1.0*scale:.2f} L{nx+0.8*scale:.2f},{ny-1.1*scale:.2f} L{nx-0.2*scale:.2f},{ny+0.8*scale:.2f} Z" fill="{NOSE}" stroke="{LINE}" stroke-width="0.6" stroke-linejoin="round"/>')
    out.append(f'<path d="M{nx-0.2*scale:.2f},{ny+0.8*scale:.2f} Q{nx-0.6*scale:.2f},{ny+2.6*scale:.2f} {nx-2.6*scale:.2f},{ny+2.4*scale:.2f}" stroke="{LINE}" stroke-width="0.7" fill="none" stroke-linecap="round"/>')
    if mouth:
        out.append(f'<path d="M{nx-2.0*scale:.2f},{ny+2.6*scale:.2f} Q{nx-0.8*scale:.2f},{ny+5.0*scale:.2f} {nx+0.4*scale:.2f},{ny+2.4*scale:.2f}" fill="{PINK}" stroke="{LINE}" stroke-width="0.6"/>')
    if tongue:
        out.append(f'<path d="M{nx-2.4*scale:.2f},{ny+2.5*scale:.2f} q{-0.5*scale:.2f},{3.6*scale:.2f} {1.5*scale:.2f},{3.4*scale:.2f} q{1.9*scale:.2f},{-0.2*scale:.2f} {1.3*scale:.2f},{-3.0*scale:.2f} Z" fill="{PINK}" stroke="{LINE}" stroke-width="0.5" stroke-linejoin="round"/>')
    # whiskers
    for k, (dy, a) in enumerate(((0.6, -4), (2.0, 2), (3.4, 8))):
        x0, y0 = nx - 3.0 * scale, ny + dy * scale
        out.append(f'<path d="M{x0:.2f},{y0:.2f} q{7*scale:.2f},{(a*0.25-1)*scale:.2f} {11*scale:.2f},{a*0.45*scale:.2f}" stroke="{LINE}" stroke-width="0.45" fill="none" opacity="0.7" stroke-linecap="round"/>')
    svg.body.append(f"<g {rot}>" + "".join(out) + "</g>")


# ---------- gait kinematics ----------
# The walk and trot are computed, not hand-posed.  Every planted paw moves backward through the
# cell at exactly the ground speed of the animation (stride / cycle time), so it does not slide.
HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = json.load(open(os.path.join(HERE, "atlas-layout.json")))
ANIM = {a["name"]: a for a in LAYOUT["animations"]}
FOOT_Y = GROUND - 1.9      # paw center while planted (sole on the ground line)
SH_HIP = None              # set per gait from the stride (direct register)


class Gait:
    def __init__(self, name, scale, pivot, duty, offs, hip_h, sh_h, lift, bob, wrist_flex, **kw):
        a = ANIM[name]
        self.name, self.scale, self.pivot = name, scale, pivot
        self.N, self.fps, self.speed = a["frames"], a["fps"], a["speed"]  # speed: cell pt/s at size 1
        self.duty, self.offs = duty, offs
        self.hip_h, self.sh_h, self.lift, self.bob, self.wrist_flex = hip_h * LEGK, sh_h * LEGK, lift * 0.55, bob, wrist_flex
        self.v = self.speed / scale                 # rig units / s
        self.T = self.N / self.fps                  # s per cycle
        self.stride = self.v * self.T               # rig units per cycle
        self.Ls = duty * self.stride                # stance excursion
        self.kw = kw
        self.hip_x = kw.get("hip_x", pivot - 12)
        self.sh_x = self.hip_x + kw.get("sh_hip", 0.75 * self.stride)


GAITS = {}
L_HIND = tuple(v * LEGK for v in (13.0, 14.0, 9.5))   # thigh, shank, metatarsus
L_FORE = tuple(v * LEGK for v in (14.0, 15.0, 7.5))   # humerus, forearm, pastern


def smooth(v):
    return v * v * (3 - 2 * v)


def hermite(p0, p1, m0, m1, v):
    v2, v3 = v * v, v * v * v
    return (2 * v3 - 3 * v2 + 1) * p0 + (v3 - 2 * v2 + v) * m0 + (-2 * v3 + 3 * v2) * p1 + (v3 - v2) * m1


def toe_path(g, t, off, ax):
    """(toe x, toe y, planted?, swing v) for a leg whose stance is centered under x = ax."""
    u = (t - off) % 1.0
    Ls = g.Ls
    if u < g.duty:
        return ax + Ls / 2 - Ls * (u / g.duty), FOOT_Y, True, u / g.duty, None
    v = (u - g.duty) / (1 - g.duty)
    slope = -0.55 * g.v * (1 - g.duty) * g.T       # leaves and lands moving back relative to the body
    x = hermite(ax - Ls / 2, ax + Ls / 2, slope, slope, v)
    y = FOOT_Y - g.lift * math.sin(math.pi * v) ** 1.4
    return x, y, False, None, v


def solve_leg(hip, toe, lens, angle, bend):
    """Hip, knee/elbow, hock/wrist, toe for a three-segment leg whose last segment leans by `angle`
    degrees (toe forward of the joint when positive)."""
    l1, l2, l3 = lens
    a = math.radians(angle)
    joint = (toe[0] - l3 * math.sin(a), toe[1] - l3 * math.cos(a))
    d = math.hypot(joint[0] - hip[0], joint[1] - hip[1])
    if d > l1 + l2 - 0.05:
        raise ValueError(f"leg over-extended: {d:.2f} > {l1 + l2:.2f}")
    return hip, two_bone(hip, joint, l1, l2, bend), joint, toe


def gait_pose(g, t):
    """All joints for the cycle phase t (0..1).  Returns a dict used by the drawing and the checks."""
    N = 2 * math.pi
    nh, nf, fh, ff = g.offs
    # girdles rise at mid-stance of their own legs (twice a cycle each)
    hb = g.bob * math.cos(4 * math.pi * (t - nh - g.duty / 2))
    sb = g.bob * math.cos(4 * math.pi * (t - nf - g.duty / 2))
    hip = (g.hip_x, GROUND - g.hip_h - hb)
    sho = (g.sh_x, GROUND - g.sh_h - sb)
    legs = {}
    for key, off, anchor, lens, bend, kind in (
        ("far_hind", fh, hip, L_HIND, +1, "hind"), ("far_fore", ff, sho, L_FORE, -1, "fore"),
        ("near_hind", nh, hip, L_HIND, +1, "hind"), ("near_fore", nf, sho, L_FORE, -1, "fore")):
        far = key.startswith("far")
        fdx = g.kw.get("far_dx", 3.5)
        ax = anchor[0] + (fdx if far else 0.0)
        tx, ty, planted, s, v = toe_path(g, t, off, ax)
        if kind == "hind":
            b_td, b_to, flex = g.kw.get("hind_td", 38), g.kw.get("hind_to", 14), g.kw.get("hind_flex", 38)
            if planted:
                ang = b_td + (b_to - b_td) * s ** 1.6
            else:
                ang = b_to + (b_td - b_to) * smooth(v) - flex * math.sin(math.pi * v) ** 0.9
        else:
            w_td, w_to, flex = g.kw.get("fore_td", 14), g.kw.get("fore_to", -22), g.wrist_flex
            if planted:
                ang = w_td + (w_to - w_td) * s ** 1.4
            else:
                ang = w_to + (w_td - w_to) * smooth(v) - flex * math.sin(math.pi * v) ** 0.8
        pts = solve_leg((ax, anchor[1]), (tx, ty), lens, ang, bend)
        legs[key] = dict(pts=pts, planted=planted, ang=ang, toe=(tx, ty), far=far, kind=kind)
    return dict(t=t, hip=hip, sho=sho, legs=legs, hb=hb, sb=sb)
# ---------- gait drawing ----------
W_HIND = [17.0, 13.0, 10.0, 8.0, 6.6, 5.8, 5.2]
W_FORE = [12.5, 10.0, 8.2, 6.9, 6.0, 5.5, 5.1]


def leg_path(svg, d, fur, far):
    """A leg drawn so its top blends into the body: a near leg's outlined copy goes behind the body
    (only the part outside the body shows its muted outline), and an unoutlined copy on top hides the
    body's own outline where the leg joins it.  Far legs get a fainter outline."""
    if far:
        svg.path(d, fur, stroke=LEG_LINE, sw=LEG_LW * 0.8)
    elif svg.body_at is not None:
        list.insert(svg.body, svg.body_at,
                    f'<path d="{d}" fill="{fur}" stroke="{LEG_LINE}" stroke-width="{LEG_LW}" stroke-linejoin="round"/>')
        svg.body_at += 1
        svg.path(d, fur, stroke=None)
    else:
        svg.path(d, fur, stroke=LEG_LINE, sw=LEG_LW)


def leg_tube(svg, leg, widths, far, paw_r, wscale=1.0):
    h, k, j, toe = soften(list(leg["pts"]))
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    pts = [h, mid(h, k), k, mid(k, j), j, mid(j, toe), toe]
    ws = [w * wscale * (0.9 if far else 1.0) for w in widths]
    fur = FUR_FAR if far else svg.grad(LEG_TOP, LEG_BOT)
    leg_path(svg, tube(pts, ws, 7), fur, far)
    lift = leg.get("paw_lift", 0.0)
    paw(svg, toe, paw_r * (0.92 if far else 1.0), far, 1.0, lift)


def paw_lift_for(leg, g, v):
    """A planted paw lies flat; a swinging one follows its pastern."""
    if v is None:
        return 0.0
    w = smooth(min(1.0, v / 0.18)) * smooth(min(1.0, (1 - v) / 0.3))
    return leg["ang"] * w


def tail_points(g, t, root, kind):
    """A low relaxed tail with a slow S traveling down it (phase lags along the length)."""
    L = {"walk": 41.0, "run": 44.0, "stalk": 40.0}[kind]
    out = []
    for s, drop, amp in ((0.25, 0.8, 0.9), (0.5, 2.4, 2.4), (0.75, 3.8, 3.4), (1.0, 4.2, 4.0)):
        ph = 2 * math.pi * (t - 0.85 * s)
        y = root[1] + drop + amp * math.sin(ph)
        if kind == "run":
            y -= 6.5 * s ** 1.4 + 0.5
        if kind == "stalk":
            y += 0.0
        out.append((root[0] - L * s, y))
    if kind == "stalk":   # a slow tip twitch
        x, y = out[-1]
        out[-1] = (x, y - 2.0 + 2.2 * math.sin(4 * math.pi * t))
    return out


def draw_gait(svg, g, t):
    P = gait_pose(g, t)
    kind = g.name
    hip, sho = P["hip"], P["sho"]
    rump = (hip[0] - 8.5, hip[1] - 10.0)
    chest = (sho[0] + 5.0, sho[1] - 10.0 - g.kw.get("chest_up", 0.0))
    mid = (((rump[0] + chest[0]) / 2), (rump[1] + chest[1]) / 2 - 0.7 + 0.35 * (P["hb"] - P["sb"]))
    legs = P["legs"]
    paw_r = {"fore": 4.0, "hind": 4.3}
    for key in ("far_hind", "far_fore"):
        lg = legs[key]
        lg["paw_lift"] = paw_lift_for(lg, g, None if lg["planted"] else (((t - g.offs[["near_hind", "near_fore", "far_hind", "far_fore"].index(key)]) % 1.0 - g.duty) / (1 - g.duty)))
        leg_tube(svg, lg, W_HIND if lg["kind"] == "hind" else W_FORE, True, paw_r[lg["kind"]], g.kw.get("legw", 1.0))
    root = (rump[0] - 7.0, rump[1] - 5.0 + (0 if kind != "stalk" else 3.0))
    tc = tail_points(g, t, root, kind)
    tail(svg, root, tc, w=6.0)
    if kind == "stalk":   # shoulder blades riding up over the low back (drawn behind the body: only the bump shows)
        svg.path(path_from(ellipse_pts(chest[0] - 7.0, chest[1] - 10.5, 8.5, 5.5, -0.15, 16)), svg.grad(FUR_TOP, FUR_BOT))
    body(svg, [rump, mid, chest], g.kw.get("widths", [23.0, 22.0, 24.0]))
    for key in ("near_hind", "near_fore"):
        lg = legs[key]
        off = g.offs[["near_hind", "near_fore", "far_hind", "far_fore"].index(key)]
        v = None if lg["planted"] else ((t - off) % 1.0 - g.duty) / (1 - g.duty)
        lg["paw_lift"] = paw_lift_for(lg, g, v)
        leg_tube(svg, lg, W_HIND if lg["kind"] == "hind" else W_FORE, False, paw_r[lg["kind"]], g.kw.get("legw", 1.0))
    # head: held level, a little ahead of the shoulders; it bobs far less than the shoulders do
    hb = 0.35 * P["sb"] + 0.4 * math.cos(2 * math.pi * t + 0.6)
    hx = chest[0] + g.kw.get("head_dx", 11.0)
    hy = chest[1] - g.kw.get("head_dy", 9.0) + hb
    ears = g.kw.get("ears", (0.0, 2.0))
    head(svg, hx, hy, tilt=g.kw.get("tilt", 0.0), ear_l=ears[0], ear_r=ears[1], scale=g.kw.get("head_scale", 1.0))
    return P


# ---------- three-segment legs for the static poses ----------
def leg3(svg, kind, anchor, toe, ang, far=False, lift=0.0, bend=None):
    lens, bend0, widths, r = (L_HIND, +1, W_HIND, 4.9) if kind == "hind" else (L_FORE, -1, W_FORE, 4.6)
    bend = bend0 if bend is None else bend
    pts = solve_leg(anchor, toe, lens, ang, bend)
    leg_tube(svg, dict(pts=pts, paw_lift=lift), widths, far, r)
    return pts


def tail_free(svg, root, pts, w=6.2):
    tail(svg, root, pts, w=w)


# ---------- walk, trot, stalk ----------
GAITS["walk"] = Gait("walk", 1.2, 99.0, 0.62, (0.0, 0.25, 0.5, 0.75), 33.0, 33.5, 5.5, 1.1, 70.0, widths=[24.0, 21.0, 26.0], hip_x=99.0, sh_hip=29.5, head_scale=0.96, hind_td=24, hind_to=8, fore_td=10, fore_to=-12)
GAITS["run"] = Gait("run", 1.2, 84.0, 0.45, (0.0, 0.5, 0.5, 0.0), 33.0, 32.0, 8.5, 2.0, 85.0, widths=[23.0, 20.0, 25.0],
                    hind_td=40, hind_to=8, hind_flex=55, fore_td=18, fore_to=-30, sh_hip=28.6, hip_x=86.0,
                    head_dy=6.0, head_dx=12.0, tilt=4.0, ears=(-14.0, -10.0))
GAITS["stalk"] = Gait("stalk", 1.25, 84.0, 0.72, (0.0, 0.25, 0.5, 0.75), 27.0, 23.5, 2.5, 0.4, 30.0, widths=[22.0, 19.0, 22.0], legw=0.84,
                      sh_hip=33.0, hip_x=78.0, chest_up=0.0, head_dy=-1.0, head_dx=13.0, tilt=10.0, ears=(6.0, 8.0),
                      hind_td=24, hind_to=8, hind_flex=22, fore_td=6, fore_to=-8, far_dx=-2.0)


# ---------- sit ----------
def sit_cat(svg, tail_tip=(22.0, 95.0), tail_mid=0.0, ears=(0.0, 0.0), eyes="open", tilt=-8.0, hdx=0.0, hdy=0.0):
    cx = 88
    # hind foot lying forward under the haunch, then the haunch
    svg.path(tube([(cx - 8, 99.5), (cx + 2, 100.4), (cx + 11, 100.8)], [9, 7.5, 6.5]), FUR_FAR)
    haunch = ellipse_pts(cx - 7, 87, 18, 15, -0.15, 20)
    svg.path(path_from(haunch), svg.grad(FUR_TOP, FUR_BOT))
    body(svg, [(cx - 7, 88), (cx + 1, 74), (cx + 7, 62)], [28, 25, 24])
    leg(svg, (cx + 11, 70), (cx + 15, 102), 17, 17, 1, 7.2, True)
    leg(svg, (cx + 6, 72), (cx + 7, 102), 17, 17, 1, 7.8, False)
    paw(svg, (cx + 12, 101.0), 5.4)
    # tail round the front of the paws
    tx, ty = tail_tip
    tail(svg, (cx - 21, 96), [(cx - 22, 100), (cx - 6, 101.4), (cx + 12, 100.6 - tail_mid), (cx + tx, ty)], w=6.2)
    head(svg, cx + 12 + hdx, 46 + hdy, tilt=tilt, eyes=eyes, ear_l=ears[0], ear_r=ears[1])


EARS_FRONT = (7.0, 8.0)     # alert, turned toward a pointer in front
EARS_BACK = (-26.0, -24.0)  # turned back toward a pointer behind


def sit(svg, i):
    """0-3 tail sway (ears at rest), 4-6 slow blink, 7 ears front, 8 ears back, 9-11 tail flick."""
    sway = [0.0, 1.0, 0.0, -1.0][i] if i < 4 else 0.0
    if i < 4:
        sit_cat(svg, (22.0 + sway * 2.0, 95.0 - abs(sway) * 1.5 + 1.0 * (i == 1)), ears=(0.0, 0.6 * sway), tilt=-8 + 1.2 * sway)
    elif i < 7:
        sit_cat(svg, eyes=["half", "closed", "half"][i - 4], tilt=-6.5)
    elif i == 7:
        sit_cat(svg, ears=EARS_FRONT, tilt=-10)
    elif i == 8:
        sit_cat(svg, ears=EARS_BACK, tilt=-6)
    else:
        k = i - 9
        tip = [(24.0, 84.0), (20.0, 77.0), (25.0, 86.0)][k]
        sit_cat(svg, tip, tail_mid=[1.5, 2.5, 1.0][k], ears=(0.0, 3.0), tilt=-8)


# ---------- loaf ----------
def loaf_cat(svg, br=0.0, eyes="open", ears=(0.0, 0.0), tail_lift=0.0, tilt=-4.0):
    cx = 88.0
    cy = 89.0
    sy = 1.0 + 0.035 * br
    g = f'transform="translate({cx} {GROUND}) scale(1 {sy:.3f}) translate({-cx} {-GROUND})"'
    inner = Svg()
    inner.n = svg.n + 500
    # tail lying along the ground behind the loaf, its tip free to lift
    tail(inner, (cx - 27, 97), [(cx - 38, 100.4), (cx - 49, 100.0 - tail_lift * 0.3), (cx - 58, 98.0 - tail_lift)], w=6.2)
    loaf = ellipse_pts(cx, cy, 35, 15.2, 0, 24, squash=lambda a: 0.8 if math.sin(a) > 0 else 1.0)
    d = path_from(loaf)
    inner.path(d, inner.grad(FUR_TOP, FUR_BOT))
    c = inner.clip(d)
    st = []
    for k in range(5):
        x = cx - 22 + k * 9
        st.append(f'<path d="M{x:.2f},{cy-15:.2f} Q{x+3:.2f},{cy-8:.2f} {x+1:.2f},{cy-2:.2f}" stroke="{STRIPE}" stroke-width="2.6" fill="none" stroke-linecap="round"/>')
    st.append(f'<ellipse cx="{cx+28:.2f}" cy="{cy+3:.2f}" rx="8" ry="9" fill="{WHITE}"/>')
    inner.group(st, f'clip-path="url(#{c})"')
    inner.path(d, "none")
    # hind foot and tucked forepaws peeking out
    inner.path(path_from(ellipse_pts(cx - 24, cy + 11.4, 6.0, 3.0)), WHITE)
    inner.path(path_from(ellipse_pts(cx + 28, cy + 11.4, 7.4, 3.2)), WHITE)
    svg.defs += inner.defs
    svg.body.append(f"<g {g}>" + "".join(inner.body) + "</g>")
    head(svg, cx + 31, cy - 12 + 0.7 * br, tilt=tilt, eyes=eyes, ear_l=ears[0], ear_r=ears[1])


def loaf(svg, i):
    """0-2 breathing, 3-5 slow blink, 6 ears front, 7 ears back, 8-10 tail flick."""
    if i < 3:
        loaf_cat(svg, br=[0.0, 1.0, 0.5][i])
    elif i < 6:
        loaf_cat(svg, br=0.5, eyes=["half", "closed", "half"][i - 3], tilt=-2.5)
    elif i == 6:
        loaf_cat(svg, br=0.5, ears=EARS_FRONT, tilt=-6)
    elif i == 7:
        loaf_cat(svg, br=0.5, ears=EARS_BACK, tilt=-3)
    else:
        k = i - 8
        loaf_cat(svg, br=0.5, tail_lift=[10.0, 17.0, 8.0][k], ears=(0.0, 3.0))


# ---------- groom ----------
def groom_cat(svg, paw_at, hoff=(0.0, 0.0), tilt=-8.0, eyes="open", tongue=False, ears=(0.0, 0.0)):
    cx = 88
    svg.path(tube([(cx - 8, 99.5), (cx + 2, 100.4), (cx + 11, 100.8)], [9, 7.5, 6.5]), FUR_FAR)
    haunch = ellipse_pts(cx - 7, 87, 18, 15, -0.15, 20)
    svg.path(path_from(haunch), svg.grad(FUR_TOP, FUR_BOT))
    body(svg, [(cx - 7, 88), (cx + 1, 74), (cx + 7, 62)], [28, 25, 24])
    leg(svg, (cx + 11, 70), (cx + 15, 102), 17, 17, 1, 7.2, True)
    tail(svg, (cx - 21, 96), [(cx - 22, 100), (cx - 6, 101.4), (cx + 12, 100.6), (cx + 22, 96)], w=6.2)
    hx, hy = cx + 12 + hoff[0], 46 + hoff[1]
    head(svg, hx, hy, tilt=tilt, eyes=eyes, ear_l=ears[0], ear_r=ears[1], tongue=tongue)
    # the near forelimb raised to the face (or resting when paw_at is None)
    if paw_at is None:
        leg(svg, (cx + 6, 72), (cx + 7, 102), 17, 17, 1, 7.8, False)
        paw(svg, (cx + 12, 101.0), 5.4)
    else:
        sh = (cx + 6, 71.0)
        P = (cx + paw_at[0], paw_at[1])
        elbow = two_bone(sh, P, 15.0, 14.0, -1)
        svg.path(tube([sh, elbow, P], [9.0, 7.0, 6.0]), svg.grad(FUR_TOP, FUR_BOT))
        paw(svg, P, 5.2, False, 1.0, paw_at[2] if len(paw_at) > 2 else 0.0)
        paw(svg, (cx + 12, 101.0), 5.4, True)


GROOM_POSES = [
    # paw target (x rel cx, y, lift deg), head offset, tilt, eyes, tongue
    dict(paw_at=None),                                                              # 0 settled
    dict(paw_at=(23, 66, 20), hoff=(1, 1), tilt=-2),                                # 1 paw lifts
    dict(paw_at=(25, 58, 50), hoff=(2, 4), tilt=6, tongue=True),                    # 2 lick
    dict(paw_at=(25, 60, 40), hoff=(2, 3), tilt=9, tongue=False),                   # 3 lick, other side
    dict(paw_at=(24, 53, 75), hoff=(0, 1), tilt=0, eyes="closed"),                  # 4 wipe: cheek
    dict(paw_at=(22, 43, 95), hoff=(-1, 1), tilt=-3, eyes="closed"),                # 5 wipe: over the eye
    dict(paw_at=(15, 34, 100), hoff=(-2, 2), tilt=-6, eyes="closed", ears=(0, -8)), # 6 wipe: past the ear
    dict(paw_at=(23, 57, 60), hoff=(0, 3), tilt=3),                                 # 7 back to the mouth
    dict(paw_at=(21, 78, 10), hoff=(1, 1), tilt=-5, eyes="half"),                   # 8 lowering
]


def groom(svg, i):
    groom_cat(svg, **GROOM_POSES[i])


# ---------- stretch ----------
def stretch_cat(svg, hip_h, sh_h, reach, head_up, rear_lift=0.0, mouth=False, eyes="open", tail_up=0.0, fore_ang=70.0, fbend=-1):
    hip_h, sh_h, reach = hip_h * LEGK, sh_h * LEGK, reach * LEGK
    hx = 80.0
    sx = hx + 28.6
    hip = (hx, GROUND - hip_h)
    sho = (sx, GROUND - sh_h)
    rump = (hip[0] - 8.5, hip[1] - 10.0)
    chest = (sho[0] + 5.0, sho[1] - 10.0)
    mid = ((rump[0] + chest[0]) / 2, (rump[1] + chest[1]) / 2 - 1.0)
    # far legs
    leg3(svg, "hind", (hip[0] + 1.5, hip[1]), (hx + 4.5, FOOT_Y), 32.0, True)
    leg3(svg, "fore", (sho[0] + 1.5, sho[1]), (sx + 1.5 + reach * 0.82, FOOT_Y), fore_ang, True, bend=fbend)
    root = (rump[0] - 7.0, rump[1] - 5.0)
    tail(svg, root, [(root[0] - 7.0, root[1] - 6.0 - 3 * tail_up), (root[0] - 10.0, root[1] - 15.0 - 6 * tail_up),
                     (root[0] - 8.0 + 3 * tail_up, root[1] - 21.0 - 9 * tail_up), (root[0] - 3.0 + 4 * tail_up, root[1] - 25.0 - 11 * tail_up)], w=6.0)
    body(svg, [rump, mid, chest], [24.0, 21.0, 26.0])
    # near hind: planted, or stretched out straight behind
    rl = rear_lift
    toe = (hx + 4.0 - 32.0 * LEGK * rl, FOOT_Y - 21.0 * LEGK * rl)
    ang = 32.0 - 112.0 * rl
    leg3(svg, "hind", hip, toe, ang, False, lift=ang * rl)
    leg3(svg, "fore", sho, (sx + reach, FOOT_Y), fore_ang, False, bend=fbend)
    head(svg, chest[0] + 11.0, chest[1] - 9.0 + 20.0 * (1 - head_up) * 0.45, tilt=24.0 * (1 - head_up), eyes=eyes, mouth=mouth,
         ear_l=-8 * (1 - head_up), ear_r=-6 * (1 - head_up))


STRETCH_POSES = [
    dict(hip_h=26.0, sh_h=22.0, reach=10.0, head_up=0.9, fore_ang=45.0),                                         # 0 lean forward
    dict(hip_h=30.0, sh_h=15.0, reach=24.0, head_up=0.3, fore_ang=75.0, tail_up=0.5, fbend=1),                           # 1 down
    dict(hip_h=31.5, sh_h=11.5, reach=28.0, head_up=0.1, fore_ang=82.0, mouth=True, eyes="closed", tail_up=0.9, fbend=1),  # 2 full stretch, yawn
    dict(hip_h=31.0, sh_h=12.0, reach=28.0, head_up=0.15, fore_ang=82.0, mouth=True, eyes="closed", tail_up=1.0, fbend=1), # 3 hold
    dict(hip_h=28.0, sh_h=22.0, reach=14.0, head_up=0.8, fore_ang=55.0, eyes="half", tail_up=0.3),               # 4 rise
    dict(hip_h=27.5, sh_h=25.0, reach=6.0, head_up=1.0, rear_lift=0.45, eyes="half", fore_ang=30.0),             # 5 hind leg starts back
    dict(hip_h=27.5, sh_h=24.0, reach=8.0, head_up=1.0, rear_lift=1.0, eyes="closed", fore_ang=35.0),            # 6 hind leg stretched
    dict(hip_h=27.5, sh_h=26.5, reach=2.0, head_up=1.0, rear_lift=0.25, fore_ang=20.0),                          # 7 settling
]


def stretch(svg, i):
    stretch_cat(svg, **STRETCH_POSES[i])


# ---------- curl up to sleep ----------
def curl_cat(svg, c, br=0.0, tw=0.0):
    """c = 0 loaf, 0.5 half curled, 1 curled with the tail over the nose; br breathes; tw twitches an ear."""
    cx = 86.0
    ry = 14.8 + 4.5 * c
    rx = 34.5 - 5.0 * c
    cy = GROUND - 0.8 * ry - 0.8
    sy = 1.0 + 0.045 * br
    g = f'transform="translate({cx} {GROUND}) scale(1 {sy:.3f}) translate({-cx} {-GROUND})"'
    inner = Svg()
    inner.n = svg.n + 500
    loaf_pts = ellipse_pts(cx, cy, rx, ry, 0, 24, squash=lambda a: 0.8 if math.sin(a) > 0 else 1.0)
    d = path_from(loaf_pts)
    inner.path(d, inner.grad(FUR_TOP, FUR_BOT))
    cid = inner.clip(d)
    st = []
    for k in range(5):
        x = cx - 22 + k * 9.5
        st.append(f'<path d="M{x:.2f},{cy-ry-1:.2f} Q{x+3:.2f},{cy-ry*0.5:.2f} {x+1:.2f},{cy:.2f}" stroke="{STRIPE}" stroke-width="2.6" fill="none" stroke-linecap="round"/>')
    inner.group(st, f'clip-path="url(#{cid})"')
    inner.path(d, "none")
    inner.path(path_from(ellipse_pts(cx - 24, cy + ry * 0.8, 6.0, 2.8)), WHITE)
    svg.defs += inner.defs
    svg.body.append(f"<g {g}>" + "".join(inner.body) + "</g>")
    # head: lifts at c = 0, tucked down onto the forepaws at c = 1
    hx = cx + lerp(31.0, 27.0, c)
    hy = lerp(cy - 12.0, cy - 2.0, c) + 0.5 * br
    inner2 = Svg()
    inner2.n = svg.n + 900
    paws = path_from(ellipse_pts(cx + 29, cy + ry * 0.78, 8.2, 3.4))
    svg.path(paws, WHITE)
    head(svg, hx, hy, tilt=lerp(-2.0, 38.0, c), eyes="half" if c < 0.2 else "closed", ear_l=tw * 0.4 - 4 * c, ear_r=tw - 5 * c, scale=0.98)
    # tail: along the ground, round the front, tip over the nose
    wrap = [(cx - 31, cy + 5.0), (cx - 20, cy + ry * 0.8 - 3.5), (cx + 4, cy + ry * 0.8 - 3.2), (cx + 30, cy + ry * 0.8 - 3.5)]
    tip = (cx + 41, lerp(cy + ry * 0.8 - 3.5, cy - 3.0, c))
    pts = [(lerp(wp[0], wp[0], c), wp[1]) for wp in wrap] + [tip]
    tail(svg, (cx - 30, cy + 3.0), pts[1:], w=6.4)


def nap(svg, i):
    """0-2 curling in, 3-6 breathing, 7-8 ear twitch."""
    if i < 3:
        curl_cat(svg, [0.0, 0.5, 1.0][i])
    elif i < 7:
        curl_cat(svg, 1.0, br=[0.0, 0.6, 1.0, 0.6][i - 3])
    else:
        curl_cat(svg, 1.0, br=0.2, tw=[-16.0, 7.0][i - 7])
# ---------- the pounce (A) ----------
# One connected silhouette, keyed by phase (timing lives in POUNCE_TIMING, mirrored by the shader):
# notice, crouch (2), wiggle (2, played back and forth), launch, flight (2: stretch, apex hang),
# landing (2: front paws first, then the hind legs swing under), settle (2: pin, head down, tail flick).
# Planted paws keep the same cell x through crouch and wiggle (the cat hasn't moved yet) and through
# landing and settle (it has arrived), so they never slide.
HIND0, FORE0 = 68.0, 114.0      # paws before the leap (cell x)
FORE1 = 124.0                   # front paws where they land
P_KEYS = [
    # rump, chest, head (x, y, tilt), hind paw (x, y, reach), fore paw (x, y, reach), tail [3], ears
    dict(rump=(66, 77), chest=(110, 78), head=(125, 69, -2), hind=(HIND0, 103, 0), fore=(FORE0, 103, 0),
         tail=[(52, 74), (40, 74), (29, 77)], ears=(6, 8)),                                          # 0 notice
    dict(rump=(66, 79), chest=(110, 85), head=(125, 78, -3), hind=(HIND0, 103, 0), fore=(FORE0, 103, 0),
         tail=[(52, 78), (40, 80), (28, 82)], ears=(6, 8)),                                          # 1 crouch, going down
    dict(rump=(67, 80), chest=(110, 90), head=(125, 84, -4), hind=(HIND0, 103, 0), fore=(FORE0, 103, 0),
         tail=[(52, 81), (40, 83), (28, 85)], ears=(6, 8)),                                          # 2 crouch, low
    dict(rump=(65, 77), chest=(110, 90), head=(125, 84, -4), hind=(HIND0, 103, 0), fore=(FORE0, 103, 0),
         tail=[(51, 79), (39, 81), (28, 80)], ears=(6, 8)),                                          # 3 wiggle, rear up left
    dict(rump=(69, 77), chest=(110, 90), head=(125, 84, -4), hind=(HIND0, 103, 0), fore=(FORE0, 103, 0),
         tail=[(55, 79), (43, 81), (31, 85)], ears=(6, 8)),                                          # 4 wiggle, rear up right
    dict(rump=(66, 76), chest=(108, 72), head=(123, 63, -12), hind=(40, 103, 1), fore=(130, 80, 1),
         tail=[(52, 75), (39, 77), (27, 78)], ears=(-2, 0)),                                         # 5 launch: hind legs push straight
    dict(rump=(72, 70), chest=(114, 64), head=(129, 56, -6), hind=(46, 84, 1), fore=(140, 72, 1),
         tail=[(58, 68), (44, 68), (31, 66)], ears=(-4, -2)),                                        # 6 flight: stretched long
    dict(rump=(74, 68), chest=(115, 66), head=(130, 58, -2), hind=(47, 80, 1), fore=(138, 78, 1),
         tail=[(60, 66), (46, 64), (33, 61)], ears=(-4, -2)),                                        # 7 apex hang, paws reaching down
    dict(rump=(84, 72), chest=(118, 84), head=(133, 78, 6), hind=(62, 88, 1), fore=(FORE1, 103, 0),
         tail=[(70, 68), (56, 66), (43, 62)], ears=(0, 2)),                                          # 8 landing: front paws first, chest dips
    dict(rump=(80, 79), chest=(117, 88), head=(132, 82, 8), hind=(80, 103, 0), fore=(FORE1, 103, 0),
         tail=[(66, 76), (53, 76), (41, 74)], ears=(2, 4)),                                          # 9 hind legs swing under
    dict(rump=(79, 80), chest=(116, 90), head=(132, 89, 18), hind=(80, 103, 0), fore=(FORE1, 103, 0),
         tail=[(65, 78), (52, 79), (40, 74)], ears=(4, 6)),                                          # 10 pin: head down at the paws
    dict(rump=(79, 80), chest=(116, 90), head=(132, 89, 18), hind=(80, 103, 0), fore=(FORE1, 103, 0),
         tail=[(65, 78), (52, 79), (42, 68)], ears=(4, 6)),                                          # 11 pin, tail flick
]
# (frame, seconds, progress of the leap at the end of it): the shader plays this table (POUNCE_SEQ).
POUNCE_TIMING = [(0, 0.2, 0.0), (1, 0.2, 0.0), (2, 0.2, 0.0), (3, 0.12, 0.0), (4, 0.12, 0.0), (3, 0.12, 0.0),
                 (4, 0.12, 0.0), (5, 0.12, 0.2), (6, 0.1, 0.62), (7, 0.13, 0.9), (8, 0.08, 1.0), (9, 0.07, 1.0),
                 (10, 0.2, 1.0), (11, 0.2, 1.0)]


def pounce(svg, i):
    k = P_KEYS[i]
    svg.dy = 0.0
    rump, chest = k["rump"], k["chest"]
    arch = -2.0 if i in (6, 7) else (1.5 if i in (2, 3, 4) else 0.0)
    mid = ((rump[0] + chest[0]) / 2, (rump[1] + chest[1]) / 2 + 3.0 + arch)
    hip, sho = (rump[0] + 3, rump[1] + 6), (chest[0] - 3, chest[1] + 4)
    hx, hy, hr = k["hind"]
    fx, fy, fr = k["fore"]
    # far legs a little behind the near ones (on landing the front paws are together)
    leg(svg, (hip[0] + 3, hip[1] - 1), (hx + 3, hy), 18.5, 17.5, -1, 7.0, True, reach=bool(hr))
    leg(svg, (sho[0] + 3, sho[1] - 1), (fx + 3, fy), 18.5, 17.5, 1, 7.0, True, reach=bool(fr))
    tail(svg, (rump[0] - 2, rump[1] - 3), k["tail"])
    body(svg, [rump, mid, chest], [27, 25, 26])
    leg(svg, hip, (hx, hy), 18.5, 17.5, -1, 7.8, False, reach=bool(hr))
    leg(svg, sho, (fx, fy), 18.5, 17.5, 1, 7.8, False, reach=bool(fr))
    hx_, hy_, tl = k["head"]
    head(svg, hx_, hy_, tilt=tl, eyes="open", ear_l=k["ears"][0], ear_r=k["ears"][1], mouth=(i in (6, 7)))


# ---------- frame registry (order and counts come from art/atlas-layout.json) ----------
def gait_draw(name):
    g = GAITS[name]
    return lambda s, i: draw_gait(s, g, i / g.N)


DRAW = {
    "walk": gait_draw("walk"), "run": gait_draw("run"), "stalk": gait_draw("stalk"),
    "pounce": pounce, "sit": sit, "loaf": loaf, "groom": groom, "stretch": stretch, "nap": nap,
}
# scale and the rig x that is centered in the cell, per animation
SIZE = {"walk": (GAITS["walk"].scale, GAITS["walk"].pivot), "run": (GAITS["run"].scale, GAITS["run"].pivot),
        "stalk": (GAITS["stalk"].scale, GAITS["stalk"].pivot),
        "pounce": (1.12, 82.0), "sit": (1.2, 88.0), "loaf": (1.2, 90.0), "groom": (1.2, 90.0),
        "stretch": (1.15, 92.0), "nap": (1.25, 90.0)}


def frame_list():
    out = []
    for a in LAYOUT["animations"]:
        assert a["first"] == len(out), (a["name"], a["first"], len(out))
        for i in range(a["frames"]):
            out.append((a["name"], i))
    return out


# ---------- checks ----------
def check_gait(name, report=True):
    """Planted-paw drift (world space) and the other gait numbers it prints."""
    g = GAITS[name]
    lay = ANIM[name]
    assert abs(g.stride - g.speed * g.N / (g.fps * g.scale)) < 1e-9
    world_speed = g.speed * 0.66           # pt/s at the default size
    cell_stride = g.stride * g.scale       # cell points traveled per cycle (size 1)
    worst = 0.0
    rows = []
    names = ["near_hind", "near_fore", "far_hind", "far_fore"]
    for key in names:
        stance = {}
        for i in range(g.N):
            t = i / g.N
            lg = gait_pose(g, t)["legs"][key]
            if lg["planted"]:
                u = (t - g.offs[names.index(key)]) % 1.0      # cycle fraction since this stance began
                wx = lg["toe"][0] + g.stride * u                # the body has moved stride * u in the world
                stance.setdefault(round((t - u) % 1.0, 6), []).append((i, wx))
        for st, lst in stance.items():
            xs = [w for _, w in lst]
            drift = (max(xs) - min(xs)) * g.scale * 0.66        # world points at the default size
            worst = max(worst, drift)
            rows.append((key, [i for i, _ in lst], drift))
    down = [sum(1 for k in ("near_hind", "near_fore", "far_hind", "far_fore") if gait_pose(g, i / g.N)["legs"][k]["planted"]) for i in range(g.N)]
    peak = 0.0
    for i in range(g.N * 8):
        P = gait_pose(g, i / (g.N * 8))
        for lg in P["legs"].values():
            peak = max(peak, FOOT_Y - lg["toe"][1])
    if report:
        print(f"[{name}] frames {g.N} at {g.fps} fps, cycle {g.T:.4f} s, stride {g.stride:.2f} rig units = {cell_stride:.2f} cell pt "
              f"({cell_stride * 0.66:.2f} world pt at size 0.66)")
        print(f"[{name}] ground speed {cell_stride / g.T * 0.66:.3f} pt/s at size 0.66 (cell {cell_stride / g.T:.3f} pt/s at size 1); "
              f"shader walk speed target {world_speed:.3f}")
        print(f"[{name}] feet down per frame {down}; peak paw lift {peak:.2f} rig units; max planted-paw drift {worst:.4f} world pt")
    return dict(worst=worst, down=down, peak=peak, rows=rows)


def checks():
    for n in ("walk", "run", "stalk"):
        r = check_gait(n)
        g = GAITS[n]
        assert r["worst"] < 0.05, (n, r["worst"])
        if n == "walk":
            assert min(r["down"]) >= 2, r["down"]
            assert abs(g.speed * 0.66 - 42.0) < 0.05, "walk must match the shader's 42 pt/s at the default size"
    # layout bookkeeping
    assert LAYOUT["columns"] * LAYOUT["cell_px"][0] <= 2048 and (len(frame_list()) + LAYOUT["columns"] - 1) // LAYOUT["columns"] * LAYOUT["cell_px"][1] <= 2048


def main(out):
    checks()
    fd = os.path.join(out, "frames")
    os.makedirs(fd, exist_ok=True)
    cw, ch = LAYOUT["cell_px"]
    cols = LAYOUT["columns"]
    S_ = LAYOUT["scale"]
    assert int(W * S_) == cw and int(H * S_) == ch
    frames = frame_list()
    pngs = []
    for n, (name, i) in enumerate(frames):
        s = Svg()
        DRAW[name](s, i)
        sp = os.path.join(fd, f"{n:02d}-{name}-{i:02d}.svg")
        scale, pivot = SIZE[name]
        open(sp, "w").write(s.text(scale, pivot))
        pp = sp[:-4] + ".png"
        subprocess.run(["magick", "-background", "none", sp, pp], check=True)
        if name != "z":
            subprocess.run(["magick", pp, "(", "+clone", "-alpha", "extract", "-morphology", "Dilate", "Disk:1.3", "-blur", "0x0.5",
                            "-background", "#fff3e2", "-alpha", "shape", "-channel", "A", "-evaluate", "multiply", "0.55", "+channel", ")",
                            "+swap", "-compose", "over", "-composite", pp], check=True)
        # nothing may touch the cell edge
        bb = subprocess.run(["magick", pp, "-alpha", "extract", "-threshold", "2%", "-trim", "-format", "%w %h %X %Y", "info:"],
                            capture_output=True, text=True, check=True).stdout.split()
        bw, bh, bx, by = int(bw_ := bb[0]), int(bb[1]), int(bb[2].lstrip("+")), int(bb[3].lstrip("+"))
        if bx < 1 or by < 1 or bx + bw > cw - 1 or by + bh > ch - 1:
            print(f"WARNING: frame {n} {name}-{i} touches the cell edge (bbox {bw}x{bh}+{bx}+{by})")
        pngs.append(pp)
    rows = (len(pngs) + cols - 1) // cols
    args = ["magick", "-size", f"{cw * cols}x{ch * rows}", "xc:none"]
    for n, pp in enumerate(pngs):
        args += [pp, "-geometry", f"+{(n % cols) * cw}+{(n // cols) * ch}", "-composite"]
    args += ["-depth", "8", "-define", "png:color-type=6", "-define", "png:compression-level=9", os.path.join(out, "cat-atlas.png")]
    subprocess.run(args, check=True)
    print(len(pngs), "frames,", rows, "rows,", cw * cols, "x", ch * rows, "px")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
