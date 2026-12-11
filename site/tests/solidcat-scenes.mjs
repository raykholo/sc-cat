// App screenshots only: no shader harness and no injected simulation state.
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

export const WEBGPU_ARGS = [
  '--enable-unsafe-webgpu', '--enable-features=Vulkan,WebGPU',
  '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
  '--use-webgpu-adapter=swiftshader',
];
const media = resolve(dirname(fileURLToPath(import.meta.url)), '../../media');
async function encode(args) {
  await new Promise((done, reject) => {
    const child = spawn('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args]);
    let error = '';
    child.stderr.on('data', chunk => { error += chunk; });
    child.on('error', reject);
    child.on('close', code => code === 0 ? done() : reject(new Error(`ffmpeg (${code}): ${error}`)));
  });
}

export async function appScenes({ page, call, directory, catLines }) {
  const evidence = {
    flags: WEBGPU_ARGS, fps: 12, scenes: [],
    // rnd(6) selects pounce OR walk-over independently of pointer distance.
    // No public seed/state override exists. Filenames describe requested scenes,
    // not a claim that the random behavior occurred: review the paired GIFs.
    limitation: 'Pointer reactions are random, not forced. The 90 s idle window may contain no rare stalk. Visual review required.',
    timing: 'pointer-cat.wgsl: quiet >1 s, watch >1.2 s, pounce 1.98 s; play only before visit 14 s; sit 6–10 s; stalk random <0.1 before visit 30 s; walk 42 pt/s at default size (art/GAIT.md).',
  };
  try {
    for (const [name, seconds, distance] of [
      ['pounce', 14, 230], ['walk-over', 20, 650], ['stalk-hunt', 90, null],
    ]) {
      const lineStart = catLines.length;
      // A new app instance resets the visit; do not click the cat or alter its shader.
      await page.reload();
      await page.waitForFunction(() => typeof window.solidcraft?.request === 'function');
      await page.waitForFunction(async () => {
        try {
          const value = await window.solidcraft.request('ui.inspect', {});
          const state = typeof value === 'string' ? JSON.parse(value) : value;
          return !!state.viewport;
        } catch { return false; }
      });
      const { viewport } = await call('ui.inspect', {});
      assert(Array.isArray(viewport) && viewport.length === 4, 'ui.inspect viewport [x,y,w,h]');
      const [x, y, width, height] = viewport;
      // Full-width bottom strip retains entry, approach, and hunt with margin.
      const clipHeight = Math.min(height, width * 320 / 800);
      const clip = { x, y: y + height - clipHeight, width, height: clipHeight };
      const pointer = distance === null ? { x: x + width / 2, y: y + 20 }
        : { x: x + Math.min(distance, width - 100), y: y + height - 63 };
      await page.mouse.move(pointer.x, pointer.y);
      await call('ui.move', pointer);
      // Page screenshots omit the OS cursor: show a small marker at the real pointer.
      await page.evaluate(({ x, y }) => {
        const marker = document.createElement('div');
        marker.style.cssText = `position:fixed;left:${x - 3}px;top:${y - 3}px;width:6px;height:6px;border:1px solid white;border-radius:50%;background:black;pointer-events:none;z-index:2147483647`;
        document.body.append(marker);
      }, pointer);
      const frames = resolve(directory, `solidcat-app-${name}-frames`);
      mkdirSync(frames, { recursive: true });
      const start = Date.now();
      let count = 0;
      // Wall-clock window stays bounded even when software WebGPU captures are slow.
      while (Date.now() - start < seconds * 1000) {
        await page.screenshot({ path: resolve(frames, `${String(count).padStart(5, '0')}.png`), clip });
        count++;
        await page.waitForTimeout(Math.max(0, start + count * 1000 / 12 - Date.now()));
      }
      const elapsedMs = Date.now() - start;
      const logs = catLines.slice(lineStart);
      const record = { name, requestedSeconds: seconds, elapsedMs, frames: count, pointer, clip,
        actualFps: count * 1000 / elapsedMs, console: logs };
      evidence.scenes.push(record);
      const reference = resolve(media, `${name}.gif`);
      const header = readFileSync(reference);
      const w = header.readUInt16LE(6), h = header.readUInt16LE(8);
      const app = resolve(directory, `solidcat-app-${name}.gif`);
      await encode(['-framerate', String(record.actualFps), '-i', resolve(frames, '%05d.png'),
        '-filter_complex', `[0:v]fps=12,scale=${w}:${h}:force_original_aspect_ratio=decrease,pad=${w}:${h}:(ow-iw)/2:(oh-ih)/2,split[a][b];[a]palettegen[p];[b][p]paletteuse`,
        '-loop', '0', app]);
      await encode(['-stream_loop', '-1', '-i', reference, '-i', app,
        '-filter_complex', '[0:v]fps=12,setpts=PTS-STARTPTS[l];[1:v]fps=12,setpts=PTS-STARTPTS[r];[l][r]hstack=shortest=1,split[a][b];[a]palettegen[p];[b][p]paletteuse',
        '-loop', '0', resolve(directory, `solidcat-app-vs-readme-${name}.gif`)]);
      assert(logs.some(l => /cat: running/.test(l)), `${name}: cat never running; see WebGPU console log`);
      assert(logs.some(l => /overlay .*: loaded/.test(l)), `${name}: overlay never loaded`);
      assert(logs.some(l => /overlay .*: drawing [1-9]\d* sprite/.test(l)), `${name}: no sprites drawn`);
    }
  } finally {
    writeFileSync(resolve(directory, 'solidcat-app-scenes.json'), JSON.stringify(evidence, null, 2));
  }
}
