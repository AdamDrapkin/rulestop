// Who takes the elevator in a real page: done people ride down and walk to the front desk, new ones ride up.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures. Every agent is made up.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { reset } from '../src/towers.mjs';
import { makeProject, put, run, session, mainLog, end } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 300e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

// n people, of whom `busy` (their numbers, spread over the floors) are at work
async function open(t, n, busy, { width = 1440, ...more } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const p = makeProject(n, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1');
  for (const i of busy) run(p, `helper-${i}`);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600, ...more }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  t.after(() => context.close());
  page.setDefaultTimeout(60000);
  await page.addInitScript(() => {
    // nobody is ever drawn walking twice
    window.most = 0; window.twice = []; window.trail = {};
    const look = () => {
      const walking = [...document.querySelectorAll('.liftwalker')], who = walking.map((w) => w.dataset.who);
      for (const w of walking) (window.trail[w.dataset.who] ||= []).push(w.getAttribute('transform').match(/-?[\d.]+/g).map(Number));
      window.most = Math.max(window.most, who.length);
      if (new Set(who).size !== who.length) window.twice.push(who.join());
      requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
  const began = Date.now();
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  const firstDraw = Date.now() - began;
  await page.waitForTimeout(3000);
  return { p, page, errors, firstDraw };
}
const state = (page) => page.evaluate(() => ({ ...window.officeLifts, most: window.most, twice: window.twice.length }));
const finish = (p, ids) => { for (const i of ids) end(p, `helper-${i}`); };
const arrived = (page, n) => page.waitForFunction((n) => window.officeLifts.desk >= n && !window.officeLifts.walking, n);
const toFloor = async (page) => { if (page.viewportSize().width < 600) { await page.locator('#toFloor').click(); await page.waitForTimeout(1200); } };
const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
// Each one who walked: never off the floor's own route from a lift door, and last seen at the front desk.
async function toFrontDesk(page) {
  const r = await page.evaluate(() => {
    const map = JSON.parse(document.querySelector('#walkers').dataset.map), on = ([x, y]) => [(x - y) * 30, (x + y) * 15];
    const doors = [...document.querySelectorAll('.tower .lift[data-door]')].map((l) => l.dataset.door.split(',').map(Number));
    const routes = doors.map(([x, y]) => window.OfficeWalk.route(map, [x, y, 0, 0], map.front).map(on));
    const near = ([px, py], [ax, ay], [bx, by]) => { const dx = bx - ax, dy = by - ay, q = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(px - ax - q * dx, py - ay - q * dy); };
    const off = (p) => Math.min(...routes.flatMap((path) => path.slice(1).map((b, i) => near(p, path[i], b))));
    const trails = Object.values(window.trail), front = on(map.front);
    return { walked: trails.length, stray: Math.max(...trails.flat().map(off)), short: Math.max(...trails.map((t) => Math.hypot(t.at(-1)[0] - front[0], t.at(-1)[1] - front[1]))) };
  });
  assert.ok(r.walked > 0);
  assert.ok(r.stray <= 2, `${r.stray} off the paths`);
  assert.ok(r.short <= 20, `last seen ${r.short} from the front desk`);
  return r.walked;
}
// every `step`th person from the second floor up
const some = (count, step) => Array.from({ length: count }, (_, i) => 18 + i * step);

for (const [count, step] of [[1, 1], [4, 11], [20, 2]]) {
  test(`${count} done at once on their floors: each reaches the front desk, none twice`, skip, async (t) => {
    const busy = some(count, step), { p, page, errors } = await open(t, 60, busy);
    finish(p, busy);
    await page.waitForSelector('.liftwalker', { state: 'attached' });
    await arrived(page, count);
    await page.waitForTimeout(3000);
    const s = await state(page);
    assert.equal(s.desk, count);
    assert.equal(s.twice, 0);
    assert.equal(await toFrontDesk(page), count);
    assert.deepEqual(errors, []);
  });
}

test('someone new walks in and rides up', skip, async (t) => {
  const { p, page, errors } = await open(t, 40, []);
  put(path.join(p.project, '.claude/agents', 'helper-41.md'), '---\nname: helper-41\ndescription: Builds the features\ntools: Read\n---\nNew.\n');
  await page.waitForSelector('.liftwalker', { state: 'attached' });
  await page.waitForFunction(() => window.officeLifts.up === 1);
  assert.deepEqual(errors, []);
});

test('with less motion nobody rides', skip, async (t) => {
  const { p, page, errors } = await open(t, 40, [20, 36], { reducedMotion: 'reduce' });
  finish(p, [20, 36]);
  await page.waitForTimeout(5000);
  const s = await state(page);
  assert.deepEqual([s.most, s.desk, s.walking], [0, 0, 0]);
  assert.deepEqual(errors, []);
});

for (const width of [1440, 390]) {
  test(`a ride seen from outside and inside, ${width} wide`, skip, async (t) => {
    const busy = [20, 36, 52, 68, 84], { p, page, errors } = await open(t, 96, busy, { width });
    await toFloor(page);
    finish(p, busy);
    await page.waitForFunction(() => [...document.querySelectorAll('#scene .lift .car')].some((c) => Number(/ (-?\d+)\)/.exec(c.getAttribute('transform') || '')?.[1]) < -150), null, { polling: 'raf' });
    await shot(page, `ride-outside-${width}`);
    await arrived(page, busy.length);
    for (const i of busy) run(p, `helper-${i}`);
    await page.waitForTimeout(8000);
    if (width < 600) await page.locator('.chips [data-enter]').click(); else await page.locator('#scene .tower .storey').first().click();
    await page.waitForSelector('#inside:not([hidden]) .floorplate');
    finish(p, busy);
    await page.waitForFunction(() => document.querySelector('#inside .tin-slot[data-at="0"] .liftshaft.car-open .riders > g'), null, { polling: 'raf' });
    await shot(page, `ride-inside-${width}`);
    assert.deepEqual(errors, []);
  });
}

test('1,000 people, 100 done at once: all leave and are counted; at most 24 are drawn walking', skip, async (t) => {
  const busy = some(100, 9), { p, page, errors, firstDraw } = await open(t, 1000, busy);
  await page.evaluate(() => {
    window.gaps = [];
    let last = performance.now();
    const tick = (now) => { window.gaps.push(now - last); last = now; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
  finish(p, busy);
  await arrived(page, 100);
  const s = await state(page), gaps = await page.evaluate(() => window.gaps.sort((a, b) => a - b));
  t.diagnostic(`first drawing ${firstDraw} ms; frame: median ${Math.round(gaps[gaps.length >> 1])} ms, 95th ${Math.round(gaps[Math.floor(gaps.length * 0.95)])} ms`);
  assert.equal(s.desk, 100);
  assert.ok(s.most <= 24, `${s.most} walking`);
  await toFrontDesk(page);
  assert.ok(gaps[gaps.length >> 1] <= 100, 'it lags');
  assert.equal(s.twice, 0);
  assert.deepEqual(errors, []);
});

test('20 leaving at once of 150: how long a frame takes', skip, async (t) => {
  const busy = some(20, 6), { p, page } = await open(t, 150, busy);
  await page.evaluate(() => {
    window.gaps = [];
    let last = performance.now();
    const tick = (now) => { window.gaps.push(now - last); last = now; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
  finish(p, busy);
  await arrived(page, 20);
  const gaps = await page.evaluate(() => window.gaps.sort((a, b) => a - b));
  t.diagnostic(`frame: median ${Math.round(gaps[gaps.length >> 1])} ms, 95th ${Math.round(gaps[Math.floor(gaps.length * 0.95)])} ms`);
  assert.ok(gaps[gaps.length >> 1] < 50);
});
