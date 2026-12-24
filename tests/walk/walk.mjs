// Runs the cat's real shader frame by frame, as SolidCraft does, and checks what it does:
//   - every drawn part of the cat is in the view, and clear of each panel, bar, menu, or gizmo
//   - it never paces back and forth in place
//   - calm mostly sits, playful walks
//   - the host accepts every frame (one click target, finite boxes)
//   - a habit (acts 8 to 10) never starts during a climb, a ride, a dive, or a tree visit
//
//   node walk.mjs [folder with the .wgsl sources] [--measure] [--packed=pointer-cat.wgsl] [--record=file]
//   --measure prints the numbers and never fails (for comparing two versions of the shader).
//   --packed plays the shader of the package (scripts/wgsl-minify.py) in place of the sources.
//   --record writes what every frame drew, as numbers: two runs that did the same give the same file.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PNG } from 'pngjs';
import { create, globals } from 'webgpu';
import { withBudget, BUDGET } from './budget.mjs';
import { SCENES } from './scenes.mjs';

Object.assign(globalThis, globals);
const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2).filter(a => !a.startsWith('--'));
const measure = process.argv.includes('--measure');
const only = process.argv.find(a => a.startsWith('--only='))?.slice(7);
const packed = process.argv.find(a => a.startsWith('--packed='))?.slice(9);
const record = process.argv.find(a => a.startsWith('--record='))?.slice(9);
const src = resolve(args[0] ?? resolve(here, '../../src'));
const layout = readFileSync(resolve(process.env.ATLAS_LAYOUT ?? '.lane/atlas-layout.wgsl'), 'utf8');

