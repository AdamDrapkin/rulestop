// The welcome's order: what is read, what you work on, what you want to see, the team. Three made-up people.
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http'; import fs from 'node:fs';
import { serve, keyOf } from '../src/server.mjs';
import { list } from '../src/records.mjs';
import { suggest } from '../src/suggest.mjs';
import { makeProject, mainLog } from './make.mjs';

const PEOPLE = [
  { who: 'plumber', work: 'I fix pipes and boilers, two vans', kind: 'trade', own: ['Van service', 'dates'], card: 'Jobs', what: 'the Miller sink' },
  { who: 'shop', work: 'A small online shop for candles', kind: 'shop', own: ['Wick suppliers', 'list'], card: 'Orders to send', what: 'order 14, two candles' },
  { who: 'software', work: 'We build an app, a team of four', kind: 'software', own: ['Ideas', 'list'], card: 'Tasks', what: 'fix the sign-in page' },
];
test('the cards suggested come from the answer, in words or picked', () => {
  for (const p of PEOPLE) { assert.equal(suggest({ work: p.work }).kind, p.kind, p.who); assert.ok(suggest({ work: p.work }).cards.some((c) => c.name === p.card && c.on), p.who); }
  assert.equal(suggest({ kind: 'law', work: 'pipes' }).kind, 'law');
  assert.equal(suggest({}).kind, 'other'); assert.equal(suggest({ kind: '__proto__' }).kind, 'other');
  for (const c of suggest({}).cards) assert.equal(c.figure, undefined);
});

async function office(t, p) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port, key = keyOf(p.project), own = `http://127.0.0.1:${port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const post = (b) => new Promise((ok, no) => { const r = http.request({ host: '127.0.0.1', port, path: '/welcome/do', method: 'POST', agent: false, headers: { 'x-office-key': key, origin: own, 'content-type': 'application/json' } }, (res) => { let x = ''; res.on('data', (d) => { x += d; }); res.on('end', () => ok({ code: res.statusCode, ...(res.statusCode === 200 ? JSON.parse(x) : {}) })); }); r.on('error', no); r.end(JSON.stringify(b)); });
  return { own, key, post };
}

test('the new order, every question skippable, and somebody set up is not asked again', async (t) => {
  const p = makeProject(1); mainLog(p);
  const o = await office(t, p);
  await o.post({ a: 'next' });
  assert.equal((await o.post({ a: 'work', work: 'x' })).code, 400, 'before the yes');
  assert.equal((await o.post({ a: 'yes' })).view.step, 'work');
  let v = (await o.post({ a: 'work', work: PEOPLE[0].work })).view;
  assert.equal(v.step, 'see'); assert.equal(v.suggest.kind, 'trade');
  v = (await o.post({ a: 'see', cards: [{ name: 'Jobs', kind: 'states' }, { name: 'Van service', kind: 'dates' }, { name: 'bad', kind: 'chart' }] })).view;
  assert.equal(v.step, 'team'); assert.deepEqual(list(p.project).parts.map((x) => [x.name, x.entries.length, x.figure]), [['Jobs', 0, null], ['Van service', 0, null]]);
  await o.post({ a: 'again' }); await o.post({ a: 'yes' });
  assert.equal((await o.post({ a: 'work' })).view.step, 'see'); assert.equal((await o.post({ a: 'see' })).view.step, 'team');
  assert.equal(list(p.project).parts.length, 2, 'skipping removes nothing');
  await o.post({ a: 'open' }); await o.post({ a: 'done' });
  const again = await new Promise((ok) => http.get(o.own + '/', (r) => { r.resume(); ok(r.statusCode); }));
  assert.equal(again, 200);
});

const lib = process.env.OFFICE_PLAYWRIGHT, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
for (const who of PEOPLE) {
  test(`a made-up ${who.who} sets up, gets the cards asked for and adds one thing`, { skip: !lib, timeout: 90e3 }, async (t) => {
    browser ||= await (await import(lib)).default.chromium.launch();
    const p = makeProject(2); mainLog(p);
    const o = await office(t, p);
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } }), page = await context.newPage(), errors = [];
    t.after(() => context.close()); page.on('pageerror', (e) => errors.push(e.message)); page.setDefaultTimeout(8000);
    let steps = 0;
    const press = async (l) => { steps++; await l.click(); }, write = async (l, v) => { steps++; await l.fill(v); };
    const box = page.locator('#box');
    let from = Date.now();
    await page.goto(`${o.own}/welcome#k=${o.key}`);
    await press(box.getByRole('button', { name: 'Continue' }));
    await press(box.getByRole('button', { name: 'Yes', exact: true }));
    await write(box.getByLabel('In your own words'), who.work);
    await press(box.getByRole('button', { name: 'Continue' }));
    await press(box.locator('summary[data-fold="cards"]'));
    await box.getByLabel(who.card).waitFor(); assert.ok(await box.getByLabel(who.card).isChecked());
    await write(box.getByLabel('A card of your own'), who.own[0]);
    await box.getByLabel('What it holds').selectOption(who.own[1]); steps++;
    await press(box.getByRole('button', { name: 'Add it to the list' }));
    assert.ok(await box.getByLabel(who.own[0]).isChecked());
    if (shots) await page.screenshot({ path: `${shots}/${who.who}-see-390.jpg`, type: 'jpeg', quality: 60, fullPage: true });
    await press(box.getByRole('button', { name: 'Put these on my dashboard' }));
    await press(box.getByRole('button', { name: 'Yes, open the office' }));
    await press(box.getByRole('button', { name: 'Go to my office' }));
    await page.locator('[data-records]:visible').first().waitFor();
    const setUp = { steps, ms: Date.now() - from };
    steps = 0; from = Date.now();
    await press(page.locator('[data-records]:visible').first());
    await page.locator('.rec-card').first().waitFor();
    assert.equal(await page.locator('.rec-fig').count(), 0, 'a figure nobody entered');
    const names = await page.locator('.rec-card h3').allTextContents();
    assert.ok(names.includes(who.card) && names.includes(who.own[0]), names.join());
    await write(page.getByLabel('Add to ' + who.card), who.what);
    steps++; await page.keyboard.press('Enter');
    await page.locator('#rec li', { hasText: who.what }).waitFor();
    console.log(`PROOF ${who.who}: set up ${setUp.steps} steps ${setUp.ms} ms; add ${steps} steps ${Date.now() - from} ms; cards: ${names.join(', ')}`);
    if (shots) for (const [width, height] of [[390, 844], [1440, 900]]) { await page.setViewportSize({ width, height }); await page.screenshot({ path: `${shots}/${who.who}-${width}.jpg`, type: 'jpeg', quality: 60 }); }
    assert.ok(setUp.ms < 180e3 && setUp.steps <= 20);
    assert.deepEqual(errors, []);
  });
}

