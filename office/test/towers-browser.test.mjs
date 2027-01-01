// A big office in a real page: a building on the floor, opened, walked through by list and keys, a person's card,
// Back; on a computer and on a phone 390 wide. Every agent is made up.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';
import { reset } from '../src/towers.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

let project;
async function open(t, people, width = 1440, more = {}, before = null, start = people) {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset(); // one test's building is not the next one's growth
  const p = project = makeProject(start, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1'); run(p, `helper-${start}`);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600, ...more }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  if (before) await before(p, page);
  await page.goto(`${origin}/#k=${computerKey(p.project)}`);
  await page.waitForSelector(start > 16 ? '#scene .tower' : '#scene .plate', { state: 'attached' });
  return { page, errors };
}
const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
const inside = (page) => page.evaluate(() => document.querySelector('#inside')?.hidden === false);
// a real click or tap, on the building itself
const enter = async (page) => {
  if (page.viewportSize().width < 600) { await page.locator('#toFloor').click(); await page.waitForTimeout(1200); }
  const box = await page.locator('#scene .tower .storey').first().boundingBox(), at = [box.x + box.width / 2, box.y + box.height / 2];
  await (page.viewportSize().width < 600 ? page.touchscreen.tap(...at) : page.mouse.click(...at));
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
};

for (const width of [1440, 390]) {
  test(`a building opens, is walked through, shows a card and closes, ${width} wide`, skip, async (t) => {
    const { page, errors } = await open(t, 40, width);
    assert.equal(await page.locator('#scene .tower').first().getAttribute('data-floors'), '3');
    await shot(page, `outside-40-${width}`);
    if (width < 600) {
      await page.locator('#toFloor').click();
      await page.locator('.chips [data-enter]').click();
      await page.waitForSelector('#inside:not([hidden]) .floorplate');
      await page.locator('#inside .tin-back').click();
      await page.evaluate(() => { location.hash = ''; });
      await page.waitForTimeout(600);
    }
    await enter(page);
    assert.equal(await page.locator('#inside nav button').count(), 3);
    await shot(page, `inside-40-${width}`);
    const [first, box] = await page.evaluate(() => [document.querySelector('#inside .tin-slot').getBoundingClientRect(), document.querySelector('#inside .tin-scroll').getBoundingClientRect()].map((r) => ({ top: r.top, left: r.left, right: r.right })));
    assert.ok(Math.abs(first.top - box.top) < 2 && first.left >= box.left - 1 && first.right <= box.right + 1, 'the highest floor stands at the top, whole');
    await page.keyboard.press('End');
    await page.waitForFunction(() => document.querySelector('#inside nav [aria-current=true]')?.dataset.floor === '0');
    await page.keyboard.press('PageUp');
    await page.waitForFunction(() => document.querySelector('#inside nav [aria-current=true]')?.dataset.floor === '1');
    await page.locator('#inside [data-floor="2"]').first().click();
    await page.waitForSelector('#inside .floorplate[data-floor="3"] .agent');
    await page.locator('#inside .floorplate[data-floor="3"] .agent').first().dispatchEvent('click');
    await page.waitForSelector('#pop:not([hidden]) h3');
    assert.match(await page.locator('#pop h3').textContent(), /helper/i);
    await shot(page, `card-${width}`);
    await page.keyboard.press('Escape');
    assert.equal(await inside(page), true, 'the first Escape closes only the card');
    await page.keyboard.press('Escape');
    assert.equal(await inside(page), false);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'nothing wider than the screen');
    assert.deepEqual(errors, []);
  });
}

test('with 150 people only the floors on the screen are drawn, and the keys reach the lowest', skip, async (t) => {
  const { page, errors } = await open(t, 150);
  await shot(page, 'outside-150-1440');
  await enter(page);
  assert.equal(await page.locator('#inside nav button').count(), 10);
  assert.ok(await page.locator('#inside .floorplate').count() <= 5);
  await page.keyboard.press('End');
  await page.waitForSelector('#inside .floorplate[data-floor="1"]');
  assert.ok(await page.locator('#inside .floorplate').count() <= 5);
  await shot(page, 'inside-150-1440');
  await page.locator('#inside .tin-back').click();
  assert.equal(await inside(page), false);
  assert.deepEqual(errors, []);
});

test('a second floor over a room that was full is told once, and its sign can be read', skip, async (t) => {
  const { page, errors } = await open(t, 16, 1440, {}, (p, page) => page.addInitScript(() => { window.grown = []; document.addEventListener('office:grew', (e) => window.grown.push(e.detail.floors)); }), 16);
  put(path.join(project.project, '.claude/agents', 'late-1.md'), '---\nname: late-1\ndescription: Builds the features\ntools: Read\n---\nLate.\n');
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  await page.waitForTimeout(3500);
  assert.deepEqual(await page.evaluate(() => window.grown), [2]);
  const high = await page.locator('#tags .tag.tw').first().boundingBox();
  assert.ok(high.height >= 22, `the sign is ${high.height} high on the screen`);
  assert.deepEqual(errors, []);
});

