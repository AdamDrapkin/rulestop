// The walk in a real page. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, mainLog, end, DOES } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
for (const [width, height] of [[1440, 900], [390, 844]]) test(`a helper that starts and ends is walked, with less motion nothing moves (${width})`, skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(3); session(p); mainLog(p, { last: ['assistant', 'tool_use'] }); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await (await browser.newContext({ viewport: { width, height } })).newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg #walkers', { state: 'attached' });
  await page.waitForTimeout(1500);
  assert.equal(await page.locator('.walker').count(), 0, 'nobody walks on the first look');
  const writes = () => page.evaluate(() => new Promise((done) => { let n = 0; const o = new MutationObserver((m) => { n += m.length; }); o.observe(document.querySelector('#floor svg #world'), { attributes: true, subtree: true, attributeFilter: ['x1', 'x2', 'y2', 'cx', 'cy', 'transform'] }); setTimeout(() => { o.disconnect(); done(n); }, 4000); }));
  assert.ok(await writes() > 0, 'someone at a desk moves');
  run(p, 'helper-2');
  await page.waitForTimeout(2500);
  assert.equal(await page.locator('.walker').count(), 0, 'the lead stays at its desk');
  end(p, 'helper-1');
  await page.waitForSelector('.walker', { state: 'attached', timeout: 8000 });
  const where = () => page.evaluate(() => document.querySelector('.walker')?.getAttribute('transform'));
  const first = await where(); await page.waitForTimeout(600); assert.notEqual(await where(), first, 'it moves');
  assert.equal(await page.evaluate(() => document.querySelector('.agent[data-agent-id=":main"] .ppl').style.display), '', 'the lead is at its desk');
  if (process.env.OFFICE_SHOTS) for (let i = 1; i <= 3; i++) { await page.screenshot({ path: `${process.env.OFFICE_SHOTS}/walk-${width}-${i}.png` }); await page.waitForTimeout(900); }
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.waitForTimeout(200);
  assert.equal(await page.locator('.walker').count(), 0);
  assert.equal(await page.evaluate(() => document.querySelector('.agent[data-agent-id=":main"] .ppl').style.display), '');
  assert.equal(await writes(), 0, 'less motion: the desks are still');
  end(p, 'helper-2'); await page.waitForTimeout(2500);
  assert.equal(await page.locator('.walker').count(), 0, 'less motion: nobody walks');
  assert.deepEqual(errors, []);
});

test('who works in a building walks from its door, and a lead does not walk out for one who starts', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(21, () => DOES[0]); session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  for (let i = 1; i <= 20; i++) run(p, `helper-${i}`);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg .tower', { state: 'attached' });
  await page.waitForTimeout(3000);
  run(p, 'helper-21');
  await page.waitForTimeout(2500);
  assert.equal(await page.locator('.walker').count(), 0, 'nobody walks for one who starts');
  end(p, 'helper-3');
  await page.waitForSelector('.walker', { state: 'attached', timeout: 8000 });
  assert.deepEqual(errors, []);
});
