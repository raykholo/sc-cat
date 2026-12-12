// Browser proof of SolidCat, the web app: it loads, its title says SolidCat, the cat tree is the default
// view navigator and the Cube can be chosen, the SolidCat theme is in use, the page makes no request to any
// other site and logs no console errors. Shots: solidcat-{en,de}-start.png and solidcat-{en,de}-tree-200.png.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { interactiveCat } from './solidcat-cat.mjs';
import { appScenes, WEBGPU_ARGS } from './solidcat-scenes.mjs';

const [url, directory] = process.argv.slice(2);
assert(url && directory, 'Pass the app URL and an evidence directory');
mkdirSync(directory, { recursive: true });

const PI = Math.PI;
const ISO = { yaw: -PI / 4, pitch: Math.atan(1 / Math.SQRT2) };
const close = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) < 0.03;

// Prefer the app's settled-startup snapshot; older hosts only expose the overlay.
// Published handles come from the previous UI frame; two replies also exercise live logic.
async function navigateUntilUp(page, profile) {
  let last = 'navigation not started';
  let note = 'no console message';
  let startupDetail = 'startup snapshot not observed';
  let readinessPath = 'undetermined';
  const consoleNote = message => { note = message.text().slice(-400); };
  page.on('console', consoleNote);
  const within = (work, ms, label) => {
    let timer;
    return Promise.race([
      work,
      new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(label)), ms); }),
    ]).finally(() => clearTimeout(timer));
  };
  try {
    await within((async () => {
      last = 'waiting for navigation';
      await page.goto(url, { timeout: 30000 });
      last = 'document loaded; waiting for the API';
      await page.waitForFunction(() => typeof window.solidcraft?.request === 'function', null, { timeout: 30000 });
      last = 'API installed; waiting for startup readiness';
      let snapshotSeen = false;
      while (true) {
        const state = await page.evaluate(() => {
          const startup = window.__solidcraft?.startup;
          return {
            startup: startup == null ? null : {
              ready: startup.ready, lastStep: startup.lastStep, frames: startup.frames,
            },
            overlayGone: !document.getElementById('solidcraft_loading'),
          };
        });
        if (state.startup !== null) {
          snapshotSeen = true;
          readinessPath = 'startup snapshot';
          startupDetail = `startup.lastStep=${state.startup.lastStep}; frames=${state.startup.frames}`;
          last = `waiting for startup.ready === true; ${startupDetail}`;
          if (state.startup.ready === true) break;
        } else if (!snapshotSeen) {
          readinessPath = 'overlay + two-handles fallback (startup snapshot absent)';
          last = 'startup snapshot absent; waiting for loading overlay to disappear';
          if (state.overlayGone) break;
        }
        await new Promise(resolve => setTimeout(resolve, 50));
      }
      console.log(`${profile}: readiness path: ${readinessPath}; ${startupDetail}`);
      const query = async () => {
        const reply = await page.evaluate(() => window.solidcraft.request('ui.handles', {}));
        const handles = typeof reply === 'string' ? JSON.parse(reply) : reply;
        assert(Array.isArray(handles) && handles.length > 0, `no published UI handles: ${JSON.stringify(handles)}`);
        return handles.length;
      };
      last = 'readiness gate passed; waiting for first UI handle reply';
      const count = await query();
      last = `first UI handle reply (${count} handles); waiting for second reply within 2 s`;
      await within(query(), 2000, 'second UI handle query did not answer within 2 s');
      last = 'two nonempty UI handle replies received';
      console.log(`${profile}: startup check passed via ${readinessPath}`);
    // 90 s: a hosted runner fresh from the release build has answered in 20 s and, once, not in 30.
    })(), 90000, 'app did not become responsive within 90 s of navigation');
  } catch (error) {
    throw new Error(`${profile}: ${error.message}; readiness path: ${readinessPath}; ${startupDetail}; last seen: ${last}; console: ${note}`);
  } finally {
    page.off('console', consoleNote);
  }
}

