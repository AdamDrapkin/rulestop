// Adding to a card in one step, changing and taking out with one undo; only with the office's key, only from its page.
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, list, folder } from '../src/records.mjs';
import { makeProject, mainLog } from './make.mjs';

const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); });
  r.on('error', no); r.end(body);
});
async function office(t, p) {
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const own = `http://127.0.0.1:${port}`, good = { 'x-office-key': keyOf(p.project), origin: own, 'content-type': 'application/json' };
  const post = async (b, headers = good) => { const r = await ask(port, '/records', { method: 'POST', headers, body: JSON.stringify(b) }); return { code: r.code, text: r.text, ...(r.code === 200 ? JSON.parse(r.text) : {}) }; };
  return { own, key: keyOf(p.project), port, good, post };
}

test('add, change, take out and one undo, with the key', async (t) => {
  const p = makeProject(0); mainLog(p);
  const o = await office(t, p);
  let r = await o.post({ a: 'card', name: 'Jobs', kind: 'states' });
  assert.equal(r.code, 200); let part = r.parts[0].id;
  for (const bad of [{ ...o.good, 'x-office-key': 'no' }, { ...o.good, origin: 'http://evil.example' }, { ...o.good, 'content-type': 'text/plain' }]) assert.equal((await o.post({ a: 'add', part, text: 'x' }, bad)).code, 403);
  r = await o.post({ a: 'add', part, text: 'Miller sink', by: 'agent' });
  const id = r.parts[0].entries[0].id;
  assert.equal(r.parts[0].entries[0].by, undefined, 'the page cannot mark a line as the agent\'s');
  r = await o.post({ a: 'change', part, entry: id, state: 'done' }); assert.equal(r.parts[0].figure, '0'); assert.equal(r.canUndo, true);
  r = await o.post({ a: 'undo' }); assert.equal(r.parts[0].entries[0].state, 'open'); assert.equal(r.canUndo, false);
  assert.equal((await o.post({ a: 'undo' })).code, 400);
  r = await o.post({ a: 'out', part, entry: id }); assert.equal(r.parts[0].entries.length, 0); assert.equal(r.parts[0].figure, null);
  r = await o.post({ a: 'undo' }); assert.equal(r.parts[0].entries[0].text, 'Miller sink');
  // taken out is kept in the card's file and can be put back, also by an office started afresh
  r = await o.post({ a: 'out', part, entry: id });
  assert.deepEqual(r.removed.lines.map((l) => l.text), ['Miller sink']);
  r = await (await office(t, p)).post({ a: 'back', part, entry: id }); assert.equal(r.parts[0].entries[0].text, 'Miller sink'); assert.equal(r.removed.lines.length, 0);
  r = await o.post({ a: 'drop', part }); assert.equal(r.parts.length, 0); assert.deepEqual(r.wrong, []);
  assert.ok(fs.existsSync(path.join(folder(p.project), 'removed', part + '.json')), 'the file is moved, not deleted');
  assert.equal((await o.post({ a: 'undo' })).parts.length, 1);
  await o.post({ a: 'drop', part });
  const later = await office(t, p);
  r = await later.post({ a: 'card', name: 'Jobs', kind: 'list' }); assert.deepEqual(r.removed.cards, [{ id: part, name: 'Jobs', lines: 1 }]);
  r = await later.post({ a: 'restore', part }); assert.equal(r.parts.length, 2, 'put back beside a new one of the same name'); assert.equal(r.removed.cards.length, 0);
  assert.ok(r.parts.some((x) => x.entries[0]?.text === 'Miller sink'));
  assert.equal((await later.post({ a: 'restore', part: '../x' })).code, 400);
  await later.post({ a: 'drop', part: r.parts.find((x) => !x.entries.length).id }); part = r.parts.find((x) => x.entries.length).id;
  // a refusal says why, and nothing is written
  r = await o.post({ a: 'add', part, text: '' }); assert.equal(r.code, 400); assert.match(r.text, /Write a line/);
  assert.equal((await o.post({ a: 'add', part: '../settings', text: 'x' })).code, 400);
  assert.equal(list(p.project).parts[0].entries.length, 1);
});

