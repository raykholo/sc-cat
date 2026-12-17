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
