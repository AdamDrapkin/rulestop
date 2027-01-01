#!/usr/bin/env node
// Makes docs/office-cities/floor-added.gif: one more agent joins 31 and the main session, two full floors, and the office adds a floor.
//   node cities/cities-floor.mjs        needs ffmpeg and Playwright with Chromium (OFFICE_PLAYWRIGHT if Node cannot find it)
// The real office page is started on a made-up company. The page's own animation is paused when it begins and stepped
// frame by frame, so every frame is a screenshot of what the page draws. The page may ask nothing outside this computer.
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { serve, computerKey } from '../src/server.mjs';
import { reset } from '../src/towers.mjs';
import { temp, put, run, session, mainLog } from '../test/make.mjs';
import { slug } from '../src/readers/claude-code.mjs';
import { NAMES } from '../examples/company-words.mjs';

export const PEOPLE = 31, NAME = 'Simulated: Bluefern';
export const GIF = fileURLToPath(new URL('../../docs/office-cities/floor-added.gif', import.meta.url));
const ROOM = 'Engineering', FPS = 15, SECONDS = 2.4, BEFORE = 1.2, AFTER = 2;

const agent = (p, name) => put(path.join(p.project, '.claude/agents', `${name}.md`), `---\nname: ${name}\ndescription: Simulated builder.\ntools: Read\n---\nSimulated. Does no work.\n`);
// the business file names only those who are there
const seats = (p, n) => put(path.join(p.project, '.office/business.json'), JSON.stringify({ name: NAME, rooms: [{ name: ROOM }], agents: Object.fromEntries(p.names.slice(0, n).map((x) => [x, ROOM])) }));
export function world() {
  const root = fs.realpathSync(temp('cf-')), project = path.join(root, 'Simulated company'), home = path.join(root, 'home');
  const p = { project, home, records: path.join(home, '.claude/projects', slug(project)), names: NAMES.slice(0, PEOPLE + 1).map((n) => `builder-${n}`) };
  fs.mkdirSync(home, { recursive: true });
  for (const n of p.names.slice(0, PEOPLE)) agent(p, n);
  seats(p, PEOPLE);

  put(path.join(project, '.office/settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p);
  p.names.slice(0, PEOPLE).forEach((n, i) => { if (i % 3 !== 2) run(p, n, { title: 'simulated work' }); });
  return p;
}

export async function record({ lib = process.env.OFFICE_PLAYWRIGHT || 'playwright', out = GIF, keep = '' } = {}) {
  const playwright = await import(lib), chromium = playwright.chromium || playwright.default.chromium;
  reset();
  const p = world(), frames = keep || temp('cf-frames-');
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), origin = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch().catch((e) => { srv.close(); srv.closeAllConnections(); throw e; });
  try {
    const context = await browser.newContext({ viewport: { width: 1100, height: 900 }, locale: 'en-US', permissions: ['notifications'] }), page = await context.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await context.route('**/*', (r) => (r.request().url().startsWith(origin + '/') || r.request().url().startsWith('data:') ? r.continue() : r.abort()));
    await page.addInitScript(() => {
      window.grew = [];
      // once it has grown the page stops asking for news, so no redraw starts the growth over between two frames
      const ask = window.fetch;
      window.fetch = (u, o) => (window.grew.length && u === '/state.json' ? new Promise(() => {}) : ask(u, o));
      // the moment the office says it grew, its own animation is held at its start
      document.addEventListener('office:grew', (e) => {
        window.grew.push(e.detail.floors);
        window.held = document.getAnimations().filter((a) => a.effect?.target?.closest?.('#scene .tower'));
        window.held.forEach((a) => a.pause());
        const delays = [...document.querySelectorAll('#scene .tower .tower-drop')].map((x) => parseFloat(x.style.getPropertyValue('--d')) || 0);
        window.ago = Math.max(0, -Math.min(...delays)); // how far it had run when the page drew it
      });
    });
    await page.goto(`${origin}/#k=${computerKey(p.project)}`);
    await page.waitForSelector('#scene .tower', { state: 'attached' });
    await page.waitForTimeout(2500);
    const floors = () => page.locator('#scene .tower').first().getAttribute('data-floors').then(Number);
    const list = [], shoot = async (seconds) => { const f = path.join(frames, `f${String(list.length).padStart(3, '0')}.png`); await page.screenshot({ path: f }); list.push([f, seconds]); };
    const before = await floors();
    await shoot(BEFORE);
    run(p, p.names[PEOPLE], { title: 'simulated work' }); seats(p, PEOPLE + 1); agent(p, p.names[PEOPLE]); // the file that hires comes last
    await page.waitForFunction(() => window.held?.length, null, { polling: 'raf' });
    const drop = [];
    for (let i = 0; i <= SECONDS * FPS; i++) {
      drop.push(await page.evaluate((t) => {
        for (const a of window.held) a.currentTime = (t - window.ago) * 1000;
        return Math.round(document.querySelector('#scene .tower .storey.tower-drop').getBoundingClientRect().y);
      }, i / FPS));
      await shoot(1 / FPS);
    }
    await page.evaluate(() => window.held.forEach((a) => a.finish()));
    await page.waitForTimeout(1500);
    await shoot(AFTER);
    const after = await floors(), grew = await page.evaluate(() => window.grew);
    const txt = path.join(frames, 'list.txt');
    put(txt, list.map(([f, s]) => `file '${f}'\nduration ${s.toFixed(3)}`).join('\n') + `\nfile '${list.at(-1)[0]}'\n`);
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', txt, '-vf', 'scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle', '-fps_mode', 'vfr', '-final_delay', String(AFTER * 100), '-loop', '0', out]);
    return { before, after, grew, drop, errors, frames };
  } finally {
    await browser.close(); srv.close(); srv.closeAllConnections();
  }
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const got = await record({ keep: process.argv[2] ? path.resolve(process.argv[2]) : '' });
  console.log(`${got.before} floors, then ${got.after}. ${fs.statSync(GIF).size} bytes.`);
}