// Read painted pixels from the captured PNG.
async function paintedSamples(page, png, points) {
  return page.evaluate(async ({ data, points }) => {
    const image = new Image();
    image.src = `data:image/png;base64,${data}`;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0);
    return points.map(({ name, x, y }) => {
      // The most common RGB in a small patch avoids text and antialiasing.
      const counts = new Map();
      const pixels = ctx.getImageData(Math.round(x) - 3, Math.round(y) - 3, 7, 7).data;
      for (let i = 0; i < pixels.length; i += 4) {
        const rgb = Array.from(pixels.slice(i, i + 3));
        const key = rgb.join(',');
        const entry = counts.get(key) ?? { rgb, count: 0 };
        entry.count++;
        counts.set(key, entry);
      }
      const { rgb } = [...counts.values()].sort((a, b) => b.count - a.count)[0];
      const [r, g, b] = rgb.map(v => v / 255);
      const max = Math.max(r, g, b), min = Math.min(r, g, b), delta = max - min;
      let hue = delta === 0 ? 0 : max === r ? ((g - b) / delta) % 6 : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4;
      hue = (hue * 60 + 360) % 360;
      return { name, x, y, rgb, hue, saturation: max === 0 ? 0 : delta / max };
    });
  }, { data: png.toString('base64'), points });
}

