// Riding the lift inside a building, in a real page: hold an arrow, pull the car with mouse or finger, the slider a
// screen reader reads, less motion, and a phone that must not scroll. Every agent is made up.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';
import { reset } from '../src/towers.mjs';
import { setOwner, LISTS } from '../src/looks.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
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
  await page.evaluate(() => document.querySelector('#welcome, .welcome')?.remove());
  await page.evaluate(() => { const b = document.querySelector('#toFloor'); if (b && b.offsetParent) b.click(); });
  await page.waitForTimeout(600);
  await page.evaluate(() => document.querySelector('#scene .tower').dispatchEvent(new MouseEvent('click', { bubbles: true })));
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  await page.keyboard.press('End');
  await floorIs(page, 1);
  return { page, errors, project: p };
}
const slider = '#inside [role=slider]';
const value = (page) => page.locator(slider).getAttribute('aria-valuenow').then(Number);
// standing on a floor: the list marks it, the slider says it, and the floor stands whole at the top
const floorIs = (page, f) => page.waitForFunction((f) => {
  const s = document.querySelector('#inside [role=slider]'), slot = document.querySelector(`#inside .floorplate[data-floor="${f}"]`)?.closest('.tin-slot');
  return s && +s.getAttribute('aria-valuenow') === f && !document.querySelector('#inside.flying') && slot && Math.abs(slot.getBoundingClientRect().top - document.querySelector('#inside .tin-scroll').getBoundingClientRect().top) < 2
    && +document.querySelector('#inside nav [aria-current=true]').dataset.floor === f - 1;
}, f);
const landed = async (page) => { await page.waitForFunction(() => !document.querySelector('#inside.flying')); await page.waitForTimeout(150); await floorIs(page, await value(page)); return value(page); };
// every value the slider passes through
const watch = (page) => page.evaluate(() => { window.seen = []; window.tops = new Set(); const look = () => { const s = document.querySelector('#inside [role=slider]'); if (s) { const v = +s.getAttribute('aria-valuenow'); if (window.seen.at(-1) !== v) window.seen.push(v); window.tops.add(document.querySelector('#inside .tin-scroll').scrollTop); } requestAnimationFrame(look); }; look(); });
const seen = (page) => page.evaluate(() => ({ seen: window.seen, tops: window.tops.size }));
const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
const middle = async (page, sel) => { const b = await page.locator(sel).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };

test('the car is a slider whose value is the floor', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  const a = await page.locator(slider).evaluate((s) => [s.tabIndex, s.getAttribute('aria-valuemin'), s.getAttribute('aria-valuemax'), s.getAttribute('aria-valuetext'), s.getAttribute('aria-orientation'), s.getAttribute('aria-label')]);
  assert.deepEqual(a, [0, '1', '8', 'Floor 1 of 8', 'vertical', 'Lift']);
  await page.locator(slider).focus();
  await page.keyboard.press('ArrowUp');
  await floorIs(page, 2);
  assert.deepEqual(errors, []);
});

test('holding the up arrow rides without stopping, letting go lands on a floor; down the same', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  await watch(page);
  await page.keyboard.down('ArrowUp');
  await page.waitForFunction(() => +document.querySelector('#inside [role=slider]').getAttribute('aria-valuenow') >= 4);
  await shot(page, 'ride-1440');
  await page.keyboard.up('ArrowUp');
  const up = await landed(page);
  assert.ok(up >= 4 && up <= 6, `landed on ${up}`);
  const rode = await seen(page);
  assert.ok(rode.tops > 20, `${rode.tops} places on the way`);
  await page.keyboard.down('ArrowDown');
  await page.waitForFunction(() => +document.querySelector('#inside [role=slider]').getAttribute('aria-valuenow') === 1);
  await page.keyboard.up('ArrowDown');
  assert.equal(await landed(page), 1);
  assert.deepEqual(errors, []);
});

test('the arrow buttons ride while held', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  await page.mouse.move(...await middle(page, '#inside .tin-up'));
  await page.mouse.down();
  await page.waitForFunction(() => +document.querySelector('#inside [role=slider]').getAttribute('aria-valuenow') >= 3);
  await page.mouse.up();
  assert.ok(await landed(page) >= 3);
  const before = await value(page);
  await page.locator('#inside .tin-down').click(); // a short press is one floor
  await floorIs(page, before - 1);
  assert.deepEqual(errors, []);
});

test('the car is pulled up with the mouse and lands on a floor', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  const [x, y] = await middle(page, slider);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x, y - 400, { steps: 25 });
  assert.equal(await page.evaluate(() => document.querySelector('#inside').classList.contains('flying')), true);
  assert.ok(await value(page) >= 3);
  await page.mouse.up();
  const at = await landed(page);
  assert.ok(at >= 3, `landed on ${at}`);
  assert.deepEqual(errors, []);
});

