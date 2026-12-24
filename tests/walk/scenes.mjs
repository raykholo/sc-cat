// The scenes walk.mjs plays: a real SolidCat window, a pointer script, and the energy setting.
const FPS = 30;
export const ENERGY = ['calm', 'playful', 'zoomies', 'chaos'];

// The live window at 1600 x 1000: the overlay's view is the whole window under the title bar, with what floats
// over it: [kind, [x, y, width, height]], kinds 0 panel, 1 bar, 2 menu, 3 gizmo, 4 the Save button.
const VIEW = [1600, 966];
const TITLE = 34;
const down = (kind, x, y, w, h) => [kind, [x, y - TITLE, w, h]];
const FLOOR = [1, [0, 909, VIEW[0], 1]];
const WINDOW = [
  FLOOR, down(1, 102, 41, 1492, 118), down(1, 7, 41, 89, 118), down(0, 7, 165, 250, 374),
  down(1, 610, 905, 381, 39), down(1, 7, 950, 1587, 42), down(3, 1479, 180, 92, 116),
];
// Side panels that reach down to the cat's floor, so it can climb them.
const PANELS = [...WINDOW.filter(e => e[1][3] !== 374), down(0, 7, 520, 250, 424), down(0, 1290, 600, 304, 344)];
// A tall panel up to the ribbon, which leaves no room on top.
const TALL = [...WINDOW.filter(e => e[1][3] !== 374), down(0, 7, 165, 250, 779), down(0, 1290, 165, 304, 779)];
const NARROW = { view: [700, 560], edges: [[1, [0, 500, 700, 1]], [1, [8, 8, 684, 110]], [1, [160, 498, 381, 39]], [1, [8, 515, 684, 40]]] };

const rnd = seed => () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const tour = stops => t => {
  for (const [a, b, secs, hold] of stops) {
    if (t < secs) return [a[0] + (b[0] - a[0]) * t / secs, a[1] + (b[1] - a[1]) * t / secs];
    t -= secs; if (t < hold) return b; t -= hold;
  }
  return stops.at(-1)[1];
};
const inRect = (p, e) => p[0] >= e[1][0] && p[0] <= e[1][0] + e[1][2] && p[1] >= e[1][1] && p[1] <= e[1][1] + e[1][3];

export const scene = (name, o) => {
  const { view = VIEW, edges = WINDOW, seconds = 40, energy = 1, pointer = () => [-1, -1], size = .66, scale = 1, values = {}, buttons = () => 0, clicks = () => 0, activity = () => 0, fps = FPS, ...rest } = o;
  const frames = [];
  let before = null;
  for (let i = 0; i < seconds * fps; i++) {
    const time = i / fps, p = pointer(time);
    const now = typeof edges === 'function' ? edges(time) : edges;
    const v = new Array(16).fill(-1); v[7] = 0; v[12] = 0; v[13] = 12; v[14] = 0; v[15] = 0;
    for (const [k, x] of Object.entries(values)) v[k] = typeof x === 'function' ? x(time) : x;
    const over = now.some(e => e[1][3] > 2 && inRect(p, e));
    frames.push({ view, edges: now, time, frame: i, scale, size, energy: typeof energy === 'function' ? energy(time) : energy, pointer: p, clicks: clicks(time), buttons: buttons(time), activity: activity(time) | (over ? 4 : 0), values: v, reduced: false, moved: before !== null && before !== now });
    before = now;
  }
  return { name, frames, ...rest };
};

