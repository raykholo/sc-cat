// Browser proof of SolidCat, the web app: it loads, its title says SolidCat, the cat tree is the default
// view navigator and the Cube can be chosen, the SolidCat theme is in use, the page makes no request to any
// other site and logs no console errors. Shots: solidcat-{en,de}-start.png and solidcat-{en,de}-tree-200.png.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';

const [url, directory] = process.argv.slice(2);
assert(url && directory, 'Pass the app URL and an evidence directory');
mkdirSync(directory, { recursive: true });

const PI = Math.PI;
const ISO = { yaw: -PI / 4, pitch: Math.atan(1 / Math.SQRT2) };
const close = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) < 0.03;

async function session(locale) {
  const de = locale.startsWith('de');
  const short = de ? 'de' : 'en';
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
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
    await page.goto(url);
    await page.waitForFunction(() => window.solidcraft, null, { timeout: 120000 });
    await page.waitForTimeout(8000);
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
      const cam = await settled();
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
    if (!de) await step('all four day backgrounds can be selected', async () => {
      const before = await call('ui.prefs', {});
      try {
        for (const [slug, id] of [
          ['cream', 'solidcat'], ['peach', 'solidcat-peach'],
          ['apricot', 'solidcat-apricot'], ['orange', 'solidcat-orange'],
        ]) {
          // Use the same persisted fields as Preferences > Appearance's theme browser.
          await call('ui.prefs', { theme: id, theme_day: id });
          await page.waitForTimeout(1500);
          const prefs = await call('ui.prefs', {});
          assert.equal(prefs.theme, id);
          assert.equal(prefs.theme_day, id);
          assert.equal(prefs.theme_night, before.theme_night);
          const path = resolve(directory, `solidcat-day-${slug}.png`);
          await page.screenshot({ path });
          shots.push(path);
        }
      } finally {
        await call('ui.prefs', { theme: before.theme, theme_day: before.theme_day });
      }
    });
    if (!de) await step('background moods preserve the design', async () => {
      const prefs = await call('ui.prefs', {});
      const design = async () => JSON.stringify(await call('engine.execute', { command: 'document.export', params: {} }));
      const before = await design();
      try {
        for (const [slug, id] of [['cream', 'solidcat'], ['peach', 'solidcat-peach'], ['apricot', 'solidcat-apricot'], ['orange', 'solidcat-orange']]) {
          await call('ui.prefs', { cat_matches_background: true, theme: id, theme_day: id });
          const frames = resolve(directory, `mood-${slug}`);
          mkdirSync(frames, { recursive: true });
          for (let frame = 0; frame < 48; frame++) {
            await page.waitForTimeout(125);
            await page.screenshot({ path: resolve(frames, `${String(frame).padStart(3, '0')}.png`) });
          }
          const gif = resolve(directory, `solidcat-mood-${slug}.gif`);
          execFileSync('ffmpeg', ['-y', '-framerate', '8', '-i', resolve(frames, '%03d.png'), '-filter_complex', 'split[a][b];[a]palettegen[p];[b][p]paletteuse', gif], { stdio: 'pipe' });
          shots.push(gif);
          assert.equal(await design(), before, `${slug}: design bytes unchanged`);
        }
      } finally {
        await call('ui.prefs', { cat_matches_background: prefs.cat_matches_background, theme: prefs.theme, theme_day: prefs.theme_day });
      }
    });
    await step('nothing left the page' , async () => {
      assert.deepEqual(outside, [], 'requests to other sites');
    });
    const result = { locale, steps, shots, outside, errors };
    writeFileSync(resolve(directory, `solidcat-${short}.json`), JSON.stringify(result, null, 2));
    assert.deepEqual(steps.filter(s => s.includes('FAILED')), [], `${locale}: every step works`);
    assert.deepEqual(errors, [], `${locale}: console errors`);
    return result;
  } finally { await browser.close(); }
}

const results = [await session('en-US'), await session('de-DE')];
console.log(JSON.stringify({ passed: true, results }));