// What the host declares for an overlay (crates/craft-plugin/src/shader.rs), for compute passes.
const PRELUDE = `
struct ScHost {
    size: vec2<f32>, time: f32, scale: f32, right: vec4<f32>, up: vec4<f32>, forward: vec4<f32>,
    top: vec4<f32>, bottom: vec4<f32>, accent: vec4<f32>, text: vec4<f32>,
    dark: f32, frame: f32, state_size: vec2<f32>, settings: vec4<f32>,
    pointer: vec2<f32>, clicks: u32, reduced_motion: f32, activity: u32, edge_count: u32, unsaved: u32, unsaved_minutes: f32,
    sc_edges: array<vec4<f32>, 16>, sc_edge_kinds: array<vec4<u32>, 4>, sc_values: array<vec4<f32>, 4>, buttons: u32,
}
@group(0) @binding(0) var<uniform> sc: ScHost;
@group(0) @binding(1) var sc_clamp: sampler;
@group(0) @binding(7) var sc_state: texture_2d<f32>;
@group(0) @binding(8) var sc_state_prev: texture_2d<f32>;
@group(0) @binding(10) var sc_atlas: texture_2d<f32>;
@group(0) @binding(11) var sc_depth: texture_2d<f32>;
struct ScStatePixel { texel: vec2<u32>, uv: vec2<f32>, }
struct ScSprite { rect: vec4<f32>, show: u32, clicks: u32, }
struct ScSpritePixel { uv: vec2<f32>, position: vec2<f32>, index: u32, }
struct ScEdge { rect: vec4<f32>, kind: u32, }
fn sc_edge(i: u32) -> ScEdge {
    if i >= min(sc.edge_count, 16u) { return ScEdge(vec4<f32>(0.0), 0u); }
    return ScEdge(sc.sc_edges[i], sc.sc_edge_kinds[i / 4u][i % 4u]);
}
fn sc_value(i: u32) -> f32 { if i >= 16u { return 0.0; } return sc.sc_values[i / 4u][i % 4u]; }
fn sc_palette(i: u32) -> vec4<f32> { return vec4<f32>(0.0); }
fn sc_atlas_sample(cell: vec4<f32>, uv: vec2<f32>) -> vec4<f32> {
    let pixel = cell.xy + clamp(uv * cell.zw, vec2<f32>(0.5), max(vec2<f32>(0.5), cell.zw - vec2<f32>(0.5)));
    let colour = textureSampleLevel(sc_atlas, sc_clamp, pixel / vec2<f32>(textureDimensions(sc_atlas)), 0.0);
    return vec4<f32>(colour.rgb * colour.a, colour.a);
}
${packed ? 'fn sc_mask_load(cell: vec4<f32>, uv: vec2<f32>) -> vec4<u32> { return vec4<u32>(0u); }' : 'fn coat_sample(r: vec4<f32>, tex: vec2<f32>) -> vec4<f32> { return sc_atlas_sample(r, tex); }'}
`;
const FILES = ['cat-space', 'cat-act', 'cat-ride', 'cat-hole', 'cat-climb', 'cat-idle', 'cat-tree', 'cat-yarn', 'pointer-cat'];
const cat = `var<private> sc_loop_budget: u32 = ${BUDGET}u;\n` + withBudget(packed ? readFileSync(packed, 'utf8') : layout + FILES.map(f => readFileSync(resolve(src, `${f}.wgsl`), 'utf8')).join('\n'));
const STATE = `${PRELUDE}${cat}
@group(1) @binding(0) var sc_next: texture_storage_2d<rgba16float, write>;
@group(1) @binding(1) var<storage, read_write> spent: atomic<u32>;
@compute @workgroup_size(16, 6)
fn step_state(@builtin(global_invocation_id) id: vec3<u32>) {
    textureStore(sc_next, vec2<i32>(id.xy), state(ScStatePixel(id.xy, (vec2<f32>(id.xy) + 0.5) / sc.state_size)));
    atomicMax(&spent, ${BUDGET}u - sc_loop_budget);
}`;
// Per frame: the four sprites, three state texels, plus the extent of the drawn cat. \`bad\` counts opaque
// samples outside the view or more than SLACK points inside a listed rectangle.
const PLACE = `${PRELUDE}${cat}
const SC_GRID = vec2<u32>(85u, 55u);
const SLACK = 3.0;
struct Extent { lo_x: atomic<i32>, lo_y: atomic<i32>, hi_x: atomic<i32>, hi_y: atomic<i32>, solid: atomic<u32>, out: atomic<u32>, over: atomic<u32>, kinds: atomic<u32>, }
struct Frame { sprites: array<ScSprite, 4>, visit: vec4<f32>, act: vec4<f32>, goal: vec4<f32>, }
@group(1) @binding(0) var<storage, read_write> frame: Frame;
@group(1) @binding(1) var<storage, read_write> extent: Extent;
@compute @workgroup_size(1)
fn read_place() {
    for (var i = 0u; i < 4u; i++) { frame.sprites[i] = place(i); }
    frame.visit = textureLoad(sc_state, vec2<i32>(0, 0), 0);
    frame.act = textureLoad(sc_state, vec2<i32>(4, 0), 0);
    frame.goal = textureLoad(sc_state, vec2<i32>(15, 0), 0);
    atomicStore(&extent.lo_x, 999999); atomicStore(&extent.lo_y, 999999); atomicStore(&extent.hi_x, -999999); atomicStore(&extent.hi_y, -999999);
    atomicStore(&extent.solid, 0u); atomicStore(&extent.out, 0u); atomicStore(&extent.over, 0u); atomicStore(&extent.kinds, 0u);
}
@compute @workgroup_size(17, 11)
fn read_cat(@builtin(global_invocation_id) id: vec3<u32>) {
    let s = frame.sprites[0];
    if s.show == 0u { return; }
    let uv = (vec2<f32>(id.xy) + 0.5) / vec2<f32>(SC_GRID);
    let p = s.rect.xy + uv * s.rect.zw;
    if overlay(ScSpritePixel(uv, p * sc.scale, 0u)).a < 0.4 { return; }
    let q = vec2<i32>(round(p * 16.0));
    atomicMin(&extent.lo_x, q.x); atomicMin(&extent.lo_y, q.y); atomicMax(&extent.hi_x, q.x); atomicMax(&extent.hi_y, q.y);
    atomicAdd(&extent.solid, 1u);
    let v = sc.size / sc.scale;
    if any(p < vec2<f32>(0.0)) || any(p > v) { atomicAdd(&extent.out, 1u); }
    for (var i = 0u; i < min(sc.edge_count, 16u); i++) {
        let e = sc_edge(i);
        if e.kind > 3u || e.rect.w <= 2.0 { continue; }
        let lo = e.rect.xy + SLACK; let hi = e.rect.xy + e.rect.zw - SLACK;
        if all(p > lo) && all(p < hi) { atomicAdd(&extent.over, 1u); atomicOr(&extent.kinds, 1u << i); }
    }
}`;
const FRAME_BYTES = 4 * 32 + 48;
const EXTENT_BYTES = 32;
const SPENT_BYTES = 4;