test('somebody already set up opens the two questions from the dashboard', { skip: !lib, timeout: 60e3 }, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(1); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.on('pageerror', (e) => errors.push(e.message)); page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible').first().click();
  await page.getByRole('button', { name: 'Choose your cards' }).click();
  await page.getByLabel('What are you working on?').fill('a small online shop'); await page.getByRole('button', { name: 'Suggest cards' }).click();
  await page.getByLabel('Running low').waitFor(); await page.getByLabel('Running low').uncheck();
  await page.getByLabel('A card of your own').fill('Labels'); await page.getByRole('button', { name: 'Put these on my dashboard' }).click();
  await page.locator('.rec-grid .rec-card').first().waitFor();
  assert.deepEqual(await page.locator('.rec-grid h3').allTextContents(), ['Orders to send', 'Deliveries due', 'Labels']);
  // no card carries a button that removes it: that is under Choose cards, and it asks by name first
  assert.equal(await page.getByRole('button', { name: /^Remove/ }).count(), 0);
  const grid = page.locator('.rec-grid .rec-card');
  await page.getByRole('button', { name: 'Choose cards' }).click();
  await page.getByRole('button', { name: 'Remove the card Labels' }).click();
  assert.match(await page.locator('.rec-yours').textContent(), /Remove the card Labels with its 0 lines\?/);
  await page.getByRole('button', { name: 'Remove Labels', exact: true }).click();
  await page.getByRole('button', { name: 'Put back the card Labels' }).click();
  await page.getByRole('button', { name: 'Remove the card Labels' }).waitFor();
  await page.keyboard.press('Escape'); await grid.first().waitFor(); assert.equal(await grid.count(), 3);
  assert.deepEqual(errors, []);
});
