// A name stands beside one number everywhere, and words about "these cards" stand with the cards they mean.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, mainLog, session, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
let browser;
test.after(() => browser?.close());
async function open(t, width) {
  const p = makeProject(3); session(p); mainLog(p);
  run(p, 'helper-1', { title: 'count the stock' }); run(p, 'helper-2', { title: 'ring the supplier', ageSec: 1500 });
  const ticket = (n, head) => put(`${p.project}/tickets/0${n}-t.md`, `# Job ${n}\n${head}\n`);
  for (let n = 1; n <= 5; n++) ticket(n, 'Status: claimed\nOwner: helper-3');
  ticket(6, 'Status: stuck\nOwner: helper-3\nReason: no ink');
  ticket(7, `Status: resolved\nOwner: helper-3\nFinished: ${new Date().toLocaleDateString('en-CA')}`);
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage();
  page.setDefaultTimeout(8000);
  t.after(() => context.close());
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#slab [data-p="w-doing"]');
  return page;
}
const tab = async (page, id) => (await page.locator(`.rec-nav [data-view="${id}"]`).textContent()).trim();

for (const width of [1440, 390]) test(`one name, one number, at ${width}`, skip, async (t) => {
  const page = await open(t, width), head = (k) => page.locator(`#slab [data-p="${k}"] h2`).textContent();
  assert.equal(await head('w-doing'), 'Tickets in progress');
  assert.equal(await head('w-finished'), 'Tickets finished');
  assert.equal(await head('plan'), 'Tickets planned / in progress');
  assert.match(await page.locator('#strip').textContent(), /agent jobs? finished/);
  const stuck = await page.locator('#slab [data-p="w-stuck"] .big').textContent();
  await page.click('#slab [data-p="w-doing"] [data-records]');
  await page.waitForSelector('.rec-part li');
  assert.equal(await page.locator('.rec-part h3').textContent(), 'Tickets running');
  assert.equal(await page.locator('.rec-part .rec-fig').textContent(), '5');
  assert.equal(await page.locator('.rec-part li').count(), 5);
  assert.match(await tab(page, 'running'), /^Running\s*\d+$/);
  assert.equal(await tab(page, 'stuck'), 'Stuck' + stuck);
  assert.equal(await tab(page, 'finished'), 'Finished1 today');
});
for (const width of [1440, 390]) test(`"these cards" stands with the cards that fill themselves, at ${width}`, skip, async (t) => {
  const page = await open(t, width);
  await page.locator('[data-records]:visible', { hasText: /^Dashboard$/ }).first().click();
  await page.waitForSelector('.rec-start');
  assert.deepEqual(await page.evaluate(() => { const s = document.querySelector('.rec-start'); return [s.previousElementSibling?.textContent, s.nextElementSibling?.className]; }), ['From your records', 'work-grid']);
});
