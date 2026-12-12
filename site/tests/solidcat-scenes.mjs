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

export const MORPH_SCENES = [
  ['chonk-lean', 8, 'morph', 'default', 0],
  ['chonk-default', 8, 'morph', 'default', 0.3],
  ['chonk-max', 8, 'morph', 'default', 1],
  ['breed-persian', 8, 'morph', 'persian', 0.3],
  ['breed-scottish-fold', 8, 'morph', 'scottish-fold', 0.3],
  ['bigcat-lion', 8, 'morph', 'lion', 0.3],
  ['bigcat-tiger', 8, 'morph', 'tiger', 0.3],
];

// Importable without launching the browser; useful before the owner runs CI.
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)
    && process.argv.includes('--list')) {
  console.log(MORPH_SCENES.map(([name]) => name).concat('chonk-strip.png').join('\n'));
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
    // Preferences documentation uses full-page PNGs so the live preview and
    // validation message remain visible alongside the controls.
    await page.reload();
    await page.waitForFunction(() => typeof window.solidcraft?.request === 'function');
    await call('ui.home', { open: false });
    const savedPrefs = await call('ui.prefs', {});
    const handleName = h => h.handle ?? h.name ?? h.id ?? '';
    const matches = (h, pattern) => pattern.test(handleName(h)) || pattern.test(h.text ?? '');
    const clickHandle = async pattern => {
      const handles = await call('ui.handles', {});
      const target = handles.find(h => matches(h, pattern));
      assert(target, `prefs-cat: missing ${pattern}; handles: ${JSON.stringify(handles)}`);
      const at = await call('ui.at', { handle: handleName(target) });
      assert(Array.isArray(at) && at.length === 2 && at.every(Number.isFinite),
        `prefs-cat: position for ${handleName(target)}`);
      await call('ui.move', { x: at[0], y: at[1] });
      await call('ui.click', { x: at[0], y: at[1] });
      await page.waitForTimeout(700);
    };
    const preferences = /(?:^|:)(?:[^:]*\.)?preferences(?:\.\.\.|…)?$/i;
    try {
      for (const menu of ['edit', 'file', 'help']) {
        if ((await call('ui.handles', {})).some(h => matches(h, preferences))) break;
        await call('ui.key', { key: 'Escape' });
        const pattern = new RegExp(`(?:^|:)${menu}$`, 'i');
        if ((await call('ui.handles', {})).some(h => matches(h, pattern))) await clickHandle(pattern);
      }
      await clickHandle(preferences);
      await clickHandle(/(?:^|:)cat$/i);
      const captures = [];
      for (const coat of ['default', 'tabby', 'tuxedo', 'calico', 'bad-file']) {
        // From file… invokes a native picker. Set the same stored preferences
        // instead, deliberately supplying malformed JSON for the error case.
        const badFile = coat === 'bad-file';
        await call('ui.prefs', {
          cat_coat: badFile ? 'file' : coat,
          cat_coat_json: badFile ? '{"broken":' : '',
        });
        const prefs = await call('ui.prefs', {});
        assert.equal(prefs.cat_coat, badFile ? 'file' : coat, `prefs-cat: ${coat} selection`);
        if (badFile) assert.equal(prefs.cat_coat_json, '{"broken":', 'prefs-cat: malformed coat stored');
        // Allow the preferences preview to redraw after each preference change.
        await page.waitForTimeout(1000);
        const handles = await call('ui.handles', {});
        const inspected = await call('ui.inspect', {});
        if (badFile) {
          assert(/invalid|expected|EOF|parse|error|fallback|falling back/i.test(JSON.stringify({ handles, inspected })),
            'prefs-cat: bad file must expose a validation reason');
        }
        const filename = `solidcat-app-prefs-cat-${coat}.png`;
        await page.screenshot({ path: resolve(directory, filename) });
        captures.push({ coat, filename, handles, inspected });
      }
      evidence.scenes.push({ name: 'prefs-cat', captures,
        limitation: 'Native file picker bypassed with cat_coat=file and broken cat_coat_json. Review PNGs for live preview coats, one-line error, and default fallback.' });
    } finally {
      await call('ui.prefs', { cat_coat: savedPrefs.cat_coat, cat_coat_json: savedPrefs.cat_coat_json });
      await call('ui.key', { key: 'Escape' });
    }
    const stripFrames = [];
    for (const [name, seconds, distance, preset, chonk] of [
      ...MORPH_SCENES,
      ['agent-cat', 12, 'agent'], ['agent-chase', 12, 'agent'],
      ['yarn', 12, 'yarn'],
      ['coat-default', 12, 'coat'], ['coat-tabby', 12, 'coat'],
      ['coat-tuxedo', 12, 'coat'], ['coat-calico', 12, 'coat'],
      ['pounce', 14, 230], ['walk-over', 20, 650], ['stalk-hunt', 90, null], ['roam', 48, 'path'], ['nudge', 75, 'nudge'],
    ]) {
      const lineStart = catLines.length;
      // A new app instance resets the visit; do not click the cat or alter its shader.
      await page.reload();
      await page.waitForFunction(() => typeof window.solidcraft?.request === 'function');
      // A fresh instance opens on the start page, where ui.inspect has no viewport: close it, then read
      // the viewport from the same inspect that saw it.
      const seen = await page.waitForFunction(async () => {
        try {
          await window.solidcraft.request('ui.home', { open: false }).catch(() => null);
          const value = await window.solidcraft.request('ui.inspect', {});
          const state = typeof value === 'string' ? JSON.parse(value) : value;
          return Array.isArray(state.viewport) && state.viewport.length === 4 ? state.viewport : false;
        } catch { return false; }
      }, null, { polling: 250, timeout: 60000 });
      const viewport = await seen.jsonValue();
      assert(Array.isArray(viewport) && viewport.length === 4, 'ui.inspect viewport [x,y,w,h]');
      const [x, y, width, height] = viewport;
      // Full-width bottom strip retains entry, approach, and hunt with margin.
      const clipHeight = Math.min(height, width * 320 / 800);
      // Roaming and the save nudge are judged over the whole view.
      const roam = distance === 'path';
      const nudge = distance === 'nudge';
      const morph = distance === 'morph';
      const coat = morph ? preset : distance === 'coat' ? name.slice('coat-'.length) : null;
      const agent = distance === 'agent' ? name.slice('agent-'.length) : null;
      const yarn = distance === 'yarn';
      const wholeView = yarn || roam || nudge || coat !== null || agent !== null;
      const clip = wholeView ? { x, y, width, height } : { x, y: y + height - clipHeight, width, height: clipHeight };
      // The roam scene's scripted tour: bottom left, bottom right, up the right side, under the ribbon, across, and down the left.
      const tour = [[0.15, 0.92], [0.85, 0.92], [0.85, 0.5], [0.7, 0.08], [0.3, 0.08], [0.15, 0.5]]
        .map(([fx, fy]) => ({ x: Math.round(x + fx * width), y: Math.round(y + fy * height) }));
      // A still pointer near the entry gives coats time to walk over and settle.
      // Walking and sitting remain natural behaviors; review the captured GIF.
      const pointer = (yarn || nudge || coat !== null || agent !== null) ? { x: x + 5, y: y + height - 5 } : roam ? tour[0] : distance === null ? { x: x + width / 2, y: y + 20 }
        : { x: x + Math.min(distance, width - 100), y: y + height - 63 };
      // Page screenshots omit the OS cursor: show a small marker at the real pointer.
      const point = async ({ x, y }) => {
        await page.mouse.move(x, y, { steps: 8 });
        await call('ui.move', { x, y });
        await page.evaluate(({ x, y }) => {
          let marker = document.getElementById('scene-pointer');
          if (!marker) {
            marker = document.createElement('div');
            marker.id = 'scene-pointer';
            document.body.append(marker);
          }
          marker.style.cssText = `position:fixed;left:${x - 3}px;top:${y - 3}px;width:6px;height:6px;border:1px solid white;border-radius:50%;background:black;pointer-events:none;z-index:2147483647`;
        }, { x, y });
      };
      await point(pointer);
      let previousPrefs;
      if (coat !== null || agent !== null) {
        previousPrefs = await call('ui.prefs', {});
      }
      const handleName = h => h.handle ?? h.name ?? h.id ?? '';
      const yarnEvents = [];
      let yarnBall;
      const yarnHandle = async (predicate, description) => {
        const handles = await call('ui.handles', {});
        const target = handles.find(predicate);
        assert(target, `yarn: missing ${description}; handles: ${JSON.stringify(handles)}`);
        return handleName(target);
      };
      const pressHandle = async handle => {
        const at = await call('ui.at', { handle });
        assert(Array.isArray(at) && at.length === 2 && at.every(Number.isFinite), `yarn: position for ${handle}`);
        await point({ x: at[0], y: at[1] });
        await call('ui.click', { x: at[0], y: at[1] });
      };
      const openCatCard = async () => {
        await pressHandle(await yarnHandle(h => handleName(h) === 'titlebar:solidcat', 'cat card'));
      };
      let agentWork;
      const commands = [];
      try {
        if (agent !== null) {
          await call('ui.prefs', { cat_agent: agent });
          assert.equal((await call('ui.prefs', {})).cat_agent, agent, `${name}: agent preference must round-trip`);
          await call('ui.agent_cursor', { show: true });
        }
        if (morph && (!Object.hasOwn(previousPrefs, 'cat_chonk') || !Object.hasOwn(previousPrefs, 'cat_coat'))) {
          const reason = 'cat_chonk or cat_coat preference unavailable';
          console.log(`${name}: skipped: ${reason}`);
          evidence.scenes.push({ name, skipped: reason });
          continue;
        }
        if (morph) await call('ui.prefs', { cat_chonk: chonk });
        if (coat !== null) {
          await call('ui.prefs', { cat_coat: coat });
          const prefs = await call('ui.prefs', {});
          if (morph && prefs.cat_coat !== coat) {
            const reason = `bundled coat ${coat} unavailable`;
            console.log(`${name}: skipped: ${reason}`);
            evidence.scenes.push({ name, skipped: reason });
            continue;
          }
          if (morph) assert(Math.abs(prefs.cat_chonk - chonk) < 0.00001, `${name}: chonk preference must round-trip`);
          assert.equal(prefs.cat_coat, coat, `${name}: coat preference must round-trip`);
        }
        if (nudge) {
          previousPrefs = await call('ui.prefs', {});
          await call('ui.prefs', { cat_save_nudge: true, cat_save_nudge_minutes: 1 });
          await call('engine.execute', { command: 'solid.sphere', params: {
            body_name: 'Save nudge proof', radius: 10, center: [0, 0, 10],
          } });
        }
        const stops = [];
        const frames = resolve(directory, `solidcat-app-${name}-frames`);
        mkdirSync(frames, { recursive: true });
        const start = Date.now();
        let count = 0;
        let stripFrame;
        let stripFrameMs;
        let personMoved = false;
        if (agent !== null) {
          // Start requests without blocking frame capture. Each reply must arrive before
          // the next command starts; attach the error handler immediately.
          agentWork = (async () => {
            const work = [
              ['solid.box', { body_name: 'Agent box', width: 20, depth: 20, height: 20, center: [0, 0, 10] }],
              ['solid.cylinder', { body_name: 'Agent cylinder', radius: 8, height: 25, center: [30, 0, 0] }],
              ['solid.sphere', { body_name: 'Agent sphere', radius: 10, center: [-30, 0, 10] }],
            ];
            for (const [index, [command, params]] of work.entries()) {
              await page.waitForTimeout(Math.max(0, start + index * 3000 - Date.now()));
              const result = await call('engine.execute', { command, params });
              assert(result != null && result.error == null && result.ok !== false && result.success !== false,
                `${name}: ${command} must complete: ${JSON.stringify(result)}`);
              commands.push({ command, completedAt: Date.now() - start, result });
              if (agent === 'cat') {
                const handles = await call('ui.handles', {});
                assert(!handles.some(h => /agent[_:]?(cursor|arrow)|(cursor|arrow)[_:]?agent/i.test(h.handle ?? h.name ?? h.id ?? '')),
                  `${name}: agent arrow handle must be absent while the cat is the pointer`);
              }
            }
          })().then(() => null, error => error);
        }
        if (yarn) await openCatCard();
        let yarnStage = 0;
        // Wall-clock window stays bounded even when software WebGPU captures are slow.
        while (Date.now() - start < seconds * 1000) {
          if (yarn && yarnStage === 0 && Date.now() - start >= 1000) {
            await pressHandle(await yarnHandle(h => /^Yarn ball$/i.test(h.text ?? '') || /(?:menu|helper).*yarn/i.test(handleName(h)), 'Yarn ball button'));
            await call('ui.key', { key: 'Escape' });
            yarnEvents.push({ action: 'out', at: Date.now() - start });
            yarnStage = 1;
          }
          if (yarn && yarnStage === 1 && Date.now() - start >= 2000) {
            // Resolve the live ball, excluding the card's toggle, before real held-button input.
            yarnBall = await yarnHandle(h => /yarn|ball/i.test(handleName(h))
              && !/menu|button|titlebar|helper/i.test(handleName(h)), 'live yarn ball');
            const at = await call('ui.at', { handle: yarnBall });
            assert(Array.isArray(at) && at.length === 2 && at.every(Number.isFinite), 'yarn: live ball position');
            await point({ x: at[0], y: at[1] });
            await page.mouse.down();
            try {
              // Real primary-button state feeds sc.buttons bit 0 throughout the drag.
              const direction = at[0] < x + width / 2 ? 1 : -1;
              await page.mouse.move(Math.max(x + 20, Math.min(x + width - 20, at[0] + direction * width * 0.25)),
                Math.max(y + 20, Math.min(y + height - 20, at[1] - height * 0.12)), { steps: 12 });
            } finally {
              await page.mouse.up();
            }
            yarnEvents.push({ action: 'fling', at: Date.now() - start, handle: yarnBall });
            yarnStage = 2;
          }
          if (yarn && yarnStage === 2 && Date.now() - start >= 10000) {
            await openCatCard();
            await pressHandle(await yarnHandle(h => /Put the yarn away/i.test(h.text ?? '')
              || /(?:menu|helper).*yarn/i.test(handleName(h)), 'Put the yarn away button'));
            await call('ui.key', { key: 'Escape' });
            await page.waitForTimeout(250);
            const remaining = await call('ui.handles', {});
            assert(!remaining.some(h => handleName(h) === yarnBall), 'yarn: ball must disappear after putting it away');
            yarnEvents.push({ action: 'away', at: Date.now() - start });
            yarnStage = 3;
          }
          if (agent === 'chase' && !personMoved && Date.now() - start >= 4000) {
            // Only real person input ends the idle interval; agent requests above do not.
            const next = { x: x + width * 0.75, y: y + height * 0.65 };
            await point(next);
            stops.push({ at: Date.now() - start, pointer: next });
            personMoved = true;
          }
          // The tour moves to its next stop every 8 s.
          const stop = roam ? Math.min(tour.length - 1, Math.floor((Date.now() - start) / 8000)) : 0;
          if (roam && stops.length <= stop) {
            stops.push({ at: Date.now() - start, pointer: tour[stop] });
            await point(tour[stop]);
          }
          const frameMs = Date.now() - start;
          await page.screenshot({ path: resolve(frames, `${String(count).padStart(5, '0')}.png`), clip });
          // Compare the first captured frame at the same four-second scene time.
          // Natural simulation timing varies with screenshot latency; no shader state is injected.
          if (name.startsWith('chonk-') && !stripFrame && frameMs >= 4000) {
            stripFrame = resolve(frames, `${String(count).padStart(5, '0')}.png`);
            stripFrameMs = frameMs;
            stripFrames.push(stripFrame);
          }
          count++;
          await page.waitForTimeout(Math.max(0, start + count * 1000 / 12 - Date.now()));
        }
        if (yarn) assert.equal(yarnStage, 3, 'yarn: complete out, fling, and away sequence');
        let elapsedMs = Date.now() - start;
        if (agentWork) {
          const error = await agentWork;
          if (error) throw error;
          assert.equal(commands.length, 3, `${name}: all three agent commands completed`);
          if (agent === 'chase') assert(personMoved, `${name}: person moved after four idle seconds`);
        }
        if (nudge) {
          const handles = await call('ui.handles', {});
          const named = name => handles.find(h => (h.handle ?? h.name ?? h.id) === name);
          assert(named('cat_helper:save'), 'nudge: Save target must exist');
          const bubble = named('cat_helper:text');
          assert(bubble && /Unsaved/.test(bubble.text), 'nudge: bubble text must contain Unsaved');
          // Keep an asserted bubble frame in the GIF, even on a slow capture host.
          await page.screenshot({ path: resolve(frames, `${String(count).padStart(5, '0')}.png`), clip });
          count++;
          elapsedMs = Date.now() - start;
          const [laterX, laterY] = await call('ui.at', { handle: 'cat_helper:later' });
          await point({ x: laterX, y: laterY });
          await call('ui.click', { x: laterX, y: laterY });
          const deadline = Date.now() + 10000;
          await point(pointer);
          let left = false;
          do {
            const remaining = await call('ui.handles', { prefix: 'cat_helper' });
            left = !remaining.some(h => ['cat_helper', 'cat_helper:text', 'cat_helper:face',
              'cat_helper:save', 'cat_helper:later'].includes(h.handle ?? h.name ?? h.id));
            if (left) break;
            await page.waitForTimeout(Math.min(250, Math.max(0, deadline - Date.now())));
          } while (Date.now() < deadline);
          assert(left, 'nudge: bubble and cat helper must leave within 10 s of Later');
          await call('ui.prefs', {
            cat_save_nudge: previousPrefs.cat_save_nudge,
            cat_save_nudge_minutes: previousPrefs.cat_save_nudge_minutes,
          });
        }
        const logs = catLines.slice(lineStart);
        const record = { name, requestedSeconds: seconds, elapsedMs, frames: count, pointer, clip, stops, commands, yarnEvents,
          stripFrameMs, actualFps: count * 1000 / elapsedMs, console: logs };
        evidence.scenes.push(record);
        const reference = resolve(media, `${name}.gif`);
        // Whole-view scenes have no README reference: keep the view's shape at 960 wide.
        const header = wholeView ? null : readFileSync(reference);
        const w = wholeView ? 960 : header.readUInt16LE(6);
        const h = wholeView ? 2 * Math.round(960 * clip.height / clip.width / 2) : header.readUInt16LE(8);
        const app = resolve(directory, `solidcat-app-${name}.gif`);
        await encode(['-framerate', String(record.actualFps), '-i', resolve(frames, '%05d.png'),
          '-filter_complex', `[0:v]fps=12,scale=${w}:${h}:force_original_aspect_ratio=decrease,pad=${w}:${h}:(ow-iw)/2:(oh-ih)/2,split[a][b];[a]palettegen[p];[b][p]paletteuse`,
          '-loop', '0', app]);
        if (!wholeView) await encode(['-stream_loop', '-1', '-i', reference, '-i', app,
          '-filter_complex', '[0:v]fps=12,setpts=PTS-STARTPTS[l];[1:v]fps=12,setpts=PTS-STARTPTS[r];[l][r]hstack=shortest=1,split[a][b];[a]palettegen[p];[b][p]paletteuse',
          '-loop', '0', resolve(directory, `solidcat-app-vs-readme-${name}.gif`)]);
        assert(logs.some(l => /cat: running/.test(l)), `${name}: cat never running; see WebGPU console log`);
        assert(logs.some(l => /overlay .*: loaded/.test(l)), `${name}: overlay never loaded`);
        assert(logs.some(l => /overlay .*: drawing [1-9]\d* sprite/.test(l)), `${name}: no sprites drawn`);
      } finally {
        // Settle outstanding requests before restoring scene preferences, even on failure.
        if (agentWork) await agentWork;
        if (agent !== null && previousPrefs) {
          try {
            await call('ui.agent_cursor', { show: false });
          } finally {
            await call('ui.prefs', { cat_agent: previousPrefs.cat_agent });
            assert.equal((await call('ui.prefs', {})).cat_agent, previousPrefs.cat_agent,
              `${name}: restore agent preference`);
          }
        }
        if (morph && previousPrefs && Object.hasOwn(previousPrefs, 'cat_chonk')) {
          await call('ui.prefs', { cat_chonk: previousPrefs.cat_chonk });
        }
        if (coat !== null && previousPrefs && Object.hasOwn(previousPrefs, 'cat_coat')) {
          await call('ui.prefs', { cat_coat: previousPrefs.cat_coat });
          const restored = await call('ui.prefs', {});
          assert.equal(restored.cat_coat, previousPrefs.cat_coat, `${name}: restore coat preference`);
        }
      }
    }
    if (stripFrames.length === 3) {
      await encode([...stripFrames.flatMap(path => ['-i', path]),
        '-filter_complex', '[0:v][1:v][2:v]hstack=inputs=3',
        '-frames:v', '1', resolve(directory, 'chonk-strip.png')]);
    } else {
      console.log('chonk-strip.png: skipped: three chonk frames unavailable');
    }
  } finally {
    writeFileSync(resolve(directory, 'solidcat-app-scenes.json'), JSON.stringify(evidence, null, 2));
  }
}
