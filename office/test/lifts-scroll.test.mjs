// The lift inside a building rides with every kind of scroll, and the floors are drawn before they are seen. Looked at
// frame by frame in a real page. Every agent is made up.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';
import { reset } from '../src/towers.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 };
let browser;
test.after(() => browser?.close());

async function open(t, people, width = 1440, more = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const p = makeProject(people, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600, ...more }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  await page.goto(`${origin}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  await page.evaluate(() => document.querySelector('#scene .tower').dispatchEvent(new MouseEvent('click', { bubbles: true })));
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  await page.waitForTimeout(400);
  return { page, errors };
}

// every frame, after it is drawn: the cars seen and where, whether it rides, and any floor in view that is not drawn
const watch = (page) => page.evaluate(() => {
  const inside = document.querySelector('#inside'), scroller = inside.querySelector('.tin-scroll');
  window.frames_ = []; window.bare = [];
  const bare = (when) => {
    const box = scroller.getBoundingClientRect(), all = inside.querySelector('.tin-all').getBoundingClientRect(), pitch = parseFloat(inside.querySelector('.tin-slot').style.height);
    for (let at = 0; at < inside.querySelectorAll('nav button').length; at++) {
      const top = all.top + at * pitch;
      if (top < box.bottom - 1 && top + pitch > box.top + 1 && !inside.querySelector(`.tin-slot[data-at="${at}"] .floorplate`)) window.bare.push(`${when} ${at}`);
    }
  };
  scroller.addEventListener('scroll', () => bare('scrolled'));
  const look = () => {
    bare('frame');
    const box = scroller.getBoundingClientRect();
    const cars = [...inside.querySelectorAll('.tin-car svg .car, .tin-slot [data-lift="0"] .car')].map((c) => (c.getClientRects().length ? c.getBoundingClientRect() : null))
      .filter((r) => r && r.bottom > box.top && r.top < box.bottom).map((r) => r.top - box.top);
    window.frames_.push({ cars, flying: inside.classList.contains('flying'), top: scroller.scrollTop });
  };
  const tick = () => { requestAnimationFrame(tick); setTimeout(look); };
  tick();
});
const state = (page) => page.evaluate(() => {
  const s = document.querySelector('#inside .tin-scroll'), pitch = parseFloat(s.querySelector('.tin-slot').style.height);
  return { floors: s.scrollTop / pitch, pitch, top: s.scrollTop, flying: document.querySelector('#inside').classList.contains('flying'), frames: window.frames_, bare: window.bare };
});
const rested = async (page) => {
  await page.waitForFunction(() => {
    const s = document.querySelector('#inside .tin-scroll'), k = s.scrollTop / parseFloat(s.querySelector('.tin-slot').style.height);
    return !document.querySelector('#inside.flying') && Math.abs(k - Math.round(k)) < 0.004;
  }, null, { timeout: 6000 });
  await page.waitForTimeout(250);
};
// rode along, one car in every frame and never anywhere else, and stands on a floor at the end
async function check(page, what) {
  await page.waitForFunction(() => window.frames_.some((f) => f.flying), null, { timeout: 6000 }).catch(() => assert.fail(`${what}: the car rides`)); // a busy machine starts late
  await rested(page);
  const { frames, bare } = await state(page);
  assert.deepEqual(frames.filter((f) => f.cars.length !== 1).map((f) => f.cars.length), [], `${what}: one car seen in every frame`);
  const jumps = frames.slice(1).map((f, i) => Math.abs(f.cars[0] - frames[i].cars[0])).filter((d) => d > 3);
  assert.deepEqual(jumps, [], `${what}: the car does not jump`);
  assert.deepEqual(bare, [], `${what}: floors in view are drawn`);
  await page.evaluate(() => { window.frames_.length = 0; });
}
const wheel = async (page, by, times) => { await page.mouse.move(700, 600); for (let i = 0; i < times; i++) { await page.mouse.wheel(0, by); await page.waitForTimeout(16); } };
const middle = async (page, sel) => { const b = await page.locator(sel).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };

test('the car rides with the wheel, a trackpad, the keys, the buttons and the list', skip, async (t) => {
  const { page, errors } = await open(t, 100);
  await watch(page);
  await wheel(page, 700, 2);
  await check(page, 'wheel');
  await wheel(page, 23, 30);
  await check(page, 'trackpad');
  for (const key of ['PageDown', 'End', 'Home', 'ArrowDown']) { await page.keyboard.press(key); await page.waitForTimeout(80); await check(page, key); }
  for (const b of ['.tin-down', '.tin-up']) { await page.mouse.click(...await middle(page, `#inside ${b}`)); await page.waitForTimeout(80); await check(page, b); }
  await page.locator('#inside nav [data-floor="0"]').click();
  await page.waitForTimeout(80);
  await check(page, 'list');
  assert.equal(Math.round((await state(page)).floors), 6);
  assert.deepEqual(errors, []);
});

test('a finger on a phone: the car rides, and nothing snaps while it is down', skip, async (t) => {
  const { page, errors } = await open(t, 100, 390);
  await watch(page);
  const cdp = await page.context().newCDPSession(page), b = await page.locator('#inside .tin-scroll').boundingBox(), x = b.x + 60, y = b.y + b.height - 40;
  const touch = (type, at) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: at === null ? [] : [{ x, y: at }] });
  const { pitch } = await state(page), far = Math.min(b.height - 80, pitch * 1.4);
  await touch('touchStart', y);
  for (let i = 1; i <= 20; i++) { await touch('touchMove', y - (far * i) / 20); await page.waitForTimeout(16); }
  await page.waitForTimeout(200);
  const held = await state(page);
  await page.waitForTimeout(600);
  const still = await state(page);
  assert.ok(held.flying && still.flying, 'still riding under the finger');
  assert.equal(still.top, held.top, 'the floors do not move under a still finger');
  assert.ok(Math.abs(still.floors - Math.round(still.floors)) > 0.05, 'held between two floors');
  await touch('touchEnd', null);
  await check(page, 'finger');
  assert.deepEqual(errors, []);
});

test('with less motion the car only ever stands on a floor', skip, async (t) => {
  const { page, errors } = await open(t, 100, 1440, { reducedMotion: 'reduce' });
  await watch(page);
  await wheel(page, 130, 12);
  await page.keyboard.press('PageDown');
  await page.waitForTimeout(300);
  const { frames, pitch } = await state(page);
  assert.equal(frames.some((f) => f.flying), false);
  // where the car is seen, against where the floors are: always the same place in its floor
  const off = frames.flatMap((f) => f.cars.map((c) => (((c - frames[0].cars[0] + f.top - frames[0].top) % pitch) + pitch) % pitch)).filter((d) => d > 2 && d < pitch - 2);
  assert.deepEqual(off, []);
  assert.deepEqual(errors, []);
});

for (const people of [26, 100]) test(`every floor in view is drawn in every frame of a ride, with ${people} people`, skip, async (t) => {
  const { page, errors } = await open(t, people);
  await watch(page);
  await page.keyboard.down('ArrowDown');
  await page.waitForTimeout(1500);
  await page.keyboard.up('ArrowDown');
  await rested(page);
  await page.keyboard.press('Home');
  await rested(page);
  await wheel(page, 1300, 3);
  await rested(page);
  await wheel(page, -5000, 1);
  await rested(page);
  await page.locator('#inside nav [data-floor="0"]').click();
  await rested(page);
  assert.deepEqual((await state(page)).bare, []);
  assert.deepEqual(errors, []);
});