// Speed limits in points a second at the default size, and how much of the time the cat keeps still.
const slow = { 0: { top: 26, sat: .6 }, 1: { top: 45, sat: 0 }, 2: { top: 175, sat: 0 }, 3: { top: 220, sat: 0 } };
const pace = energy => ({ top, sat }) => [
  ...(top > slow[energy].top ? [`walks at ${top.toFixed(0)} points a second, the limit is ${slow[energy].top}`] : []),
  ...(sat < slow[energy].sat ? [`keeps still ${(sat * 100).toFixed(0)}% of the time, at least ${slow[energy].sat * 100}% expected`] : []),
];
const W = VIEW[0], H = VIEW[1];
const corner = ({ middle, last }) => (Math.abs(middle.at(-1) - (last.view[0] - 64)) > 30 ? [`ends at ${middle.at(-1).toFixed(0)}, not in the corner`] : []);

export const SCENES = [];
for (const energy of [0, 1, 2, 3]) {
  const e = ENERGY[energy], add = (name, o) => SCENES.push(scene(`${e}: ${name}`, { energy, expect: pace(energy), ...o }));
  const wander = seed => { const r = rnd(seed + energy * 31); const stops = []; let at = [800, 500]; for (let i = 0; i < 40; i++) { const to = [20 + r() * (W - 40), 20 + r() * (H - 40)]; stops.push([at, to, .3 + r() * 1.5, r() * 3]); at = to; } return tour(stops); };
  add('pointer wanders over the window', { pointer: wander(7), seconds: 60 });
  add('pointer wanders, side panels to climb', { pointer: wander(11), edges: PANELS, seconds: 60 });
  add('pointer wanders, tall panels', { pointer: wander(13), edges: TALL, seconds: 60 });
  add('small window', { pointer: t => { const p = wander(17)(t); return [p[0] * 700 / W, p[1] * 560 / H]; }, ...NARROW, seconds: 40 });
  add('pointer shakes in place', { pointer: t => [800 + 30 * Math.sin(t * 9), 600 + 12 * Math.cos(t * 7)], seconds: 30 });
  add('pointer circles', { pointer: t => [700 + 260 * Math.cos(t * 2), 560 + 200 * Math.sin(t * 2)], seconds: 30 });
  add('pointer at the edge of the view bar', { pointer: t => [610 + 14 * Math.sin(t * 5), 860 + 10 * Math.cos(t * 4)], seconds: 30 });
  add('pointer to the right edge and the ribbon', { pointer: tour([[[800, 500], [1590, 700], 1, 12], [[1590, 700], [1580, 140], 1, 12], [[1580, 140], [800, 128], 1, 12], [[800, 128], [10, 600], 1, 12]]), seconds: 55 });
  add('pointer to the top of a side panel', { edges: PANELS, pointer: tour([[[800, 500], [1440, 550], 1, 2], [[1440, 550], [1350, 552], .5, 6], [[1350, 552], [1560, 548], .5, 25], [[1560, 548], [700, 700], .5, 20]]), seconds: 60 });
  add('pointer rests, then leaves', { pointer: t => (t < 1 ? [800 - 300 * t, 700] : t < 30 ? [500, 700] : [-1, -1]), seconds: 120, expect: r => [...pace(energy)(r), ...corner(r)] });
  add('a panel opens on the cat', { edges: (a => t => (t < 8 ? WINDOW : a))([...WINDOW, down(0, 1290, 400, 304, 544)]), pointer: t => (t < 2 ? [400 + 200 * t, 700] : [1400, 300]), seconds: 30, expect: undefined });
  add('the yarn ball', { values: { 14: 256 }, pointer: t => (t < 10 ? [400, 400] : t < 12 ? [800, 900] : t < 14 ? [800 - 250 * (t - 12), 900 - 200 * (t - 12)] : [300, 400]), buttons: t => (t > 11 && t < 13.6 ? 1 : 0), seconds: 50, expect: undefined });
  add('Save reminder', { edges: [...WINDOW, [4, [84, -26, 24, 20]]], values: { 14: 32 }, pointer: t => [900 + 40 * t, 500].map((v, i) => (i ? v : clamp(v, 0, 1200))), seconds: 60 });
  add('clicked', { clicks: t => Math.floor(t / 7), pointer: t => [500 + 100 * Math.floor(t / 7), 860], seconds: 40 });
  add('handed back by the agent', { values: { 14: t => (t > 3 && t < 9 ? 64 : 0) }, pointer: t => (t < 3 ? [700, 500] : [clamp(1500 - 250 * (t - 3), 60, 1500), 400]), seconds: 30, expect: undefined });
}
SCENES.push(scene('calm: left alone', { energy: 0, seconds: 300, pointer: () => [700, 500], expect: ({ sat, top }) => [...(sat < .95 ? [`still only ${(sat * 100).toFixed(0)}% of the time`] : []), ...(top > 0 ? ['walks with nothing to do'] : [])] }));
// The cat follows the pointer to the left, then the energy is turned down: it strolls home and stays there.
SCENES.push(scene('calm: turned down from playful', { energy: t => (t < 25 ? 1 : 0), seconds: 120, pointer: t => (t < 2 ? [800 - 200 * t, 700] : [380, 700 + 4 * Math.sin(t)]), expect: r => corner(r) }));
SCENES.push(scene('calm: turned down on a panel', { energy: t => (t < 30 ? 1 : 0), edges: PANELS, seconds: 130, pointer: tour([[[800, 500], [1440, 550], 1, 90]]) }));
SCENES.push(scene('playful: double size', { energy: 1, size: 1.32, seconds: 60, edges: PANELS, pointer: t => [800 + 780 * Math.sin(t * .5), 500 + 450 * Math.cos(t * .31)] }));
SCENES.push(scene('zoomies: 2x display at 60 frames', { energy: 2, scale: 2, fps: 60, seconds: 40, edges: PANELS, pointer: t => [800 + 780 * Math.sin(t * .5), 500 + 450 * Math.cos(t * .31)] }));

