// A refresh of the page leaves every number plate on the floor as it was drawn.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, mainLog, session, asked } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
let browser;
test.after(() => browser?.close());

test('the number plates on the floor are not written over by a refresh', skip, async (t) => {
  const p = makeProject(3); session(p); mainLog(p); run(p, 'helper-1');
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage();
  page.setDefaultTimeout(20000);
  t.after(() => context.close());
  let reads = 0; page.on('requestfinished', (r) => { if (r.url().endsWith('/state.json')) reads++; });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor .badge', { state: 'attached' });
  const drawn = () => page.$$eval('#floor .badge', (l) => l.map((b) => b.innerHTML));
  const before = await drawn();
  assert.ok(before.length && before.every((x) => x.includes('<path')));
  for (const was = reads; reads < was + 2;) await page.waitForTimeout(300);
  assert.deepEqual(await drawn(), before);
});

for (const width of [390, 1440]) test(`the "Needs you" tab holds how many wait, and no plate on the floor does, at ${width}`, skip, async (t) => {
  const p = makeProject(3); session(p); mainLog(p); run(p, 'helper-1');
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: 844 }, reducedMotion: 'reduce' }), page = await context.newPage();
  page.setDefaultTimeout(8000);
  t.after(() => context.close());
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor .badge', { state: 'attached' });
  const tab = () => page.$eval('.tabs b.badge', (b) => ({ says: b.textContent, hidden: b.hidden, seen: !!b.getClientRects().length }));
  const plates = () => page.$$eval('#floor .badge', (l) => l.map((b) => b.innerHTML));
  const before = await plates();
  assert.deepEqual(await tab(), { says: '0', hidden: true, seen: false });
  asked(p);
  await page.waitForFunction(() => document.querySelector('.tabs b.badge').textContent === '1');
  assert.deepEqual(await tab(), { says: '1', hidden: false, seen: width === 390 });
  assert.ok((await plates()).every((x) => x.includes('<path')), 'a plate was written over');
  assert.equal((await plates()).length, before.length);
});