async function freshColors(colorScheme) {
  const mode = colorScheme === 'light' ? 'day' : 'night';
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  try {
    const context = await browser.newContext({ colorScheme, serviceWorkers: 'block', deviceScaleFactor: 1,
      viewport: { width: 1600, height: 900 }, locale: 'en-US' });
    const outside = [], metrics = [], forbiddenRequests = [];
    const origin = new URL(url).origin;
    context.on('request', request => {
      const host = new URL(request.url()).hostname.toLowerCase();
      if (host === 'metrics.solidcraft.io') metrics.push(request.url());
      if (['ko-fi.com', 'discord.gg', 'discord.com', 'metrics.solidcraft.io'].some(domain => host === domain || host.endsWith(`.${domain}`))) {
        forbiddenRequests.push(request.url());
      }
    });
    await context.route('**/*', route => {
      const target = route.request().url();
      if (target.startsWith('data:') || target.startsWith('blob:') || new URL(target).origin === origin) return route.continue();
      outside.push(target);
      return route.abort();
    });
    const page = await context.newPage();
    await navigateUntilUp(page, `fresh ${mode}`);
    await page.mouse.move(1590, 890);
    // SolidCat opens the cat food bowl at start: keep that view as evidence, then go to the
    // start page through its home button to sample the surfaces and the primary button.
    await page.screenshot({ path: resolve(directory, `solidcat-fresh-${mode}-design.png`), animations: 'disabled' });
    const startHandles = await page.evaluate(() => window.solidcraft.request('ui.handles', {}));
    const startList = typeof startHandles === 'string' ? JSON.parse(startHandles) : startHandles;
    const home = startList.find(h => /^(?:titlebar|appbar|tab):home$/.test(h.handle ?? h.name ?? ''));
    if (home && !startList.some(h => /(?:start|welcome).*?(?:new|create)|(?:button:)?file\.new$/i.test(h.handle ?? h.name ?? ''))) {
      await page.mouse.click(home.x, home.y);
      await page.mouse.move(1590, 890);
      await page.waitForTimeout(1500);
    }
    const path = resolve(directory, `solidcat-fresh-${mode}.png`);
    const png = await page.screenshot({ path, animations: 'disabled' });
    assert.deepEqual(metrics, [], 'no requests to metrics.solidcraft.io');
    assert.deepEqual(outside, [], 'no outside requests (including metrics.solidcraft.io)');
    const handles = await page.evaluate(() => window.solidcraft.request('ui.handles', {}));
    const list = typeof handles === 'string' ? JSON.parse(handles) : handles;
    // Use published UI positions: no DOM selectors for the canvas app.
    const locate = (name, pattern) => {
      const handle = list.find(h => pattern.test(h.handle ?? h.name ?? h.id ?? ''));
      assert(handle, `${mode}: missing ${name} handle; available: ${JSON.stringify(list)}`);
      return handle;
    };
    const primary = locate('start page primary button', /^home:new$|(?:start|welcome).*?(?:new|create)|(?:button:)?(?:file\.new|New (?:File|Project|Document))$/i);
    // The start page's left column is drawn in the accent colour; an unselected row samples the column.
    const sidebar = locate('left panel', /(?:sidebar|left_panel|panel:left)|^home:settings$/i);
    const view = page.viewportSize();
    const title = locate('title bar', /(?:title_bar|titlebar|app_bar|appbar)/i);
    const samples = await paintedSamples(page, png, [
      { name: 'panel', x: view.width - 40, y: view.height - 40 },
      { name: 'sidebar', x: sidebar.x + 60, y: sidebar.y },
      // The handle centre is the tab label's text; the bar's empty middle is the surface.
      { name: 'title', x: Math.round(view.width / 2), y: title.y },
      { name: 'accent', x: primary.x - 12, y: primary.y + 6 },
    ]);
    writeFileSync(resolve(directory, `solidcat-fresh-${mode}.json`), JSON.stringify({ samples, metrics, outside }, null, 2));
    assert.deepEqual(metrics, [], 'no requests to metrics.solidcraft.io');
    assert.deepEqual(outside, [], 'no outside requests (including metrics.solidcraft.io)');
    for (const sample of samples) {
      const detail = `${mode}: ${JSON.stringify(sample)}`;
      assert(!(sample.hue >= 195 && sample.hue <= 225 && sample.saturation > 0.35), `SolidCraft blue: ${detail}`);
      if (sample.name === 'accent' || sample.name === 'sidebar') {
        assert(sample.hue >= 15 && sample.hue <= 35 && sample.saturation > 0.35, `expected orange accent: ${detail}`);
      } else if (colorScheme === 'light') {
        const targets = [[242, 231, 218], [251, 246, 240]];
        assert(targets.some(rgb => rgb.every((v, i) => Math.abs(v - sample.rgb[i]) <= 20)), `expected warm cream surface: ${detail}`);
      } else {
        const [r, g, b] = sample.rgb;
        assert(Math.max(r, g, b) <= 80 && Math.min(r, g, b) >= 12 && r >= g && b <= r + 12,
          `expected warm charcoal surface: ${detail}`);
      }
    }
    const call = async (method, params = {}) => {
      const reply = await page.evaluate(([m, p]) => window.solidcraft.request(m, p), [method, params]);
      if (typeof reply !== 'string') return reply;
      try { return JSON.parse(reply); } catch { return reply; }
    };
    const forbiddenText = /ko-fi|donate|discord|usage\s+statistics|telemetry/i;
    const checkSurface = async surface => {
      const handles = await call('ui.handles');
      const inspected = await call('ui.inspect');
      assert(!forbiddenText.test(JSON.stringify({ handles, inspected })),
        `${mode}: forbidden text or handle in ${surface}: ${JSON.stringify({ handles, inspected })}`);
      assert.deepEqual(forbiddenRequests, [], `${mode}: forbidden requests in ${surface}`);
      assert.deepEqual(outside, [], `${mode}: outside requests in ${surface}`);
    };
    const clickLabel = async pattern => {
      const handles = await call('ui.handles');
      const handle = handles.find(h => pattern.test(h.handle ?? h.name ?? h.id ?? ''));
      assert(handle, `${mode}: missing ${pattern}; available: ${JSON.stringify(handles)}`);
      const position = await call('ui.at', { handle: handle.handle ?? handle.name ?? handle.id });
      const [x, y] = position;
      await call('ui.move', { x, y });
      await page.waitForTimeout(300);
      await call('ui.click', { x, y });
      await page.waitForTimeout(700);
    };
    await checkSurface('start page');
    await clickLabel(/(?:^|:)help$/i);
    await checkSurface('Help menu');
    await clickLabel(/(?:^|:)(?:[^:]*\.)?about(?: solidcat| solidcraft)?$/i);
    await checkSurface('About');
    await call('ui.key', { key: 'Escape' });
    await page.waitForTimeout(700);
    // Preferences may be published directly or inside a top-level menu.
    const preferences = /(?:^|:)(?:[^:]*\.)?preferences(?:\.\.\.|…)?$/i;
    const hasPreferences = async () => (await call('ui.handles')).some(h => preferences.test(h.handle ?? h.name ?? h.id ?? ''));
    for (const menu of ['edit', 'file', 'help']) {
      if (await hasPreferences()) break;
      await call('ui.key', { key: 'Escape' });
      const pattern = new RegExp(`(?:^|:)${menu}$`, 'i');
      const handles = await call('ui.handles');
      if (handles.some(h => pattern.test(h.handle ?? h.name ?? h.id ?? ''))) await clickLabel(pattern);
    }
    await clickLabel(preferences);
    await checkSurface('Preferences');
    return { colorScheme, path, samples, forbiddenRequests };
  } finally { await browser.close(); }
}