// What a visitor sees at 1400 x 900: the cat gets everywhere, each place within a set time. These once passed while
// the app's cat stood still for good: the host's work limit (budget.mjs) was not part of the test.
const SMALL = [1400, 866];
const DEFAULT = [[1, [0, 809, 1400, 1]], [1, [509, 771, 382, 40]], [3, [1252.64, 128, 143.36, 143.36]], [0, [7, 815, 1386, 44]], [1, [263, 817, 1068, 40]], [0, [7, 131, 250, 140]]];
const FULL = [...DEFAULT, [0, [1143, 316, 250, 494]], [1, [8, 8, 80, 110]], [1, [96, 8, 1296, 110]], [4, [330, -26, 24, 20]], [2, [500, 120, 220, 180]], [2, [724, 160, 200, 160]], [0, [264, 131, 200, 60]], [1, [300, 200, 90, 30]], [1, [980, 200, 90, 30]], [1, [980, 240, 90, 30]]];
const near = (x, y) => t => [x + 18 * Math.sin(t * 4), y + 8 * Math.cos(t * 3)];
const by = (what, secs, test) => ({ seen, middle }) => {
  const at = seen.findIndex((f, i) => test(f, middle[i]));
  return at < 0 || seen[at].time > secs ? [`${what}: ${at < 0 ? 'never' : `only after ${seen[at].time.toFixed(0)} s`}, expected within ${secs} s`] : [];
};
// (Left alone, chaos soon runs about on its own, so only calmer cats must wait beside the pointer.)
const all = (...tests) => r => tests.flatMap(test => test(r));
const LEAP_UP = f => f.act === 1 && f.phase === 1, ACROSS = f => f.act === 1 && f.phase === 12, IN_HOLE = f => f.act === 3 && f.phase === 5;
// A plate seen from above at a slant with a pocket in it, as the host's depth picture shows it (a value per 4 x 4 points).
const plate = (() => {
  const width = 350, height = 217, data = new Uint8Array(width * height), cx = 165, cy = 95, hx = 14, hy = 11;
  for (let y = 45; y < 150; y++) for (let x = 70; x < 270; x++) {
    const inside = ((x - cx) / hx) ** 2 + ((y - cy) / hy) ** 2 < 1;
    data[y * width + x] = Math.round(150 - .25 * (y - cy) + (inside ? 14 + 1.4 * (y - cy + hy) : 0));
  }
  return { width, height, data };
})();
// The bolted flange sample as the app first shows it, at a slant from the front right: a bore through a hub whose rim is
// the only room beside it, and six small holes around it.
const flange = (() => {
  const width = 350, height = 217, data = new Uint8Array(width * height), far = new Float32Array(width * height);
  const sin = Math.sin(.61548), cos = Math.cos(.61548), mx = 834, my = 512 - 34, R = 285, hub = 125, bore = 68, bolt = 26, ring = 200, low = 50, high = 145;
  const solid = (x, y, z) => {
    const r = Math.hypot(x, y); if (z < 0 || z > high || r > R || r < bore) return false;
    if (z > low) return r < hub;
    for (let i = 0; i < 6; i++) if (Math.hypot(x - ring * Math.cos(i * Math.PI / 3 + .3), y - ring * Math.sin(i * Math.PI / 3 + .3)) < bolt) return false;
    return true;
  };
  let near_ = Infinity, last = 0;
  for (let j = 0; j < height; j++) for (let i = 0; i < width; i++) {
    const u = i * 4 + 2 - mx, v = my - (j * 4 + 2);
    for (let t = -500; t < 500; t += 1) if (solid(u, -v * -sin + t * cos, v * cos - t * sin + low)) { far[j * width + i] = t + 1000; near_ = Math.min(near_, t); last = Math.max(last, t); break; }
  }
  for (let k = 0; k < far.length; k++) if (far[k]) data[k] = 1 + Math.round((far[k] - 1000 - near_) / (last - near_) * 254);
  return { width, height, data };
})();
for (const energy of [1, 2, 3]) {
  const e = ENERGY[energy], small = o => ({ view: SMALL, edges: DEFAULT, energy, ...o });
  SCENES.push(scene(`${e}: to the left end over the toolbar`, small({ seconds: 45, pointer: near(168, 640), expect: all(by('on the toolbar', 25, ACROSS), by('in the left half', 30, (f, x) => x < 700), ...(energy < 3 ? [by('at the left end', 45, (f, x) => x < 260)] : [])) })));
  SCENES.push(scene(`${e}: and back to the right`, small({ seconds: 80, pointer: t => near(t < 40 ? 168 : 1250, 640)(t), expect: by('right of the toolbar again', 75, (f, x) => f.time > 40 && x > 1000) })));
  SCENES.push(scene(`${e}: pointer rests over the toolbar`, small({ seconds: 60, pointer: near(700, 600), expect: r => energy === 1 && r.seen.filter((f, i) => i && ACROSS(f) && !ACROSS(r.seen[i - 1])).length > 1 ? ['hops back and forth over the toolbar'] : [] })));
  SCENES.push(scene(`${e}: up a wall`, small({ seconds: 60, pointer: near(700, 400), expect: by('on a wall', 45, LEAP_UP) })));
  SCENES.push(scene(`${e}: a full window, sixteen surfaces`, small({ edges: FULL, seconds: 80, pointer: t => near(t < 45 ? 168 : 1000, 640)(t), expect: all(by('in the left half', 40, (f, x) => x < 700), by('on a wall', 80, LEAP_UP)) })));
  SCENES.push(scene(`${e}: into a hole of the bolted flange`, small({ depth: flange, mayHide: true, seconds: 240, pointer: near(300, 640), expect: by('in the hole', 200, IN_HOLE) })));
  SCENES.push(scene(`${e}: into a hole of the part`, small({ depth: plate, mayHide: true, seconds: 90, pointer: near(1100, 640), expect: all(by('in the hole', 75, IN_HOLE), by('back on the floor', 90, (f, x) => f.time > 20 && f.act === 0 && f.mode === 2)) })));
}
