// The records view over the office, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path'; import fs from 'node:fs';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry, folder } from '../src/records.mjs';
import { makeProject, mainLog, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, p, { width = 1440, height = 900 } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  const own = `http://127.0.0.1:${srv.address().port}`;
  await page.goto(`${own}/#k=${keyOf(p.project)}`);
  const button = page.locator('[data-records]:visible').first();
  await button.waitFor();
  return { page, errors, button, own, key: keyOf(p.project) };
}

for (const width of [390, 1440]) {
  test(`dashboard at ${width}: full view, figures and lists, one tap back, by keyboard`, skip, async (t) => {
    const p = makeProject(2); mainLog(p);
    const money = addPart(p.project, 'Money owed', 'figure').id, jobs = addPart(p.project, 'Jobs <b>', 'states').id;
    addPart(p.project, 'Coming up', 'dates'); put(path.join(folder(p.project), 'bad.json'), '{');
    addEntry(p.project, money, { text: '$1,250' }); addEntry(p.project, jobs, { text: '<img src=x onerror=alert(1)> Miller sink' });
    const o = await open(t, p, { width, height: 844 }), { page } = o;
    assert.equal(await o.button.textContent(), 'Dashboard');
    await o.button.focus(); await page.keyboard.press('Enter');
    await page.waitForSelector('#rec:not([hidden]) .rec-card');
    assert.equal(await page.locator('#rec-h').textContent(), 'Dashboard');
    assert.equal(await page.locator('.rec-card').count(), 4);
    assert.equal(await page.locator(`[data-part="${money}"] .rec-fig`).textContent(), '$1,250');
    assert.match(await page.locator(`[data-part="${jobs}"]`).textContent(), /Jobs <b>[\s\S]*<img src=x/);
    assert.equal(await page.locator('#rec img').count(), 0);
    const empty = page.locator('[data-part="coming-up"]');
    assert.equal(await empty.locator('.rec-fig').count(), 0, 'an empty card shows no figure');
    assert.match(await empty.textContent(), /No days yet\. Add a day and what happens then/);
    assert.equal(await empty.getByLabel('Add to Coming up').count(), 1);
    assert.match(await page.locator('[data-part="bad"]').textContent(), /broken/);
    // the browser draws the calendar icon itself: only a dark field gets a light icon
    assert.equal(await empty.locator('input[type=date]').evaluate((e) => getComputedStyle(e).colorScheme), 'dark');
    // the office behind is away, for eyes and for screen readers
    assert.equal(await page.getByRole('dialog', { name: 'Dashboard' }).count(), 1);
    assert.equal(await page.locator('#top').isVisible(), false);
    assert.equal(await page.evaluate(() => document.activeElement.id), 'rec-h');
    for (let i = 0; i < 20; i++) { await page.keyboard.press('Tab'); assert.ok(await page.evaluate(() => !!document.activeElement.closest('#rec')), 'focus left the view'); }
    assert.ok(await page.evaluate((w) => document.querySelector('#rec').scrollWidth <= w, width), 'wider than the screen');
    if (shots) await page.screenshot({ path: path.join(shots, `view-${width}.jpg`), type: 'jpeg', quality: 70 });
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#rec').isVisible(), false); assert.equal(await page.locator('#top').isVisible(), true);
    assert.ok(await page.evaluate(() => document.activeElement.hasAttribute('data-records')), 'focus did not go back');
    await o.button.click(); await page.getByRole('button', { name: 'Back to the office' }).click();
    assert.equal(await page.locator('#rec').isVisible(), false);
    assert.deepEqual(o.errors, []);
  });
}

