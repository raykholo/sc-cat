// Browser proof of SolidCat, the web app: it loads, its title says SolidCat, the cat tree is the default
// view navigator and the Cube can be chosen, the SolidCat theme is in use, the page makes no request to any
// other site and logs no console errors. Shots go to the supplied evidence directory.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { resolve } from 'node:path';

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
    const panics = [];
    page.on('console', message => { if (message.text().includes('panicked at')) panics.push(message.text().split('\n\nStack')[0]); });
    const alive = () => assert(errors.length === 0 && panics.length === 0, `the app stopped: ${panics[0] ?? errors[0]}`);
    await page.goto(url);
    await page.waitForFunction(() => window.solidcraft, null, { timeout: 120000 });
    await page.waitForTimeout(8000);
    const call = async (method, params) => {
      alive();
      const reply = await page.evaluate(([m, p]) => Promise.race([
        window.solidcraft.request(m, p).then(r => ({ ok: r }), e => ({ error: String(e) })),
        new Promise(done => setTimeout(() => done({ error: 'no answer in 45 s' }), 45000)),
      ]), [method, params]);
      alive();
      assert(!reply.error, `${method}: ${reply.error}`);
      return typeof reply.ok === 'string' ? (() => { try { return JSON.parse(reply.ok); } catch { return reply.ok; } })() : reply.ok;
    };
    // Our screenshots never show the Donate and Discord pills; view changes glide, so tests wait for them.
    await call('ui.prefs', { show_donate_button: false, show_discord_button: false });
    const shown = async handle => (await call('ui.at', { handle })) != null;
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
    const shot = async name => {
      const path = resolve(directory, `solidcat-${short}-${name}.png`);
      await page.screenshot({ path });
      shots.push(path);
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
    await step('a Start sample opens', async () => {
      await click('titlebar:home');
      assert(await waitFor('home:start'), 'Start entry shown');
      await click('home:start');
      assert(await waitFor('home:sample:0'), 'first sample card shown');
      await click('home:sample:0');
      const design = await call('document.inspect', {});
      assert(design.bodies?.length > 0, 'the sample opened with bodies');
      await call('ui.inspect', {});
      await shot('sample');
    });
    await step('a search with no match', async () => {
      assert(await waitFor('browser:search'), 'Browser search field shown');
      await click('browser:search');
      await call('ui.text', { text: 'zzzzsolidcatnomatch987654321' });
      try {
        assert(await waitFor('browser:search:end'), 'no-match results shown');
        await shot('search-none');
        steps.push('cat.search_none text SKIPPED: control API exposes handles, not rendered label text');
      } finally { await click('browser:search:end'); }
    });
    await step('nothing selected says so the cat way', async () => {
      await call('engine.execute', { command: 'file.new', params: { name: 'Selection' } });
      await call('engine.execute', { command: 'form.prototype.create', params: { primitive: 'box' } });
      await call('engine.execute', { command: 'select.clear', params: {} });
      assert(await waitFor('forms_selection_summary'), 'selection summary shown');
      const inspected = await call('ui.inspect', {});
      assert.deepEqual(inspected.forms_prototype.elements, [], 'no form elements selected');
      await shot('selection-empty');
      steps.push('cat.selection_empty text SKIPPED: control API exposes handles, not rendered label text');
      await click('forms_cancel');
    });
    await step('the paw pointer can be switched on', async () => {
      try {
        await call('ui.prefs', { cat_paw_pointer: true });
        assert.equal((await call('ui.prefs', {})).cat_paw_pointer, true);
        await call('ui.move', { x: 800, y: 450 });
        await page.waitForTimeout(700);
        await shot('paw-pointer');
      } finally { await call('ui.prefs', { cat_paw_pointer: false }); }
    });
    // visit_now is only called by Rust tests; no control request or handle opens the card.
    steps.push('Purrcy SKIPPED: no test-friendly control request or opening handle');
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
    await step('nothing left the page', async () => {
      assert.deepEqual(outside, [], 'requests to other sites');
    });
    const expectedText = {
      selection: de ? 'Nichts ausgewählt. Klicke auf eine Fläche, Kante oder einen Körper. Die Katze kann warten.' : 'Nothing selected. Click a face, edge or body. The cat can wait.',
      search: de ? 'Nichts gefunden. Die Katze hat auch unterm Sofa nachgesehen. Versuch es mit weniger Wörtern.' : 'No match. The cat looked under the sofa too. Try fewer words.',
    };
    const result = { locale, steps, shots, expectedText, outside, errors, panics };
    writeFileSync(resolve(directory, `solidcat-${short}.json`), JSON.stringify(result, null, 2));
    assert.deepEqual(steps.filter(s => s.includes('FAILED')), [], `${locale}: every step works`);
    alive();
    assert.deepEqual(errors, [], `${locale}: console errors`);
    return result;
  } finally { await browser.close(); }
}

const results = [await session('en-US'), await session('de-DE')];
console.log(JSON.stringify({ passed: true, results }));