test('with less motion asked, the new floor is simply there', skip, async (t) => {
  const { page } = await open(t, 16, 1440, { reducedMotion: 'reduce' }, null, 16);
  put(path.join(project.project, '.claude/agents', 'late-1.md'), '---\nname: late-1\ndescription: Builds the features\ntools: Read\n---\nLate.\n');
  await page.waitForSelector('#scene .tower-drop', { state: 'attached' });
  assert.deepEqual(await page.locator('#scene .tower-drop').first().evaluate((e) => getComputedStyle(e).animationName), 'none');
});

test('Enter opens a building, and the lift of a tower moves when someone comes', skip, async (t) => {
  const { page, errors } = await open(t, 100);
  await page.locator('#scene .tower').first().focus();
  await page.keyboard.press('Enter');
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  await page.keyboard.press('Escape');
  put(path.join(project.project, '.claude/agents', 'late-1.md'), '---\nname: late-1\ndescription: Builds the features\ntools: Read\n---\nLate.\n');
  await page.waitForFunction(() => [...document.querySelectorAll('#scene .tower .car')].some((c) => !/ 0\)$|^$/.test(c.getAttribute('transform') || '')), null, { polling: 50, timeout: 30000 });
  assert.deepEqual(errors, []);
});

// what lies over the top of a head must not be the floor or the roof above it (the lift may pass in front)
for (const n of [40, 100]) test(`no head is cut by the floor above, with ${n} people`, skip, async (t) => {
  const { page } = await open(t, n);
  const cut = await page.evaluate(() => {
    const slabs = [...document.querySelectorAll('#scene .tower .slab polygon')];
    const svg = document.querySelector('#scene'), inSlab = (x, y) => slabs.some((s) => { const p = svg.createSVGPoint(); p.x = x; p.y = y; return s.isPointInFill(p.matrixTransform(s.getScreenCTM().inverse())); });
    const heads = [...document.querySelectorAll('#scene .tower .storey .hd')];
    return { heads: heads.length, cut: heads.filter((h) => { const r = h.getBoundingClientRect(); return inSlab(r.x + r.width / 2, r.y + r.height * 0.08); }).length };
  });
  assert.ok(cut.heads > 10, `${cut.heads} heads seen`);
  assert.equal(cut.cut, 0, `${cut.cut} of ${cut.heads} heads are cut`);
});

const hire = () => put(path.join(project.project, '.claude/agents', 'late-1.md'), '---\nname: late-1\ndescription: Builds the features\ntools: Read\n---\nLate.\n');
const carpet = (page) => page.locator('#inside .floorplate[data-floor="2"] .rug').getAttribute('points');
for (const calm of [false, true]) test(`the carpet ${calm ? 'is simply there with less motion' : 'grows smoothly when someone sits down'}`, skip, async (t) => {
  const { page, errors } = await open(t, 18, 1440, calm ? { reducedMotion: 'reduce' } : {});
  await enter(page);
  await page.evaluate(() => {
    window.seen = new Set();
    const look = () => { const r = document.querySelector('#inside .floorplate[data-floor="2"] .rug'); if (r) window.seen.add(r.getAttribute('points')); requestAnimationFrame(look); };
    look();
  });
  const before = await carpet(page);
  hire();
  await page.waitForFunction(() => document.querySelectorAll('#inside .floorplate[data-floor="2"] .agent').length === 3);
  await page.waitForTimeout(1200);
  assert.notEqual(await carpet(page), before);
  const steps = await page.evaluate(() => window.seen.size);
  if (calm) assert.equal(steps, 2, `${steps} sizes seen`); else assert.ok(steps > 5, `${steps} sizes seen`);
  assert.deepEqual(errors, []);
});

test('the lift car stands at one floor, the one in view, and comes along', skip, async (t) => {
  const { page, errors } = await open(t, 113);
  await enter(page);
  const cars = () => page.evaluate(() => [...document.querySelectorAll('#inside .tin-slot')].filter((s) => getComputedStyle(s.querySelector('.car')).display !== 'none').map((s) => s.querySelector('.floorplate').dataset.floor));
  assert.deepEqual(await cars(), ['8']);
  await page.keyboard.press('End');
  await page.waitForSelector('#inside .tin-slot.car-here .floorplate[data-floor="1"]');
  assert.deepEqual(await cars(), ['1']);
  assert.equal(await page.locator('#inside .step').count(), 0);
  assert.deepEqual(errors, []);
});

test('someone new comes by the lift: the doors are shut while it travels, then they step out', skip, async (t) => {
  const { page, errors } = await open(t, 18);
  await enter(page);
  await page.evaluate(() => {
    window.told = new Set();
    const look = () => { const s = document.querySelector('#inside .car-here'); if (s) { if (s.classList.contains('riding')) window.told.add('rode'); if (s.querySelector('.rider').style.display === 'inline') window.told.add(window.told.has('rode') ? 'stepped out after the ride' : 'stepped out'); } requestAnimationFrame(look); };
    look();
  });
  hire();
  await page.waitForFunction(() => window.told.has('stepped out after the ride'), null, { timeout: 8000 });
  await page.waitForFunction(() => !document.querySelector('#inside .rider[style*="inline"]'));
  assert.deepEqual(errors, []);
});
