// The overview says what the agents did today, seen without scrolling. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, mainLog, session, run, end, fail, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

function shop(cards) {
  const p = makeProject(3), day = new Date().toLocaleDateString('en-CA');
  session(p); mainLog(p);
  for (const [i, title] of ['count the stock', 'write the menu', 'ring the maker', 'sweep the floor'].entries()) {
    run(p, `helper-${(i % 3) + 1}`, { id: `j${i}`, title }); end(p, `j${i}`);
  }
  run(p, 'menu-writer', { title: 'print the labels' }); fail(p, 'menu-writer');
  put(path.join(p.project, 'tickets/01-a.md'), `Status: resolved\nOwner: helper-1\nFinished: ${day}\n\n## Goal\nOrder the compost\n`);
  put(path.join(p.project, 'tickets/02-b.md'), 'Status: blocked\nOwner: helper-2\nWaiting for: person\n\n## Goal\nPick the colour\n');
  for (let i = 1; i <= cards; i++) addEntry(p.project, addPart(p.project, `Card ${i}`, 'figure').id, { text: `$${i}00` });
  return p;
}

for (const width of [1440, 390]) for (const cards of [1, 12]) test(`what the agents did today is on the first screen at ${width} with ${cards} card(s)`, skip, async (t) => {
  const p = shop(cards), height = width === 390 ? 844 : 900;
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible', { hasText: /^Dashboard$/ }).first().click();
  await page.waitForSelector('.rec-card');
  await page.waitForSelector('[data-work="needs"]');
  if (shots) await page.screenshot({ path: path.join(shots, `today-${width}-${cards}.png`) });
  const card = page.locator('.rec-today');
  assert.equal(await card.count(), 1);
  assert.equal(await card.locator('h3').textContent(), 'What your agents did today');
  assert.match(await card.textContent(), /1 ticket and 4 agent jobs finished, .*stuck or failed\./);
  assert.ok(await card.locator('li').count() <= 3, 'a few lines, not all');
  const box = await card.boundingBox();
  assert.ok(box.y >= 0 && box.y + box.height <= height, `ends at ${Math.round(box.y + box.height)} of ${height}`);
  assert.equal(await page.evaluate(() => document.querySelector('.rec-body').scrollTop), 0);
  await card.getByRole('button', { name: 'See all that finished today' }).click();
  await page.waitForSelector('.rec-part[data-show="finished"]');
  assert.deepEqual(errors, []);
});
