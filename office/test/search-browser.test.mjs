// The search box in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, mainLog, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
const MARKUP = '<img src=x onerror="window.ran=1"> zebrawood <b>sink</b>';
async function open(t, { width = 1440, height = 900, motion = 'reduce' } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); mainLog(p);
  put(path.join(p.project, 'DECISIONS.md'), Array.from({ length: 9 }, (_, i) => `- 2026-12-0${i + 1} Choose timber number ${i}`).join('\n') + '\n');
  const jobs = addPart(p.project, 'Jobs', 'list').id;
  addEntry(p.project, jobs, { text: MARKUP });
  for (let i = 0; i < 24; i++) addEntry(p.project, jobs, { text: `zebrawood order ${i}` });
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: motion, deviceScaleFactor: 2 }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  return { page, errors, p };
}
const active = (page, sel) => page.evaluate((s) => !!document.activeElement?.matches(s), sel);
const fits = (page, width) => page.evaluate((w) => [...document.querySelectorAll('#find, #find *')].every((e) => !e.offsetParent || e.getBoundingClientRect().right <= w + 0.5) && document.querySelector('.find-body').scrollWidth <= document.querySelector('.find-body').clientWidth, width);

for (const width of [390, 1440]) {
  test(`search at ${width}: by keyboard alone, read out, and Escape gives the place back`, skip, async (t) => {
    const { page, errors } = await open(t, { width, height: 844 });
    const trigger = page.locator('[data-search]:visible');
    assert.equal(await trigger.count(), 1);
    await trigger.focus(); await page.keyboard.press('/');
    await page.waitForSelector('#find:not([hidden])');
    assert.ok(await active(page, '#find-q'), 'the box has the focus');
    assert.equal(await page.getByRole('dialog', { name: 'Search' }).count(), 1);
    assert.equal(await page.getByRole('search').count(), 1);
    assert.equal(await page.getByLabel('Agents, work, rules, decisions, spending and your records').count(), 1);
    await page.keyboard.type('zebrawood');
    await page.waitForFunction(() => /25 results, 20 shown/.test(document.querySelector('.find-said').textContent));
    assert.equal(await page.locator('.find-said').getAttribute('aria-live'), 'polite');
    assert.equal(await page.getByRole('list', { name: 'Results' }).getByRole('button').count(), 20);
    // records are text, never markup
    assert.equal(await page.locator('#find img, #find b').count(), 0);
    assert.ok((await page.locator('#find').textContent()).includes(MARKUP));
    assert.equal(await page.evaluate(() => window.ran), undefined);
    assert.ok(await fits(page, width), 'sideways');
    const small = await page.locator('#find button:visible, #find input').evaluateAll((all) => all.filter((e) => { const r = e.getBoundingClientRect(); return r.width < 44 || r.height < 44; }).length);
    assert.equal(small, 0, 'targets of 44 px');
    if (shots) await page.screenshot({ path: path.join(shots, `search-results-${width}.png`) });
    // arrows go through the hits and back to the box
    await page.keyboard.press('Enter'); await page.waitForFunction(() => document.activeElement.classList.contains('find-hit'));
    await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowUp'); await page.keyboard.press('ArrowUp');
    assert.ok(await active(page, '#find-q'));
    for (let i = 0; i < 30; i++) { await page.keyboard.press('Tab'); assert.ok(await page.evaluate(() => !!document.activeElement.closest('#find')), 'focus left the box'); }
    await page.locator('.find-more').focus(); await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.querySelectorAll('.find-hit').length === 25);
    assert.equal(await page.locator('.find-more').isVisible(), false);
    assert.ok(await active(page, '.find-hit'));
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#find').isVisible(), false);
    assert.ok(await active(page, '[data-search]'), 'focus did not go back');
    assert.deepEqual(errors, []);
  });
  test(`search at ${width}: Enter on a hit goes to where it stands`, skip, async (t) => {
    const { page, errors } = await open(t, { width, height: 844 });
    await page.keyboard.press('/'); await page.keyboard.type('order 17');
    await page.waitForSelector('.find-hit');
    await page.keyboard.press('ArrowDown'); assert.ok(await active(page, '.find-hit'));
    await page.keyboard.press('Enter');
    await page.waitForSelector('#rec:not([hidden]) .find-here');
    assert.equal(await page.locator('#find').isVisible(), false);
    assert.match(await page.evaluate(() => document.activeElement.textContent), /zebrawood order 17/);
    assert.deepEqual(errors, []);
  });
  test(`search at ${width}: nothing found says so, and with what was searched`, skip, async (t) => {
    const { page, errors } = await open(t, { width, height: 844 });
    await page.locator('[data-search]:visible').click(); await page.keyboard.type('quixotic <i>mahogany</i>');
    await page.waitForSelector('.find-none:not([hidden])');
    assert.match(await page.locator('.find-none').textContent(), /^Nothing found\. Looked for “quixotic <i>mahogany<\/i>” in \d+ things? \(.*your record/);
    assert.equal(await page.locator('.find-said').textContent(), 'No results');
    assert.equal(await page.locator('#find i').count(), 0);
    assert.ok(await fits(page, width), 'sideways');
    if (shots) await page.screenshot({ path: path.join(shots, `search-nothing-${width}.png`) });
    assert.deepEqual(errors, []);
  });
}
// whatever the hit is, pressing it lands on it
for (const [what, asked, where] of [['an agent', 'helper-2', '#pop:not([hidden])'], ['a decision far down its card', 'timber number 0', '#rec:not([hidden]) li.find-here']]) {
  for (const width of [390, 1440]) test(`search at ${width}: ${what} opens where it stands`, skip, async (t) => {
    const { page, errors } = await open(t, { width, height: 844 });
    await page.keyboard.press('/'); await page.keyboard.type(asked);
    await page.waitForSelector('.find-hit');
    await page.keyboard.press('ArrowDown'); await page.keyboard.press('Enter');
    await page.waitForSelector(where);
    assert.equal(await page.locator('#find').isVisible(), false);
    assert.match(await page.locator(where).textContent(), new RegExp(asked));
    assert.ok(await page.evaluate((w) => !!document.activeElement.closest(w), where.split(':')[0]), 'focus is there');
    assert.deepEqual(errors, []);
  });
}
test('the place stays marked and focused when the dashboard is drawn again', skip, async (t) => {
  const { page, errors, p } = await open(t);
  await page.keyboard.press('/'); await page.keyboard.type('timber number 0');
  await page.waitForSelector('.find-hit');
  await page.keyboard.press('ArrowDown'); await page.keyboard.press('Enter');
  await page.waitForSelector('#rec li.find-here');
  put(path.join(p.project, 'DECISIONS.md'), Array.from({ length: 10 }, (_, i) => `- 2026-12-${String(i + 1).padStart(2, '0')} Choose timber number ${i}`).join('\n') + '\n');
  await page.waitForFunction(() => /timber number 9/.test(document.querySelector('#rec').textContent));
  await page.waitForFunction(() => /timber number 0/.test(document.querySelector('#rec li.find-here')?.textContent) && !!document.activeElement.closest('li.find-here'), null, { timeout: 1000 });
  assert.deepEqual(errors, []);
});
test('search moves only where the computer allows motion', skip, async (t) => {
  const still = await open(t), moving = await open(t, { motion: 'no-preference' });
  const moves = async ({ page }) => { await page.keyboard.press('/'); return page.locator('.find-x').evaluate((e) => getComputedStyle(e).transitionDuration); };
  assert.equal(await moves(still), '0s'); assert.notEqual(await moves(moving), '0s');
});
test('"/" typed in a field is a "/"', skip, async (t) => {
  const { page } = await open(t);
  await page.keyboard.press('/'); await page.keyboard.type('a/b');
  assert.equal(await page.locator('#find-q').inputValue(), 'a/b');
});

test('with near records on screen the box does not also say that nothing was found', skip, async (t) => {
  const { page } = await open(t);
  await page.locator('[data-search]:visible').click();
  await page.locator('#find-q').fill('zebrawood order submarine');
  await page.waitForFunction(() => /close/.test(document.querySelector('.find-said').textContent));
  assert.ok(await page.locator('.find-near').isVisible());
  assert.equal(await page.locator('.find-none').isVisible(), false);
});
