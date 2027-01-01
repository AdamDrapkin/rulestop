// The windows of a floor and the glass outside show the office's own sky. The browser part runs only when
// OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { floorPlate } from '../src/tower-inside.mjs';
import { building, DEFS } from '../src/tower.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';
import { reset } from '../src/towers.mjs';

const count = (s, re) => (s.match(re) || []).length;
const members = Array.from({ length: 20 }, (_, i) => ({ key: `a-${i}`, who: `Agent ${i}`, says: 'Writing', state: 'working' }));

test('each window and each glass front has a pane of the sky, and nothing is painted a fixed day or night', () => {
  const plate = floorPlate({ number: 1, people: members.slice(0, 4), first: 1, color: '#4a7fb5', night: true });
  assert.equal(count(plate, /class="skypane"/g), 3);
  assert.doesNotMatch(plate, /#2b2b5c|#bfe0fb/);
  const out = building({ id: 'r', name: 'R', color: '#4a7fb5', members }, { cx: 0, cy: 0 }).body;
  assert.equal(count(out, /class="skypane"/g), 4); // two floors, two fronts each
  assert.match(DEFS, /id="towersky"[^]*var\(--sky0[^]*var\(--sky1/);
  for (const wx of ['partly', 'cloudy', 'rain', 'heavy', 'storm', 'snow', 'fog']) assert.match(DEFS, new RegExp(`data-wx=${wx}\\]`));
  assert.match(DEFS, /prefers-reduced-motion:reduce/);
});

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, reducedMotion) {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const p = makeProject(20, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1'); run(p, 'helper-20');
  change(p.project, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  const weather = (sky, words) => fs.writeFileSync(path.join(p.project, '.office/weather.json'), JSON.stringify({ sky, words, at: [39.7, -105], time: new Date().toISOString(), from: 'forecast' }));
  weather('rain', 'Light Rain');
  const srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: async () => { throw new Error('no network in a test'); } } });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, reducedMotion }), page = await context.newPage(), errors = [], asked = [];
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('request', (r) => asked.push(r.url()));
  await page.goto(`http://127.0.0.1:${srv.address().port}/?sky=rain&hour=23#k=${computerKey(p.project)}`);
  await page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
  await page.waitForSelector('#scene .tower .skypane', { state: 'attached' });
  const enter = async () => {
    const box = await page.locator('#scene .tower .storey').first().boundingBox();
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await page.waitForSelector('#inside:not([hidden]) .floorplate .skypane', { state: 'attached' });
  };
  const look = () => page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  return { page, weather, look, enter, errors, asked };
}
// what a pane shows: which weather layers are drawn and whether they move
const pane = (page, where) => page.evaluate((s) => {
  const p = document.querySelector(`${s} .skypane`), shown = (c) => getComputedStyle(p.querySelector(c)).display !== 'none';
  return { rain: shown('.wxrain'), snow: shown('.wxsnow'), fog: shown('.wxfog'), moving: [...p.querySelectorAll('.wxrain,.wxsnow,.wxbolt')].some((e) => getComputedStyle(e).animationName !== 'none') };
}, where);
const shot = async (page, name) => { if (shots) { await page.waitForTimeout(1500); await page.screenshot({ path: path.join(shots, `${name}.png`) }); } };

test('rain outside and inside, and a change reaches the open windows', skip, async (t) => {
  const o = await open(t, 'no-preference');
  assert.deepEqual(await pane(o.page, '#scene .tower'), { rain: true, snow: false, fog: false, moving: false }); // nothing moves on the floor (floor.mjs)
  await shot(o.page, 'sky-outside');
  await o.enter();
  assert.deepEqual(await pane(o.page, '#inside'), { rain: true, snow: false, fog: false, moving: true });
  await shot(o.page, 'sky-inside');
  // leave the preview for the office's own weather, with the floors still open
  o.weather('snow', 'Snow');
  await o.page.evaluate(() => document.querySelector('#skypre button').click()); await o.look();
  await o.page.waitForSelector('#lifesky[data-wx="snow"]', { state: 'attached' });
  assert.deepEqual(await pane(o.page, '#inside'), { rain: false, snow: true, fog: false, moving: true });
  const top = () => o.page.evaluate(() => getComputedStyle(document.querySelector('#towersky stop')).stopColor);
  await o.page.evaluate(() => document.body.style.setProperty('--sky0', 'rgb(1,2,3)'));
  assert.equal(await top(), 'rgb(1, 2, 3)');
  assert.deepEqual(o.asked.filter((u) => !u.startsWith('http://127.0.0.1')), []);
  assert.deepEqual(o.errors, []);
});
test('less motion: the rain stands still', skip, async (t) => {
  const o = await open(t, 'reduce');
  await o.enter();
  assert.deepEqual(await pane(o.page, '#inside'), { rain: true, snow: false, fog: false, moving: false });
});