async function session(locale, catOnly = false) {
  const de = locale.startsWith('de');
  const short = de ? 'de' : 'en';
  const browser = await chromium.launch({ args: catOnly ? WEBGPU_ARGS : ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  const catLines = [];
  const steps = [];
  const shots = [];
  try {
    const context = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1600, height: 900 }, locale });
    await context.addInitScript(() => { Math.random = () => 0.5; });
    const origin = new URL(url).origin;
    const outside = [];
    await context.route('**/*', route => {
      const target = route.request().url();
      if (target.startsWith('data:') || target.startsWith('blob:') || new URL(target).origin === origin) return route.continue();
      outside.push(target);
      return route.abort();
    });
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    if (catOnly) page.on('console', message => {
      if (/cat:|overlay /i.test(message.text())) catLines.push(message.text());
    });
    if (catOnly) {
      await page.goto(url);
      const adapter = await page.evaluate(async () => !!(await navigator.gpu?.requestAdapter()));
      assert(adapter, `WebGPU adapter unavailable: ${JSON.stringify(WEBGPU_ARGS)}`);
    }
    await navigateUntilUp(page, locale);
    const call = async (method, params) => {
      const reply = await page.evaluate(([m, p]) => window.solidcraft.request(m, p).then(r => ({ ok: r }), e => ({ error: String(e) })), [method, params]);
      assert(!reply.error, `${method}: ${reply.error}`);
      return typeof reply.ok === 'string' ? (() => { try { return JSON.parse(reply.ok); } catch { return reply.ok; } })() : reply.ok;
    };
    // Our screenshots never show the Donate and Discord pills; view changes glide, so tests wait for them.
    await call('ui.prefs', { show_donate_button: false, show_discord_button: false });
    const shown = handle => page.evaluate(h => window.solidcraft.request('ui.at', { handle: h }).then(p => p != null, () => false), handle);
    const at = async handle => { const p = await call('ui.at', { handle }); return Array.isArray(p) ? p : JSON.parse(p); };
    const click = async (handle, button) => {
      const [x, y] = await at(handle);
      await call('ui.move', { x, y });
      await page.waitForTimeout(300);
      await call('ui.click', button ? { x, y, button } : { x, y });
      await page.waitForTimeout(700);
    };
    const waitFor = async (handle, present = true) => {
      for (let i = 0; i < 20; i++) {
        if ((await shown(handle)) === present) return true;
        await page.waitForTimeout(500);
      }
      return false;
    };
    const step = async (name, f) => {
      try { await f(); steps.push(name); }
      catch (error) { steps.push(`${name} FAILED: ${error.message}`); }
    };
    const settled = async () => {
      let last = await call('ui.camera', {});
      for (let i = 0; i < 30; i++) {
        await page.waitForTimeout(250);
        const now = await call('ui.camera', {});
        if (close(now.yaw, last.yaw) && close(now.pitch, last.pitch) && close(now.roll ?? 0, last.roll ?? 0)) return now;
        last = now;
      }
      return last;
    };
    const navShot = async name => {
      const handles = await call('ui.handles', { prefix: 'cat_nav:' });
      assert(handles.length > 0, 'navigator handles for the shot');
      const xs = handles.map(h => h.x), ys = handles.map(h => h.y);
      const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
      const pad = Math.max(x1 - x0, y1 - y0) * 0.9 + 20;
      const clip = { x: Math.max(0, x0 - pad), y: Math.max(0, y0 - pad), width: x1 - x0 + 2 * pad, height: y1 - y0 + 2 * pad };
      const path = resolve(directory, `solidcat-${short}-${name}.png`);
      await page.screenshot({ path, clip });
      shots.push(path);
    };

    await step('the app is not blank and the title says SolidCat', async () => {
      const title = await page.title();
      assert(/SolidCat/.test(title), `page title ${JSON.stringify(title)}`);
      const inspected = await call('ui.inspect', {});
      const windowTitle = [inspected.title, inspected.window_title].find(t => typeof t === 'string');
      if (windowTitle !== undefined) assert(/SolidCat/.test(windowTitle), `window title ${JSON.stringify(windowTitle)}`);
      const path = resolve(directory, `solidcat-${short}-start.png`);
      await page.screenshot({ path });
      shots.push(path);
    });
    await step('the SolidCat theme is in use', async () => {
      const prefs = await call('ui.prefs', {});
      const names = Object.entries(prefs).filter(([key, value]) => /theme/i.test(key) && typeof value === 'string').map(([, value]) => value);
      assert(names.some(name => /^solidcat(-dark)?$/.test(name)), `theme preferences ${JSON.stringify(names)}`);
    });
    if (catOnly) {
      await appScenes({ page, call, directory, catLines, url });
      await interactiveCat({ page, call, click, directory });
      assert.deepEqual(errors, [], 'EN WebGPU console errors');
      return { locale, webgpu: true };
    }
    await call('ui.click', { x: 800, y: 720 });
    await page.waitForTimeout(1500);
    await step('cat tree is the default navigator', async () => {
      await call('engine.execute', { command: 'file.new', params: { name: de ? 'Kugel' : 'Sphere' } });
      await call('engine.execute', { command: 'solid.sphere', params: { body_name: 'Ball', radius: 10, center: [0, 0, 10] } });
      await call('ui.key', { key: 'Escape' });
      await call('ui.camera', ISO);
      await settled();
      assert(await waitFor('cat_tree:on'), 'the cat tree navigator is drawn');
      assert(await shown('cat_tree:anchor:perch'), 'the perch anchor is published for the cat');
    });
    await step('tree click turns the view to the front', async () => {
      await call('ui.camera', ISO);
      await settled();
      assert(await waitFor('cat_nav:face:front'), 'front face handle');
      await click('cat_nav:face:front');
      // The turn glides and may start a few frames after the click: wait for it to arrive, then settle.
      let cam = await call('ui.camera', {});
      for (let i = 0; i < 40 && !(close(cam.yaw, 0) && close(cam.pitch, 0)); i++) {
        await page.waitForTimeout(250);
        cam = await call('ui.camera', {});
      }
      cam = await settled();
      assert(close(cam.yaw, 0) && close(cam.pitch, 0), `yaw ${cam.yaw}, pitch ${cam.pitch}`);
    });
    await step('tree at 200%', async () => {
      await call('ui.prefs', { ui_scale: 2 });
      await page.waitForTimeout(1500);
      await call('ui.camera', ISO);
      await settled();
      await navShot('tree-200');
      await call('ui.prefs', { ui_scale: 1 });
      await page.waitForTimeout(1500);
    });
    await step('the Cube style can be chosen', async () => {
      await call('ui.camera', ISO);
      await settled();
      assert(await waitFor('cat_nav:face:front'), 'front face handle');
      const [x, y] = await at('cat_nav:face:front');
      await call('ui.click', { x, y, button: 'right' });
      await page.waitForTimeout(700);
      const item = `menu:ui.navigatorStyle:${de ? 'Würfel' : 'Cube'}`;
      assert(await waitFor(item), `${item} in the navigator menu`);
      await click(item);
      assert(await waitFor('cat_cube:on'), 'the cube navigator is drawn');
    });
    await step('nothing left the page', async () => {
      assert.deepEqual(outside, [], 'requests to other sites (including metrics.solidcraft.io)');
    });
    const result = { locale, steps, shots, outside, errors };
    writeFileSync(resolve(directory, `solidcat-${short}.json`), JSON.stringify(result, null, 2));
    assert.deepEqual(steps.filter(s => s.includes('FAILED')), [], `${locale}: every step works`);
    assert.deepEqual(errors, [], `${locale}: console errors`);
    return result;
  } finally {
    if (catOnly) {
      console.log(`SolidCat WebGPU flags: ${JSON.stringify(WEBGPU_ARGS)}`);
      console.log(catLines.join('\n') || 'No cat/overlay console lines received');
      writeFileSync(resolve(directory, 'solidcat-webgpu-console.txt'), catLines.join('\n'));
    }
    await browser.close();
  }
}

const fresh = [await freshColors('light'), await freshColors('dark')];
const results = [await session('en-US'), await session('de-DE'), await session('en-US', true)];
console.log(JSON.stringify({ passed: true, fresh, results }));
