// Small faults on the phone, each held in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, fail, DOES } from './make.mjs';
import { noWebKit } from './engines.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 };
const safari = { skip: noWebKit, timeout: 110e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, { size = [390, 664], hash = '#floor', engine = 'chromium', welcome = false } = {}) {
  const pw = (await import(lib)).default;
  const b = engine === 'chromium' ? (browser ||= await pw.chromium.launch()) : await pw[engine].launch();
  const p = makeProject(5, (i) => DOES[(i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= 5; i++) run(p, `helper-${i}`);
  fail(p, 'helper-3');
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await b.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: true, isMobile: true }), page = await context.newPage();
  t.after(async () => { await context.close(); if (engine !== 'chromium') await b.close(); });
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/${welcome ? 'welcome' : ''}#k=${keyOf(p.project)}`);
  if (!welcome) {
    await page.waitForSelector('#floor svg', { state: 'attached' });
    await page.evaluate((h) => { location.hash = h; }, hash); await page.waitForTimeout(900);
  }
  return page;
}
const shot = (page, name) => shots && page.screenshot({ path: path.join(shots, `${name}.png`) });
// a real finger on the middle of the mark: what lies on top there gets the tap
async function tap(page, selector) {
  const b = await page.locator(selector).first().boundingBox();
  await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
  await page.waitForTimeout(700);
}
const view = (page) => page.evaluate(() => document.querySelector('#scene').getAttribute('viewBox'));

test('a tap on a room\'s own mark moves in on that room and names it', skip, async (t) => {
  const page = await open(t);
  await shot(page, '1-marks');
  const before = await view(page), room = await page.getAttribute('#tags .tag.rt.mark:not(.off):not(.gone)', 'data-room');
  await tap(page, `#tags .tag.rt.mark[data-room="${room}"]`);
  await shot(page, '1-room-tapped');
  assert.notEqual(await view(page), before, 'the floor moved in');
  assert.equal(await page.locator(`#scene .plate.sel`).getAttribute('data-plate'), room);
});
test('a tap on the centre Needs you mark opens what waits', skip, async (t) => {
  const page = await open(t);
  await tap(page, '#tags .tag.at');
  await shot(page, '1-needs-tapped');
  assert.match(await page.textContent('#pop'), /Needs you/);
  assert.equal(await page.isVisible('#pop'), true);
});

for (const [width, height] of [[390, 664], [320, 568], [780, 360]]) {
  test(`at ${width}x${height} no open card on the floor covers a bottom tab`, skip, async (t) => {
    const page = await open(t, { size: [width, height] });
    // the tabs that a tap in their middle does not reach
    const covered = () => page.evaluate(() => [...document.querySelectorAll('.tabs a')].filter((a) => { const r = a.getBoundingClientRect(); return !a.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)); }).map((a) => a.textContent.trim()));
    for (const [name, sel] of [['person', '#tags .tag.sg:not(.sg-group)'], ['list', '#tags .tag.at'], ['desk', '#scene .alfred']]) {
      await page.evaluate((s) => document.querySelector(s).dispatchEvent(new MouseEvent('click', { bubbles: true })), sel);
      await page.waitForTimeout(700);
      assert.equal(await page.isVisible('#pop'), true, name);
      await shot(page, `2-card-${name}-${width}x${height}`);
      assert.deepEqual(await covered(), [], name);
      await page.click('#pop .x'); await page.waitForTimeout(700);
    }
    // a tab pressed over an open card closes it
    await page.evaluate(() => document.querySelector('#tags .tag.at').dispatchEvent(new MouseEvent('click', { bubbles: true })));
    await page.click('.tabs a >> nth=0'); await page.waitForTimeout(500);
    assert.equal(await page.isVisible('#pop'), false);
  });
}

// Safari draws its own list and pays no heed to min-height or padding on it. Where there is no WebKit, Chromium stands in
// with those two taken away, so that the height the office sets is still held. That is not Safari's engine.
async function lists(t, engine) {
    const page = await open(t, { engine, welcome: true });
    await page.waitForSelector('[data-a=next]'); await page.click('[data-a=next]');
    await page.click('[data-a=files]'); await page.click('[data-a=yes]'); await page.click('[data-a=skipwork]'); await page.click('[data-a=skipsee]'); await page.waitForSelector('[data-a=open]');
    await page.click('[data-a=open]'); await page.waitForSelector('summary[data-fold=looks]');
    // the welcome keeps its choices folded away: every fold of the card is pressed open
    for (const line of await page.$$('#card details:not([open]) > summary')) if (await line.isVisible() && !(await line.getAttribute('data-k') === 'hand')) await line.click();
    await page.waitForSelector('#who');
    await page.click('summary[data-k=hand]'); await page.waitForTimeout(500);
    // put in by script: the page's own rules forbid an added style sheet
    if (engine === 'chromium') await page.$$eval('#card select', (l) => l.forEach((s) => { s.style.setProperty('min-height', '0', 'important'); s.style.setProperty('padding', '0', 'important'); }));
    const got = await page.$$eval('#card select', (l) => l.map((s) => ({ id: s.id, h: s.getBoundingClientRect().height })));
    if (shots) await page.locator('#card').screenshot({ path: path.join(shots, `3-lists-${engine}.png`) });
    // the office page's strip under the name bar is not drawn over the welcome
    assert.equal(await page.evaluate(() => getComputedStyle(document.body, '::before').content), 'none');
    assert.ok(got.length >= 3, JSON.stringify(got));
    assert.deepEqual(got.filter((s) => s.h < 24), []);
  }
test("the welcome's drop-down lists are at least 24 px tall in Safari's engine", safari, (t) => lists(t, 'webkit'));
test("the welcome's drop-down lists are at least 24 px tall in chromium, without the min-height and padding Safari ignores", skip, (t) => lists(t, 'chromium'));

async function bars(t, engine) {
    const page = await open(t, { engine, hash: '#needs' });
    await page.evaluate(() => scrollBy(0, 130)); await page.waitForTimeout(500);
    await shot(page, `4-bars-${engine}`);
    const bar = await page.$eval('.tabs', (e) => getComputedStyle(e).backgroundColor);
    assert.match(bar, /^rgb\(|, 1\)$/, `the bar is see-through: ${bar}`);
    const past = await page.evaluate(() => [30, 100, 195, 290, 360].flatMap((x) => [2, 6, 10].map((y) => document.elementFromPoint(x, y)?.closest('.scroll,#floor,#tags') ? `${x},${y}` : '')).filter(Boolean));
    assert.deepEqual(past, []);
}
test('nothing shows through the bottom bar or above the name bar (chromium)', skip, (t) => bars(t, 'chromium'));
test('nothing shows through the bottom bar or above the name bar (webkit)', safari, (t) => bars(t, 'webkit'));