const lib = process.env.OFFICE_PLAYWRIGHT, shots = process.env.OFFICE_SHOTS;
test('on the card: one line and Enter, change, take out, undo; text stays text', { skip: !lib, timeout: 60e3 }, async (t) => {
  const p = makeProject(0); mainLog(p);
  const coming = addPart(p.project, 'Coming up', 'dates').id, money = addPart(p.project, 'Money owed', 'figure').id;
  const o = await office(t, p);
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } }), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.setDefaultTimeout(8000);
  await page.goto(`${o.own}/#k=${o.key}`);
  await page.locator('[data-records]:visible').first().click();
  const c = page.locator(`[data-part="${coming}"]`), m = page.locator(`[data-part="${money}"]`);
  const add = c.getByLabel('Add to Coming up');
  const top = () => page.locator('.rec-card').first().evaluate((e) => e.getBoundingClientRect().top);
  await c.waitFor(); const before = await top();
  await add.fill('<script>alert(1)</script> the Miller job'); await c.getByLabel('Day for Coming up').fill('2027-01-08');
  await add.press('Enter');
  await c.locator('li').waitFor();
  assert.match(await c.locator('li').textContent(), /<script>alert\(1\)<\/script> the Miller job/);
  // the message has its own place: nothing moves, it is a live region, and it lies over nothing that can be pressed
  assert.equal(await page.getByRole('status').filter({ hasText: 'Added.' }).count(), 1);
  assert.equal(await top(), before, 'the cards moved');
  assert.ok(await page.evaluate(() => { const f = document.querySelector('.rec-foot').getBoundingClientRect(), b = document.querySelector('.rec-body').getBoundingClientRect(); return f.top >= b.bottom && f.bottom <= innerHeight; }));
  // three in a row: the field stays open, empty and focused
  for (const what of ['two', 'three']) { await page.keyboard.type(what); await page.keyboard.press('Enter'); await c.locator('li', { hasText: what }).waitFor(); }
  assert.equal(await add.inputValue(), ''); assert.ok(await add.evaluate((e) => document.activeElement === e));
  // nothing to press on a line until the line is pressed, and then on that line only
  assert.equal(await c.getByRole('button', { name: /^(Change|Take out)$/ }).count(), 0);
  await c.getByRole('button', { name: /Miller job/ }).click();
  assert.equal(await c.getByRole('button', { name: /^(Change|Take out)$/ }).count(), 2);
  await c.getByRole('button', { name: 'Change' }).click(); await c.getByLabel('What').fill('the Miller job, afternoon'); await page.keyboard.press('Enter');
  await c.locator('li', { hasText: 'afternoon' }).waitFor();
  await c.getByRole('button', { name: /afternoon/ }).click(); await c.getByRole('button', { name: 'Take out' }).click();
  await page.waitForFunction((id) => document.querySelectorAll(`[data-part="${id}"] li`).length === 2, coming);
  await page.getByRole('button', { name: 'Undo' }).click();
  await c.locator('li', { hasText: 'afternoon' }).waitFor();
  const n = m.getByLabel('Add to Money owed');
  await n.fill('plenty'); await n.press('Enter');
  await page.waitForFunction(() => /Start the line with the number/.test(document.querySelector('.rec-note').textContent));
  assert.equal(await n.inputValue(), 'plenty');
  await n.fill('$400'); await n.press('Enter');
  await m.locator('.rec-fig').waitFor(); assert.equal(await m.locator('.rec-fig').textContent(), '$400');
  // a state is ticked on the row
  const todo = addPart(p.project, 'Jobs', 'states').id, j = page.locator(`[data-part="${todo}"]`);
  await j.getByLabel('Add to Jobs').fill('sink'); await j.getByLabel('Add to Jobs').press('Enter');
  await j.getByRole('button', { name: 'Done: sink' }).click();
  await j.getByRole('button', { name: 'Open again: sink' }).waitFor();
  if (shots) await page.screenshot({ path: shots + '/add-390.jpg', type: 'jpeg', quality: 70 });
  assert.deepEqual(errors, []);
});