test('on a phone a finger pulls the car and neither the page nor the floors scroll by themselves', skip, async (t) => {
  const { page, errors } = await open(t, 113, 390);
  const [x, y] = await middle(page, slider), cdp = await page.context().newCDPSession(page);
  const touch = (type, at) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: at === null ? [] : [{ x, y: at }] });
  await touch('touchStart', y);
  for (let i = 1; i <= 15; i++) await touch('touchMove', y - i * 20);
  await shot(page, 'ride-390');
  await touch('touchEnd', null);
  const at = await landed(page);
  assert.ok(at >= 2 && at <= 4, `landed on ${at}`);
  assert.equal(await page.evaluate(() => scrollY + document.documentElement.scrollTop + scrollX), 0);
  assert.deepEqual(await page.evaluate(() => ['[role=slider]', '.tin-up', '.tin-down'].map((s) => getComputedStyle(document.querySelector(`#inside ${s}`)).touchAction)), ['none', 'none', 'none']);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.deepEqual(errors, []);
});

test('with less motion it jumps from floor to floor', skip, async (t) => {
  const { page, errors } = await open(t, 113, 1440, { reducedMotion: 'reduce' });
  await watch(page);
  await page.keyboard.down('ArrowUp');
  await page.waitForFunction(() => +document.querySelector('#inside [role=slider]').getAttribute('aria-valuenow') >= 4);
  await page.keyboard.up('ArrowUp');
  const at = await landed(page), rode = await seen(page);
  assert.equal(rode.tops, at, `${rode.tops} places for ${at} floors`); // nowhere between two floors
  assert.deepEqual(errors, []);
});

test('the floor list and scrolling still work after a ride', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  await page.locator('#inside nav [data-floor="5"]').click();
  await floorIs(page, 6);
  await page.mouse.move(700, 600);
  await page.mouse.wheel(0, 5000);
  await page.waitForFunction(() => +document.querySelector('#inside [role=slider]').getAttribute('aria-valuenow') === 1);
  assert.deepEqual(errors, []);
});

test('the one in the car is the owner, as chosen: plain until then, and changed with the choice', skip, async (t) => {
  const { page, errors, project } = await open(t, 40);
  const drawn = () => page.evaluate(() => [...document.querySelectorAll('#inside .car-here .car .owner')].map((o) => o.innerHTML));
  const plain = await drawn();
  assert.equal(plain.length, 1, 'one figure in the car at the floor in view');
  assert.ok(plain[0].includes('#8f8b84'), 'the plain figure');
  assert.equal(setOwner(path.join(project.project, '.office'), { body: 'woman', skin: LISTS.skin[1], style: LISTS.style[0], hair: LISTS.hair[2], cloth: LISTS.cloth[0], shirt: LISTS.shirt[3] }), true);
  await page.waitForFunction((c) => document.querySelector('#inside .car-here .car .owner')?.innerHTML.includes(c), LISTS.shirt[3]);
  await page.keyboard.down('ArrowUp');
  await page.waitForFunction(() => document.querySelector('#inside.flying'));
  assert.equal(await page.evaluate((c) => document.querySelector('#inside .tin-car .owner').innerHTML.includes(c) && getComputedStyle(document.querySelector('#inside .tin-car svg')).display !== 'none', LISTS.shirt[3]), true, 'the owner rides');
  await shot(page, 'ride-owner-1440');
  await page.keyboard.up('ArrowUp');
  await landed(page);
  assert.deepEqual(errors, []);
});

test('the owner’s head is seen: nothing solid is drawn over it, standing or riding', skip, async (t) => {
  const { page, errors } = await open(t, 40);
  // what is painted after the head, over its middle, and lets little through
  const over = (root) => page.evaluate((root) => {
    const svg = document.querySelector(root).closest('svg') || document.querySelector(`${root} svg`), head = svg.querySelector('.owner .head'), b = head.getBoundingClientRect();
    return [[0.5, 0.3], [0.5, 0.55]].flatMap(([fx, fy]) => [...svg.querySelectorAll('polygon')].filter((p) => {
      if (!(head.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) || getComputedStyle(p).fill === 'transparent' || !p.getScreenCTM()) return false;
      const at = svg.createSVGPoint(); at.x = b.x + b.width * fx; at.y = b.y + b.height * fy;
      return p.checkVisibility() && p.isPointInFill(at.matrixTransform(p.getScreenCTM().inverse())) && +(p.getAttribute('fill-opacity') ?? 1) > 0.4;
    }).map((p) => p.getAttribute('fill')));
  }, root);
  assert.deepEqual(await over('#inside .car-here .floorplate'), []);
  await page.keyboard.down('ArrowUp');
  await page.waitForFunction(() => document.querySelector('#inside.flying'));
  assert.deepEqual(await over('#inside .tin-car'), []);
  await page.keyboard.up('ArrowUp');
  assert.deepEqual(errors, []);
});

test('the arrow buttons are the same glass as Back', skip, async (t) => {
  const { page } = await open(t, 40);
  const glass = (s) => page.locator(s).evaluate((e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderTopColor]);
  for (const s of ['#inside .tin-up', '#inside .tin-down']) assert.deepEqual(await glass(s), await glass('#inside .tin-back'));
});