for (const width of [390, 1440]) {
  test(`layout at ${width}: equal cards in a row, days grouped, long cards open in full, one next thing when empty`, skip, async (t) => {
    const p = makeProject(0); mainLog(p);
    const ids = [['Coming up', 'dates'], ['Stock', 'list'], ['Owed', 'figure']].map(([n, k]) => addPart(p.project, n, k).id);
    const o = await open(t, p, { width, height: 844 }), { page } = o;
    await o.button.click();
    await page.locator('.rec-next').waitFor(); assert.equal(await page.locator('.rec-next').count(), 1, 'one next thing');
    assert.match(await page.locator('.rec-next').textContent(), /Coming up.*Start here/);
    if (shots) await page.screenshot({ path: path.join(shots, `fresh-${width}.jpg`), type: 'jpeg', quality: 60 });
    const iso = (n) => { const d = new Date(Date.now() + n * 864e5); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
    for (const n of [30, -3, 0, 3]) addEntry(p.project, ids[0], { text: 'day ' + n, date: iso(n) });
    for (let i = 1; i <= 9; i++) addEntry(p.project, ids[1], { text: 'thing ' + i });
    const c = page.locator(`[data-part="${ids[0]}"]`), s = page.locator(`[data-part="${ids[1]}"]`);
    await s.getByRole('button', { name: /Show all 9/ }).waitFor();
    assert.deepEqual(await c.locator('h4').allTextContents(), ['Late', 'Today', 'This week', 'Later']);
    assert.match(await c.locator('li').first().textContent(), /day -3.*late/);
    assert.equal(await page.locator('.rec-next').count(), 0);
    const boxes = await page.locator('.rec-grid .rec-card').evaluateAll((l) => l.map((e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }));
    if (width === 390) assert.equal(new Set(boxes.map((b) => b[0])).size, 1, 'one column');
    else { assert.equal(new Set(boxes.map((b) => b[1] + ' ' + b[3])).size, 1, 'one row, one height'); assert.ok(boxes.at(-1)[0] + boxes.at(-1)[2] >= width - 20, 'columns fill the width'); }
    assert.equal(await s.locator('li').count(), 5);
    await s.getByRole('button', { name: /Show all 9/ }).click();
    assert.equal(await s.locator('li').count(), 9); assert.equal(await page.locator('.rec-grid .rec-card').count(), 1);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.rec-grid .rec-card').count(), 3);
    assert.deepEqual(o.errors, []);
  });
}

test('an empty dashboard: one button, to choose cards', skip, async (t) => {
  const p = makeProject(0); mainLog(p);
  const o = await open(t, p, { width: 390, height: 844 }), { page } = o;
  await o.button.click(); await page.getByRole('button', { name: 'Choose your cards' }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Choose cards', exact: true }).count(), 0);
  if (shots) await page.screenshot({ path: path.join(shots, 'nocards-390.jpg'), type: 'jpeg', quality: 60 });
  await page.getByRole('button', { name: 'Choose your cards' }).click(); await page.getByLabel('What are you working on?').waitFor();
});

// contrast, focus, 44 pixel targets, keyboard and reduced motion
test('every control is 44 high and wide, every word has contrast over a white sky, focus shows, motion stops', skip, async (t) => {
  const p = makeProject(0); mainLog(p);
  const jobs = addPart(p.project, 'Jobs', 'states').id, days = addPart(p.project, 'Coming up', 'dates').id;
  addEntry(p.project, jobs, { text: 'sink' }); addEntry(p.project, jobs, { text: 'tap', state: 'done' }); addEntry(p.project, days, { text: 'visit', date: '2000-01-01' });
  const o = await open(t, p, { width: 390, height: 844 }), { page } = o;
  await o.button.click(); await page.getByRole('button', { name: 'sink', exact: true }).click();
  await page.getByLabel('Add to Jobs').fill('x');
  const check = () => page.evaluate(() => {
    const small = [], faint = [];
    const rgba = (v) => { const n = v.match(/[\d.]+/g).map(Number); return v.startsWith('color(') ? [n[0] * 255, n[1] * 255, n[2] * 255, n[3] ?? 1] : [n[0], n[1], n[2], n[3] ?? 1]; };
    const over = (top, under) => under.map((u, i) => top[i] * top[3] + u * (1 - top[3]));
    // glass is read over what its blur(), saturate(), contrast() and brightness() make of the white sky behind it
    const cut = (c) => c.map((v) => Math.max(0, Math.min(255, v)));
    const filtered = (f, v) => { const of = (n) => +(f.match(new RegExp(n + '\\(([\\d.]+)\\)'))?.[1] ?? 1), y = 0.213 * v[0] + 0.715 * v[1] + 0.072 * v[2], s = of('saturate'), c = of('contrast'), b = of('brightness');
      return cut(cut(v.map((q) => y + s * (q - y))).map((q) => (c * q + 127.5 * (1 - c)) * b)); };
    const behind = (e) => { const chain = []; for (let x = e; x && x !== document.body; x = x.parentElement) chain.unshift(getComputedStyle(x));
      return chain.reduce((c, st) => over(rgba(st.backgroundColor), st.backdropFilter && st.backdropFilter !== 'none' ? filtered(st.backdropFilter, c) : c), [255, 255, 255]); };
    const lum = (c) => c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
    for (const e of document.querySelectorAll('#rec button, #rec input, #rec select')) { const r = e.getBoundingClientRect(); if (r.width && (r.width < 43.5 || r.height < 43.5)) small.push(e.outerHTML.slice(0, 80)); }
    for (const e of document.querySelectorAll('#rec *')) {
      if (!e.getClientRects().length || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
      const bg = behind(e), a = lum(over(rgba(getComputedStyle(e).color), bg)), b = lum(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      if (ratio < 4.5) faint.push(`${ratio.toFixed(2)} ${e.textContent.slice(0, 30)}`);
    }
    return { small, faint };
  });
  assert.deepEqual(await check(), { small: [], faint: [] });
  await page.getByLabel('Add to Jobs').focus(); await page.keyboard.press('Shift+Tab');
  assert.equal(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), 'solid');
  // by keyboard alone: open a line, take it out
  await page.getByRole('button', { name: 'visit' }).focus(); await page.keyboard.press('Enter'); await page.getByRole('button', { name: 'Take out' }).focus(); await page.keyboard.press('Enter');
  await page.getByRole('button', { name: 'Undo' }).waitFor();
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('#rec button')).transitionDuration), '0s');
});

for (const width of [390, 1440]) {
  test(`at ${width} the floor behind an open record is faint, and whole again when it is closed`, skip, async (t) => {
    const p = makeProject(2); mainLog(p);
    const o = await open(t, p, { width, height: 844 }), { page } = o;
    const floor = () => page.evaluate(() => getComputedStyle(document.querySelector('#floor')).opacity);
    await page.waitForSelector('#floor svg', { state: 'attached' });
    assert.equal(await floor(), '1');
    await o.button.click();
    await page.waitForSelector('#rec:not([hidden])');
    assert.equal(await floor(), '0.25');
    await page.keyboard.press('Escape');
    await page.waitForSelector('#rec', { state: 'hidden' });
    assert.equal(await floor(), '1');
  });
}
