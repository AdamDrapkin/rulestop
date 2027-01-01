// Which screen gets which page. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
const SCREENS = [ // width, height, a finger, the page it gets
  [768, 1024, true, 'phone'], [810, 1080, true, 'phone'], [984, 1016, true, 'phone'], [1028, 876, true, 'phone'], [360, 780, true, 'phone'], [780, 360, true, 'phone'],
  [1024, 768, true, 'desk'], [1080, 810, true, 'desk'], [1024, 600, true, 'desk'], [1100, 700, true, 'desk'], [1024, 1366, true, 'desk'], [1100, 480, false, 'desk'], [1440, 900, false, 'desk']];
test('tablets on their side and short mouse windows get the desk page; phones, folded or open, and upright tablets the phone page', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(3); session(p); asked(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const wrong = [];
  for (const [width, height, finger, want] of SCREENS) {
    const context = await browser.newContext({ viewport: { width, height }, hasTouch: finger, isMobile: finger }), page = await context.newPage();
    await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
    await page.waitForSelector('#floor svg', { state: 'attached' });
    const got = await page.evaluate(() => { const shown = (s) => getComputedStyle(document.querySelector(s)).display !== 'none', s = document.querySelector('#slab').getBoundingClientRect();
      return shown('.tabs') && !shown('.zoom') ? 'phone' : !shown('.tabs') && shown('.zoom') && s.left > innerWidth / 3 && Math.abs(innerWidth - s.right - 16) < 2 ? 'desk' : 'neither'; });
    if (got !== want) wrong.push(`${width}x${height}${finger ? ' touch' : ''}: ${got}, wanted ${want}`);
    await context.close();
  }
  assert.deepEqual(wrong, []);
});
test('"Needs you": what scrolls under the name bar is not seen through it', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(7); session(p); asked(p); for (let i = 1; i <= 7; i++) run(p, `helper-${i}`);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await (await browser.newContext({ viewport: { width: 320, height: 568 }, hasTouch: true, isMobile: true })).newPage();
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' });
  await page.click('.tabs a[href="#needs"]'); await page.waitForTimeout(500);
  const bar = await page.evaluate(() => { const s = getComputedStyle(document.querySelector('#top')); return [s.backgroundColor, s.backgroundImage]; });
  assert.match(bar[0], /^rgb\(/, `the bar is see-through: ${bar[0]}`); assert.equal(bar[1], 'none');
  if (process.env.OFFICE_SHOTS) await page.screenshot({ path: process.env.OFFICE_SHOTS + '/needs.png' });
});
