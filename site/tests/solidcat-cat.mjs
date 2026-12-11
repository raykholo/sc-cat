// English-only overlay proof, before the existing check replaces the startup bowl.
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawn } from 'node:child_process';

async function encode(args) {
  await new Promise((resolve, reject) => {
    const child = spawn('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args]);
    let error = '';
    child.stderr.on('data', chunk => { error += chunk; });
    child.on('error', reject);
    child.on('close', code => code === 0 ? resolve() : reject(new Error(`ffmpeg (${code}): ${error}`)));
  });
}

export async function interactiveCat({ page, call, click, directory }) {
  const started = Date.now();
  const evidence = { locale: 'en-US', observations: [] };
  const screenshot = () => page.screenshot();
  const position = async handle => {
    const handles = await call('ui.handles', {});
    assert(handles.some(h => (h.handle ?? h.name ?? h.id) === handle), `missing app handle: ${handle}`);
    const point = await call('ui.at', { handle });
    assert(Array.isArray(point) && point.length === 2, `no position for app handle: ${handle}`);
    return point;
  };
  const choose = async handle => {
    await position('titlebar:solidcat');
    await click('titlebar:solidcat');
    await position(handle);
    await click(handle);
    await call('ui.key', { key: 'Escape' });
    await page.mouse.move(1590, 890);
    await call('ui.move', { x: 1590, y: 890 });
    await page.waitForTimeout(200);
  };
  // Compare rendered pixels with the overlay switched off. Ignore the switch itself:
  // a preference toggle alone must not count as a drawn cat.
  const changedPixels = async (before, after, switchAt) => page.evaluate(async ({ before, after, switchAt }) => {
    const pixels = async data => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.width; canvas.height = image.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(image, 0, 0);
      return { data: ctx.getImageData(0, 0, canvas.width, canvas.height).data, width: canvas.width };
    };
    const a = await pixels(before), b = await pixels(after);
    let changed = 0;
    for (let i = 0; i < a.data.length; i += 4) {
      const x = (i / 4) % a.width, y = Math.floor(i / 4 / a.width);
      if (Math.abs(x - switchAt[0]) < 80 && Math.abs(y - switchAt[1]) < 40) continue;
      if (Math.max(...[0, 1, 2].map(c => Math.abs(a.data[i + c] - b.data[i + c]))) > 24) changed++;
    }
    return changed;
  }, { before: before.toString('base64'), after: after.toString('base64'), switchAt });

  const gif = async (name, seconds) => {
    const frames = resolve(directory, `${name}-frames`);
    mkdirSync(frames, { recursive: true });
    const count = seconds * 8;
    const start = Date.now();
    for (let i = 0; i < count; i++) {
      const theta = 2 * Math.PI * i / count;
      const x = 950 + 280 * Math.cos(theta), y = 480 + 180 * Math.sin(theta);
      await page.mouse.move(x, y);
      await call('ui.move', { x, y });
      await page.waitForTimeout(Math.max(0, start + (i + 1) * 125 - Date.now()));
      await page.screenshot({ path: resolve(frames, `${String(i).padStart(3, '0')}.png`) });
    }
    await encode(['-framerate', '8', '-i', resolve(frames, '%03d.png'), '-filter_complex',
      '[0:v]fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse', '-loop', '0', resolve(directory, `${name}.gif`)]);
  };

  try {
    const switchAt = await position('cat_overlay:switch');
    await page.mouse.move(1590, 890);
    await call('ui.move', { x: 1590, y: 890 });
    const initial = await screenshot();
    await gif('solidcat-cat-design', 4);

    await choose('menu:solidcat:cat');
    const off = await screenshot();
    await page.waitForTimeout(500);
    const stillOff = await screenshot();
    const offMotion = await changedPixels(off, stillOff, switchAt);
    const drawn = await changedPixels(initial, off, switchAt);
    assert(drawn > Math.max(100, offMotion * 3), `default cat must be drawn; changed=${drawn}, off motion=${offMotion}`);
    await choose('menu:solidcat:cat');
    const restored = await changedPixels(off, await screenshot(), switchAt);
    assert(restored > Math.max(100, offMotion * 3), `cat must return after enabling; changed=${restored}`);
    evidence.observations.push({ drawn, offMotion, restored });

    for (const action of ['pet', 'feed']) {
      const before = await screenshot();
      await choose(`menu:solidcat:${action}`);
      const changed = await changedPixels(before, await screenshot(), switchAt);
      assert(changed > Math.max(100, offMotion * 3), `${action}: no visible cat reaction (${changed} changed pixels)`);
      evidence.observations.push({ action, changed });
    }
    await click('titlebar:solidcat');
    await position('menu:solidcat:pet');
    await page.screenshot({ path: resolve(directory, 'solidcat-menu.png') });
    await call('ui.key', { key: 'Escape' });
    for (const energy of ['calm', 'chaos']) {
      await choose(`menu:solidcat:energy:${energy}`);
      await gif(`solidcat-energy-${energy}`, 3);
    }
    assert(Date.now() - started < 120000, 'overlay checks exceeded the two minute EN budget');
  } finally {
    evidence.elapsedMs = Date.now() - started;
    writeFileSync(resolve(directory, 'solidcat-cat.json'), JSON.stringify(evidence, null, 2));
  }
}