// Kept for the whole run: the device dies with it.
globalThis.gpuInstance = create([]);
const adapter = await globalThis.gpuInstance.requestAdapter();
if (!adapter) throw new Error('no graphics device: install a Vulkan driver (mesa-vulkan-drivers)');
const device = await adapter.requestDevice();
device.addEventListener('uncapturederror', e => { console.error('graphics error:', e.error.message); process.exit(3); });
device.lost.then(i => { if (i.reason !== 'destroyed') { console.error('device lost', i.message); process.exit(3); } });
console.log(`device: ${adapter.info?.description || adapter.info?.vendor || 'unknown'}; shader: ${src}`);

const module = async (name, code) => {
  const m = device.createShaderModule({ code });
  const errors = (await m.getCompilationInfo()).messages.filter(x => x.type === 'error');
  if (errors.length) {
    const lines = code.split('\n');
    for (const e of errors.slice(0, 5)) console.error(`${name}:${e.lineNum}: ${e.message}\n    ${lines[e.lineNum - 1]}`);
    process.exit(2);
  }
  return m;
};
const C = GPUShaderStage.COMPUTE;
const group0 = device.createBindGroupLayout({ entries: [
  { binding: 0, visibility: C, buffer: { hasDynamicOffset: true, minBindingSize: 592 } }, { binding: 1, visibility: C, sampler: {} },
  ...[7, 8, 10, 11].map(binding => ({ binding, visibility: C, texture: {} })),
] });
const stateOut = device.createBindGroupLayout({ entries: [{ binding: 0, visibility: C, storageTexture: { format: 'rgba16float' } }, { binding: 1, visibility: C, buffer: { type: 'storage' } }] });
const placeOut = device.createBindGroupLayout({ entries: [0, 1].map(binding => ({ binding, visibility: C, buffer: { type: 'storage' } })) });
const [stateModule, placeModule] = [await module('state', STATE), await module('place', PLACE)];
const pipe = (m, entryPoint, out) => device.createComputePipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: [group0, out] }), compute: { module: m, entryPoint } });
const stepPipe = pipe(stateModule, 'step_state', stateOut), placePipe = pipe(placeModule, 'read_place', placeOut), catPipe = pipe(placeModule, 'read_cat', placeOut);

