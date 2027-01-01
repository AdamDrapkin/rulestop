// Make the office's pictures again: day, work, weather and moon (moving).
//   node docs/gifs/office.mjs [name ...]        needs ffmpeg and Playwright with Chromium
//   PLAYWRIGHT=/path/to/playwright/index.mjs    if Node cannot find it
//   OFFICE_STILLS=/a/folder                     keep the first, middle and last frame of each
// The real office is started on a made-up small business with made-up agents, in Denver. The page's clock is set and the weather
// question is answered by this script, so time is sped up and the weather is made up. Nothing of the maker's is read, and
// the page may ask nothing outside this computer. Every frame is a screenshot of the page: a part of it, at most, never drawn on.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { serve, keyOf } from '../../office/src/server.mjs';
import { change } from '../../office/src/store.mjs';
import { slug } from '../../office/src/readers/claude-code.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
const playwright = await import(process.env.PLAYWRIGHT || 'playwright'), chromium = playwright.chromium || playwright.default.chromium;
const PLACE = [39.7, -105], ZONE = 'America/Denver';
const TEAM = [['planner', 'Plans the roadmap', 'plan the client list'], ['builder', 'Builds the features', 'build the price page'], ['reviewer', 'Reviews code and tests it', 'check the price page'],
  ['writer', 'Writes the docs', 'write the client email'], ['designer', 'Designs the screens', 'design the invoice'], ['bookkeeper', 'Keeps the budget and invoices', 'check the invoices']];

// a made-up project and home; the job records are written as Claude Code writes them
function world(top) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(top, 'w-'))), project = path.join(root, 'small-business'), home = path.join(root, 'home');
  const records = path.join(home, '.claude/projects', slug(project)), jobs = path.join(records, 'demo/subagents');
  const put = (f, t) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, t); };
  fs.mkdirSync(home);
  for (const [name, does] of TEAM) put(path.join(project, '.claude/agents', name + '.md'), `---\nname: ${name}\ndescription: ${does}\n---\n`);
  const entry = (type, more) => JSON.stringify({ type, timestamp: new Date().toISOString(), message: { role: type, content: [], ...more } }) + '\n';
  const log = (name) => path.join(jobs, `agent-${name}.jsonl`);
  put(path.join(home, '.claude/sessions/demo.json'), JSON.stringify({ cwd: project, pid: process.pid, status: 'busy', sessionId: 'demo' }));
  put(path.join(records, 'demo.jsonl'), entry('assistant', { stop_reason: 'tool_use' }));
  return {
    project, home,
    start(name) { put(path.join(jobs, `agent-${name}.meta.json`), JSON.stringify({ agentType: name, description: TEAM.find((t) => t[0] === name)[2] })); put(log(name), entry('assistant', { stop_reason: 'tool_use' })); },
    finish(name) { fs.appendFileSync(log(name), entry('assistant', { stop_reason: 'end_turn' })); },
    ask() { put(path.join(records, 'demo.jsonl'), entry('assistant', { stop_reason: 'tool_use', content: [{ type: 'tool_use', name: 'AskUserQuestion', input: {} }] })); },
    drop(name) { fs.rmSync(log(name)); fs.rmSync(path.join(jobs, `agent-${name}.meta.json`)); },
  };
}

