// The dashboard's first screen and how a figure moved. The browser tests run only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry, changeEntry, list, folder } from '../src/records.mjs';
import { makeProject, mainLog, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, p, width) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); }); // before the page: one that cannot open must still end
  const context = await browser.newContext({ viewport: { width, height: 844 }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible').first().click();
  await page.locator('#rec .work-card').first().waitFor();
  return { page, errors };
}

test('a figure keeps the day it was entered, also after it is changed', () => {
  const p = makeProject(0), id = addPart(p.project, 'Owed', 'figure').id;
  const made = addEntry(p.project, id, { text: '$1,250' }).entry, on = list(p.project).parts[0].entries[0].on;
  assert.match(on, /^\d{4}-\d\d-\d\d$/);
  changeEntry(p.project, id, made, { text: '$1,300' });
  assert.equal(list(p.project).parts[0].entries[0].on, on);
});

for (const width of [390, 1440]) for (const n of [1, 12]) {
  test(`at ${width} with ${n} cards, Needs you stands before them on the first screen`, skip, async (t) => {
    const p = makeProject(2); mainLog(p);
    for (let i = 1; i <= n; i++) addEntry(p.project, addPart(p.project, 'Card ' + i, 'list').id, { text: 'line' });
    const o = await open(t, p, width), { page } = o;
    assert.equal(await page.locator('[data-work="needs"]').count(), 1);
    const at = await page.evaluate(() => { const box = (s) => document.querySelector(s).getBoundingClientRect(); return { head: box('[data-work="needs"] h3'), needs: box('[data-work="needs"]'), own: box('.rec-card'), h: innerHeight }; });
    assert.ok(at.head.top >= 0 && at.head.bottom <= at.h, 'seen without scrolling');
    assert.ok(at.needs.bottom <= at.own.top, 'before the own cards');
    if (shots) await page.screenshot({ path: path.join(shots, `needs-${width}-${n}.png`) });
    assert.deepEqual(o.errors, []);
  });
}

for (const width of [390, 1440]) {
  test(`at ${width} a figure says in words how it moved since the one before`, skip, async (t) => {
    const p = makeProject(0); mainLog(p);
    const card = (name, ...values) => put(path.join(folder(p.project), name + '.json'), JSON.stringify({ name, kind: 'figure', at: 1, entries: values.map(([value, on], i) => ({ id: 'e' + i, value, text: '', on })) }));
    card('up', ['$1,000', '2026-03-02'], ['$1,250.50', '2026-03-09']);
    card('down', ['80%', '2026-03-02'], ['75%', '2026-03-09']);
    card('same', ['7', '2026-03-02'], ['7', '2026-03-09']);
    card('old', ['10'], ['12']);
    card('first', ['5', '2026-03-02']);
    card('mixed', ['$5', '2026-03-02'], ['6%', '2026-03-09']);
    const o = await open(t, p, width), { page } = o, move = (id) => page.locator(`[data-part="${id}"] .rec-move`);
    assert.match(await move('up').textContent(), /^Up \$250\.50 since .*Mar/);
    assert.match(await move('down').textContent(), /^Down 5 points since .*Mar/);
    assert.match(await move('same').textContent(), /^No change since .*Mar/);
    assert.equal(await move('old').textContent(), 'Up 2 since the one before');
    assert.equal(await move('first').count(), 0); assert.equal(await move('mixed').count(), 0);
    assert.match(await page.locator('[data-part="up"] .rec-now button').getAttribute('aria-label'), /Up \$250\.50 since/);
    if (shots) await page.screenshot({ path: path.join(shots, `moved-${width}.png`), fullPage: true });
    assert.deepEqual(o.errors, []);
  });
}