const png = PNG.sync.read(readFileSync(resolve(src, 'cat-atlas.png')));
const atlas = device.createTexture({ size: [png.width, png.height], format: 'rgba8unorm', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
device.queue.writeTexture({ texture: atlas }, png.data, { bytesPerRow: png.width * 4 }, [png.width, png.height]);
// The part's coarse depth picture, or the single empty texel the host gives when there is none.
const depthOf = picture => {
  const { width = 1, height = 1, data = new Uint8Array(1) } = picture ?? {};
  const texture = device.createTexture({ size: [width, height], format: 'r8unorm', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
  device.queue.writeTexture({ texture }, data, { bytesPerRow: width }, [width, height]);
  return texture;
};
const sampler = device.createSampler({ magFilter: 'linear', minFilter: 'linear' });

const STRIDE = 768;
const uniform = f => {
  const b = new ArrayBuffer(STRIDE), d = new DataView(b);
  const put = (at, list, kind = 'Float32') => list.forEach((v, i) => d[`set${kind}`](at + i * 4, v, true));
  put(0, [f.view[0] * f.scale, f.view[1] * f.scale, f.time, f.scale]);
  put(128, [0, f.frame, 16, 18]); put(144, [f.size, f.energy, 0, 0]);
  put(160, [f.pointer[0] < 0 ? -1 : f.pointer[0] * f.scale, f.pointer[1] < 0 ? -1 : f.pointer[1] * f.scale]);
  put(168, [f.clicks], 'Uint32'); put(172, [f.reduced ? 1 : 0]); put(176, [f.activity, f.edges.length, f.unsaved], 'Uint32');
  f.edges.forEach(([kind, rect], i) => { put(192 + i * 16, rect); put(448 + i * 4, [kind], 'Uint32'); });
  put(512, f.values); put(576, [f.buttons], 'Uint32');
  return new Uint8Array(b);
};

// Plays the frames and returns what each one drew.
const play = async (frames, picture) => {
  const depth = depthOf(picture);
  const grids = [0, 1].map(() => device.createTexture({ size: [16, 18], format: 'rgba16float', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.STORAGE_BINDING }));
  const out = [];
  const CHUNK = 300;
  let last = 0;
  for (let at = 0; at < frames.length; at += CHUNK) {
    const part = frames.slice(at, at + CHUNK);
    const uniforms = device.createBuffer({ size: STRIDE * part.length, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    part.forEach((f, i) => device.queue.writeBuffer(uniforms, i * STRIDE, uniform(f)));
    const frameBuffer = device.createBuffer({ size: FRAME_BYTES, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC });
    const extentBuffer = device.createBuffer({ size: EXTENT_BYTES, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC });
    const spentBuffer = device.createBuffer({ size: SPENT_BYTES, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST });
    const row = FRAME_BYTES + EXTENT_BYTES + SPENT_BYTES;
    const read = device.createBuffer({ size: row * part.length, usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ });
    const bind = (now, prev) => device.createBindGroup({ layout: group0, entries: [
      { binding: 0, resource: { buffer: uniforms, size: 592 } }, { binding: 1, resource: sampler },
      { binding: 7, resource: grids[now].createView() }, { binding: 8, resource: grids[prev].createView() },
      { binding: 10, resource: atlas.createView() }, { binding: 11, resource: depth.createView() },
    ] });
    // While a grid is written it can't be read, so the step reads the previous one for both names.
    const step = [0, 1].map(prev => bind(prev, prev)), show = [0, 1].map(now => bind(now, 1 - now));
    const writes = [0, 1].map(now => device.createBindGroup({ layout: stateOut, entries: [{ binding: 0, resource: grids[now].createView() }, { binding: 1, resource: { buffer: spentBuffer } }] }));
    const results = device.createBindGroup({ layout: placeOut, entries: [{ binding: 0, resource: { buffer: frameBuffer } }, { binding: 1, resource: { buffer: extentBuffer } }] });
    const encoder = device.createCommandEncoder();
    part.forEach((_, i) => {
      const now = 1 - last, run = (p, g0, g1, w = 1, h = 1) => {
        const pass = encoder.beginComputePass(); pass.setPipeline(p); pass.setBindGroup(0, g0, [i * STRIDE]); pass.setBindGroup(1, g1); pass.dispatchWorkgroups(w, h); pass.end();
      };
      encoder.clearBuffer(spentBuffer);
      run(stepPipe, step[last], writes[now], 1, 3); run(placePipe, show[now], results); run(catPipe, show[now], results, 5, 5);
      encoder.copyBufferToBuffer(frameBuffer, 0, read, i * row, FRAME_BYTES); encoder.copyBufferToBuffer(extentBuffer, 0, read, i * row + FRAME_BYTES, EXTENT_BYTES);
      encoder.copyBufferToBuffer(spentBuffer, 0, read, i * row + FRAME_BYTES + EXTENT_BYTES, SPENT_BYTES);
      last = now;
    });
    device.queue.submit([encoder.finish()]);
    await read.mapAsync(GPUMapMode.READ);
    const bytes = read.getMappedRange().slice(0);
    part.forEach((f, i) => {
      const fl = new Float32Array(bytes, i * row, FRAME_BYTES / 4), un = new Uint32Array(bytes, i * row, FRAME_BYTES / 4), ex = new Int32Array(bytes, i * row + FRAME_BYTES, 9);
      const sprites = [0, 1, 2, 3].map(n => ({ rect: [...fl.subarray(n * 8, n * 8 + 4)], show: un[n * 8 + 4] !== 0, clicks: un[n * 8 + 5] !== 0 }));
      out.push({ ...f, sprites, mode: fl[33], act: fl[36], phase: fl[37], goal: fl[41], solid: ex[4], out: ex[5], over: ex[6], kinds: ex[7], spent: ex[8], body: [ex[0] / 16, ex[1] / 16, ex[2] / 16, ex[3] / 16] });
    });
    read.unmap(); for (const b of [uniforms, frameBuffer, extentBuffer, spentBuffer, read]) b.destroy();
  }
  grids.forEach(g => g.destroy()); depth.destroy();
  return out;
};

const AGENT = new Set([6, 7]);
const LEAPS = new Set([2, 8, 9, 11, 13]); // the climb's phases in the air
const failures = [];
const rows = [];
const drawn = [];
for (const scene of SCENES) {
  if (only && !scene.name.includes(only)) continue;
  const seen = await play(scene.frames, scene.depth);
  if (record) for (const f of seen) drawn.push(JSON.stringify([scene.name, f.frame, f.sprites, f.mode, f.act, f.phase, f.goal, f.solid, f.out, f.over, f.kinds, f.spent, f.body]));
  const problem = (f, what) => ({ scene: scene.name, frame: f.frame, at: f.time.toFixed(2), what, mode: f.mode, act: `${f.act}/${f.phase}`, pointer: f.pointer.map(Math.round), body: f.body.map(Math.round) });
  const found = [];
  let hiddenSince = null, act = 0;
  for (const f of seen) {
    const clicks = f.sprites.filter(s => s.clicks).length;
    if (clicks > 1) found.push(problem(f, `${clicks} click targets`));
    if (f.sprites.some(s => !s.rect.every(Number.isFinite) || s.rect[2] > 256 || s.rect[3] > 256)) found.push(problem(f, 'a box the host refuses'));
    if (f.act >= 8 && f.act !== act && act !== 0) found.push(problem(f, `habit ${f.act} starts during act ${act}`));
    act = f.act;
    if (AGENT.has(f.act)) continue;
    if (f.out > 0) found.push(problem(f, `${f.out} of ${f.solid} samples outside the view`));
    if (f.over > 0) found.push(problem(f, `${f.over} of ${f.solid} samples behind rectangle ${Math.log2(f.kinds & -f.kinds)}`));
    if (f.solid > 0) hiddenSince = null; else hiddenSince ??= f.time;
    if (!scene.mayHide && hiddenSince !== null && f.time - hiddenSince > 1) found.push(problem(f, 'no cat'));
  }
  // Turns: the cat's middle moving one way, then the other.
  const middle = seen.map(f => f.sprites[0].rect[0] + f.sprites[0].rect[2] / 2);
  const legs = []; let leg = null; let travel = 0; const speeds = []; let still = 0;
  for (let i = 1; i < seen.length; i++) {
    const d = middle[i] - middle[i - 1], f = seen[i];
    const jumped = !seen[i - 1].sprites[0].show || !f.sprites[0].show || f.act !== seen[i - 1].act || f.sprites[0].rect[2] !== seen[i - 1].sprites[0].rect[2];
    if (jumped || AGENT.has(f.act) || f.act === 2 || f.mode === 9 || (f.act === 3 && f.phase >= 9) || (f.act === 1 && LEAPS.has(f.phase))) { leg = null; continue; }
    if (Math.abs(d) > 45) { if (!f.moved && !seen[i - 1].moved) found.push(problem(f, `jumped ${d.toFixed(0)} points`)); leg = null; continue; }
    // A pause ends a leg: what it does next is a new one.
    if (Math.abs(d) < .05) { still++; if (leg && f.time - leg.to > .3) leg = null; continue; }
    travel += Math.abs(d);
    const way = Math.sign(d);
    if (!leg || leg.way !== way) { leg = { way, from: f.time, to: f.time, dist: 0, n: 0, f }; legs.push(leg); }
    leg.dist += Math.abs(d); leg.to = f.time; leg.n++;
  }
  // Walking speed: the distance over any second with both feet on a surface (no leap, pounce, or act change in it).
  const second = Math.round(1 / (seen[1].time - seen[0].time));
  for (let i = second, from = 0; i < seen.length; i++) {
    const f = seen[i];
    if (!f.sprites[0].show || f.act > 1 || [7, 9, 14].includes(f.mode) || f.act !== seen[i - 1].act || (f.act === 1 && (LEAPS.has(f.phase) || f.phase !== seen[i - 1].phase)) || Math.abs(middle[i] - middle[i - 1]) > 45) from = i;
    if (i - from >= second) speeds.push(Math.abs(middle[i] - middle[i - second]));
  }
  const trace = process.argv.find(a => a.startsWith('--trace='))?.slice(8).split('-').map(Number);
  if (trace) for (let i = trace[0]; i < trace[1]; i++) console.log(i, seen[i].mode, `${seen[i].act}/${seen[i].phase}`, middle[i].toFixed(1), 'goal', (seen[i].goal * seen[i].view[0]).toFixed(0), 'sprite', seen[i].sprites[0].rect.map(v => +v.toFixed(1)).join(), 'pointer', seen[i].pointer.map(Math.round).join());
  let pacing = 0;
  // A standing cat settles by part of a step as it stops; that is not a turn.
  for (let i = legs.length - 1; i >= 0; i--) if (legs[i].dist < 4) legs.splice(i, 1);
  for (let i = legs.length - 1; i > 0; i--) if (legs[i].way === legs[i - 1].way) { legs[i - 1].dist += legs[i].dist; legs[i - 1].to = legs[i].to; legs.splice(i, 1); }
  for (let i = 1; i < legs.length; i++) {
    const a = legs[i - 1], b = legs[i];
    // Two turns close together, over less than a body's length: back and forth in place.
    if (i > 1 && b.from - a.from < 1.4 && a.dist < 60) { pacing++; found.push(problem(b.f, `turned back after ${(b.from - a.from).toFixed(2)} s and ${a.dist.toFixed(0)} points`)); }
  }
  const spent = Math.max(...seen.map(f => f.spent));
  if (spent > BUDGET * .8) found.push(problem(seen.find(f => f.spent === spent), `one step spends ${spent} of the host's ${BUDGET} loops and calls`));
  const last = seen.at(-1), top = speeds.length ? Math.max(...speeds) : 0;
  const sat = still / (seen.length - 1);
  if (scene.expect) for (const what of scene.expect({ seen, top, sat, middle, legs, last })) found.push(problem(last, what));
  rows.push({ scene: scene.name, spent, seconds: Math.round(last.time), 'top speed': +top.toFixed(0), 'still %': Math.round(sat * 100), turns: Math.max(0, legs.length - 1), pacing, 'out of view': seen.filter(f => !AGENT.has(f.act) && f.out + f.over > 0).length, problems: found.length });
  if (found.length) failures.push(...found.slice(0, 4));
}
console.table(rows);
if (record) writeFileSync(record, `${drawn.join('\n')}\n`);
if (failures.length) { console.log(`${failures.length} problems (first 4 of each scene):`); for (const f of failures.slice(0, 60)) console.log(JSON.stringify(f)); }
device.destroy();
process.exit(failures.length && !measure ? 1 : 0);