async function open(browser, top, { sky = true, scale = 1, at, viewport = { width: 1200, height: 800 } }) {
  const w = world(top);
  const on = { sun: sky, moon: sky, stars: sky, weather: sky, fm: false };
  if (sky) change(w.project, { sky: { answer: 'yes', place: PLACE, on } });
  const srv = await serve({ project: w.project, home: w.home, port: 0, sky: { get: async () => { throw new Error('no network here'); } } }), origin = `http://127.0.0.1:${srv.address().port}`;
  const context = await browser.newContext({ viewport, deviceScaleFactor: scale, timezoneId: ZONE, locale: 'en-US', permissions: ['notifications'] });
  const page = await context.newPage(), now = { ms: at, wx: 'clear', words: 'Clear' }, away = [], errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await context.route('**/*', (route) => {
    const u = route.request().url();
    if (!u.startsWith(origin + '/') && !u.startsWith('data:')) { away.push(u); return route.abort(); }
    if (sky && u === origin + '/sky.json') return route.fulfill({ json: { answer: 'yes', place: PLACE, on, note: '', can: true, weather: { sky: now.wx, words: now.words, time: new Date(now.ms).toISOString() } } });
    return route.continue();
  });
  await page.clock.setFixedTime(new Date(at));
  await page.goto(`${origin}/#k=${keyOf(w.project)}`);
  await page.waitForSelector(sky ? '#lifesky canvas.st' : '#floor svg', { state: 'attached' });
  await page.waitForTimeout(1500);
  const settle = () => page.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));
  // one moment of the sky: the time, the weather, and how far the page's own moving parts have run (seconds)
  async function moment(ms, wx, words, run) {
    const fresh = wx !== now.wx || words !== now.words;
    Object.assign(now, { ms, wx, words });
    await page.clock.setFixedTime(new Date(ms));
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    const drawn = { clear: 'clear', cloudy: /partly/i.test(words) ? 'partly' : 'cloudy', rain: 'rain', snow: 'snow', fog: 'fog', thunder: 'storm' }[wx];
    await page.waitForSelector(`#lifesky[data-wx="${drawn}"]`, { state: 'attached' });
    if (fresh) await page.waitForTimeout(60);
    await page.evaluate((run) => {
      dispatchEvent(new Event('resize')); if (window.__paint) window.__paint();
      for (const a of document.getAnimations()) {
        if (a.animationName === 'sky-fall') { a.pause(); a.currentTime = run * 1000; }
        else if (a.animationName === 'sky-flash') { a.pause(); a.currentTime = run * 1000 % 9000; }
        else a.finish?.();
      }
    }, run);
    await settle();
  }
  const close = async () => { await context.close(); srv.close(); srv.closeAllConnections(); if (away.length || errors.length) throw new Error('page: ' + JSON.stringify({ away, errors })); };
  return { w, page, moment, settle, close };
}

// frames: a screenshot and how long it stays
function film(top) {
  const list = [];
  return {
    list,
    async add(page, seconds, clip) { const f = path.join(top, `f${String(list.length).padStart(4, '0')}.png`); await page.screenshot({ path: f, clip }); list.push([f, seconds]); },
    join(name, width, colors) {
      const txt = path.join(top, 'list.txt');
      fs.writeFileSync(txt, list.map(([f, s]) => `file '${f}'\nduration ${s}\n`).join('') + `file '${list.at(-1)[0]}'\n`);
      const out = path.join(HERE, name + '.gif');
      execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', txt, '-vf',
        `scale=${width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=${colors}:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle`,
        '-fps_mode', 'vfr', '-final_delay', String(Math.round(list.at(-1)[1] * 100)), '-loop', '0', out]);
      if (process.env.OFFICE_STILLS) for (const [i, n] of [[0, 'first'], [list.length >> 1, 'middle'], [list.length - 1, 'last']]) fs.copyFileSync(list[i][0], path.join(process.env.OFFICE_STILLS, `${name}-${n}.png`));
      const seconds = list.reduce((s, [, d]) => s + d, 0);
      console.log(`${name}.gif ${Math.round(fs.statSync(out).size / 1000)} KB, ${seconds.toFixed(1)} s, ${list.length} frames`);
    },
  };
}
// the sky and the floor, without the top bar and the side panel
const SKY = { x: 0, y: 72, width: 784, height: 600 };
const t = (day, hm) => Date.parse(`2026-12-${day}T${hm}:00-07:00`);

