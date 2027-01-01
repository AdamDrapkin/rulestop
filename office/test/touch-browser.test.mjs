// Real touches on the phone floor: two fingers zoom wherever they start, a tap on a sign still opens, the floor cannot be lost.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, DOES, fail } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 100e3 };
let browser;
test.after(() => browser?.close());
async function open(t) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(9, (i) => DOES[(i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= 9; i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  fail(p, 'helper-3');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 390, height: 664 }, hasTouch: true, isMobile: true }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' });
  await page.click('.tabs a[href="#floor"]'); await page.waitForTimeout(800);
  const cdp = await context.newCDPSession(page);
  // each step is where the fingers are; the first puts them down, the end lifts them
  const touch = async (...steps) => {
    for (const [i, fingers] of steps.entries()) { await cdp.send('Input.dispatchTouchEvent', { type: i ? 'touchMove' : 'touchStart', touchPoints: fingers.map(([x, y], id) => ({ x, y, id })) }); await page.waitForTimeout(40); }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await page.waitForTimeout(250);
  };
  const view = async () => (await page.getAttribute('#scene', 'viewBox')).split(' ').map(Number);
  const sign = () => page.evaluate(() => { const r = [...document.querySelectorAll('#tags .tag.sg:not(.gone):not(.off)')][0].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
  return { page, touch, view, sign };
}
test('two fingers zoom when one of them starts on a sign', skip, async (t) => {
  const { touch, view, sign } = await open(t);
  const [x, y] = await sign(), before = await view(), x2 = x > 195 ? x - 60 : x + 60, way = x2 > x ? 1 : -1;
  await touch([[x, y], [x2, y + 60]], [[x - 20 * way, y - 20], [x2 + 30 * way, y + 90]], [[x - 45 * way, y - 45], [x2 + 70 * way, y + 130]]);
  assert.ok((await view())[2] < before[2] * .7, `${before[2]} to ${(await view())[2]}`);
});
test('a tap on a sign still opens its card', skip, async (t) => {
  const { page, touch, sign } = await open(t);
  await touch([await sign()]);
  await page.waitForSelector('#pop:not([hidden]) [role=dialog]');
});
test('the floor cannot be dragged off the screen, and a tap on Floor shows all of it again', skip, async (t) => {
  const { page, touch, view } = await open(t);
  const whole = await view();
  const seen = () => page.evaluate(() => { const rooms = [...document.querySelectorAll('#scene .plate .selring')].map((e) => e.getBoundingClientRect()); return rooms.filter((r) => r.right > 0 && r.left < innerWidth && r.bottom > 60 && r.top < innerHeight - 140).length; });
  for (const [dx, dy] of [[1, 1], [-1, -1], [1, -1], [-1, 1]]) {
    for (let i = 0; i < 4; i++) { const at = (k) => [[195 - dx * 150 + dx * k, 320 - dy * 200 + dy * k * 1.3]]; await touch(at(0), at(80), at(160), at(300)); }
    assert.ok(await seen() > 0, `lost after dragging ${dx},${dy}: ${await view()}`);
  }
  await page.click('.tabs a[href="#floor"]'); await page.waitForTimeout(300);
  assert.deepEqual(await view(), whole);
});