const PICTURES = {
  // one day: sunrise, noon, rain passing, sunset, stars and moon, snow, morning
  async day(browser, top, f) {
    const o = await open(browser, top, { at: t(17, '07:20') });
    for (const name of ['planner', 'builder', 'reviewer']) o.w.start(name);
    await o.page.waitForTimeout(1500);
    let run = 0;
    const span = async (from, to, n, seconds, wx = 'clear', words = 'Clear') => {
      for (let i = 0; i < n; i++) { run += seconds; await o.moment(from + (to - from) * i / n, wx, words, run); await f.add(o.page, seconds, SKY); }
    };
    await span(t(17, '07:20'), t(17, '08:40'), 9, 0.2);                                     // sunrise
    await span(t(17, '08:40'), t(17, '12:00'), 7, 0.2);                                     // to noon
    await span(t(17, '12:00'), t(17, '12:40'), 3, 0.3, 'cloudy', 'Partly Cloudy');
    await span(t(17, '12:40'), t(17, '14:00'), 12, 0.17, 'rain', 'Rain');                   // rain passes
    await span(t(17, '14:00'), t(17, '14:40'), 3, 0.3, 'cloudy', 'Partly Cloudy');
    await span(t(17, '14:40'), t(17, '17:40'), 16, 0.2);                                    // sunset
    await span(t(17, '17:40'), t(17, '21:40'), 14, 0.22);                                   // stars and the moon
    await span(t(17, '22:00'), t(18, '01:00'), 18, 0.18, 'snow', 'Snow');
    await span(t(18, '05:50'), t(18, '07:20'), 8, 0.22);                                    // morning
    await o.close(); f.join('day', 680, 96);
  },
  // the same late morning under each kind of sky
  async weather(browser, top, f) {
    const o = await open(browser, top, { at: t(17, '10:30') });
    for (const name of ['planner', 'builder', 'reviewer']) o.w.start(name);
    await o.page.waitForTimeout(1500);
    let run = 0;
    const hold = async (wx, words, n, seconds, runs) => {
      for (let i = 0; i < n; i++) { run += seconds; await o.moment(t(17, '10:30'), wx, words, runs ? runs[i] : run); await f.add(o.page, seconds, SKY); }
    };
    await hold('clear', 'Clear', 1, 1.3);
    await hold('cloudy', 'Cloudy', 1, 1.3);
    await hold('fog', 'Fog', 1, 1.3);
    await hold('rain', 'Rain', 8, 0.17);
    await hold('thunder', 'Thunderstorm', 6, 0.22, [8.0, 8.2, 0.09, 0.5, 0.8, 1.1]);        // one flash
    await hold('snow', 'Snow', 9, 0.17);
    await o.close(); f.join('weather', 680, 96);
  },
  // a month of moons, each at the night hour it stands highest, with the office's own words under it
  async moon(browser, top, f) {
    const o = await open(browser, top, { scale: 2.5, at: t(11, '19:00') });
    for (let d = 0; d <= 26; d += 2) {
      const ms = await o.page.evaluate(([from, d, lat, lon]) => {
        let best = null;
        for (let ms = from + d * 864e5, i = 0; i < 144; i++, ms += 6e5) {
          const m = window.moonAt(ms, lat, lon); if (window.__sunPos(ms, lat, lon).alt < -8 && m.alt > 12 && (!best || m.alt > best[1])) best = [ms, m.alt];
        }
        return best && best[0];
      }, [t(11, '12:00'), d, ...PLACE]);
      if (!ms) continue;
      await o.page.mouse.move(2, 790);
      await o.moment(ms, 'clear', 'Clear', 0);
      const b = await o.page.locator('#lifesky .mn').boundingBox();
      await o.page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
      await o.page.waitForSelector('#moontip'); await o.settle();
      const tip = await o.page.locator('#moontip').boundingBox(), x = tip.x + tip.width / 2;
      await f.add(o.page, 0.7, { x: Math.round(x - 140), y: Math.round(b.y - 12), width: 280, height: 140 });
    }
    await o.close(); f.join('moon', 560, 64);
  },
  // the open office: jobs start, one finishes, the main session asks a question, a person's card is opened
  async work(browser, top, f) {
    const o = await open(browser, top, { sky: false, at: t(17, '10:30') });
    const show = async (seconds, then) => { if (then) { await then(); await o.page.waitForTimeout(2200); } await o.settle(); await f.add(o.page, seconds); };
    await show(1.3, () => o.w.start('planner'));
    await show(0.9, () => o.w.start('builder'));
    await show(0.9, () => o.w.start('reviewer'));
    await show(0.9, () => o.w.start('writer'));
    await show(1.6, () => o.w.finish('writer'));
    await show(1.8, () => o.w.ask());
    await show(2.6, () => o.page.locator('#slab').getByText('builder', { exact: true }).first().click());
    await show(0.6, () => o.page.keyboard.press('Escape'));
    await o.close(); f.join('work', 800, 128);
  },
};

const names = process.argv.slice(2).length ? process.argv.slice(2) : ['day', 'work', 'weather', 'moon'];
const browser = await chromium.launch({ channel: 'chromium' }); // the whole browser, still headless: the headless shell denies notices, and the page then says so
try {
  for (const name of names) {
    const top = fs.mkdtempSync(path.join(os.tmpdir(), 'office-gif-'));
    try { await PICTURES[name](browser, top, film(top)); } finally { fs.rmSync(top, { recursive: true, force: true }); }
  }
} finally { await browser.close(); }
process.exit(0);
