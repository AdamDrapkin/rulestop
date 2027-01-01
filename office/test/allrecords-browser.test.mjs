// All records: the list of parts at the side, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, mainLog, put } from './make.mjs';
import { smallBusiness } from './companies.mjs';

// a tenth of a second of silence, as a .wav file
const wav = () => { const b = Buffer.alloc(44 + 1600); b.write('RIFF'); b.writeUInt32LE(36 + 1600, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(16000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(1600, 40); return b; };
const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 }, shots = process.env.OFFICE_SHOTS;
const PARTS = ['Overview', 'Needs you', 'Running', 'Planned', 'Finished', 'Stuck', 'Alerts', 'Music', 'Agent jobs', 'Search'];
let browser;
test.after(() => browser?.close());
async function open(t, p, width, before) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 700 ? 844 : 900 }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible').first().waitFor();
  if (before) await page.evaluate(before);
  await page.locator('[data-records]:visible').first().click(); await page.locator('#rec:not([hidden]) .rec-nav').waitFor();
  const part = (name) => page.locator('.rec-nav').getByRole('button', { name: new RegExp('^' + name) });
  const shot = async (name) => { if (shots) await page.screenshot({ path: path.join(shots, `all-${name}-${width}.png`) }); };
  return { page, errors, part, shot, show: page.locator('.rec-part') };
}

for (const width of [390, 1440]) {
  test(`music at ${width}: one press away; says how to add it, or plays the person's own file only when pressed`, skip, async (t) => {
    const none = await open(t, smallBusiness(), width);
    await none.part('Music').click();
    await none.show.getByText('No music yet').waitFor();
    assert.match(await none.show.textContent(), /No music yet.*\.office\/music.*comes with none/);
    assert.equal(await none.show.getByRole('button').count(), 0);
    await none.shot('music-none');
    const p = smallBusiness(); put(path.join(p.project, '.office/music/quiet-rain.wav'), wav());
    const o = await open(t, p, width);
    await o.part('Music').click();
    const play = o.show.getByRole('button', { name: 'Play' });
    await play.waitFor();
    assert.match(await o.show.textContent(), /quiet-rain\.wav/);
    assert.equal(await o.page.evaluate(() => sessionStorage.getItem('office-music') || ''), '', 'nothing plays before a press');
    await play.click();
    await o.show.getByRole('button', { name: 'Stop' }).waitFor();
    assert.equal(await o.page.evaluate(() => sessionStorage.getItem('office-music')), '1');
    await o.shot('music');
    await o.show.getByRole('button', { name: 'Stop' }).click();
    await o.show.getByRole('button', { name: 'Play' }).waitFor();
    assert.equal(await o.page.evaluate(() => sessionStorage.getItem('office-music')), '');
    assert.deepEqual(o.errors.concat(none.errors), []);
  });

  test(`all records at ${width}: every part is one press away, filled from the records`, skip, async (t) => {
    const p = smallBusiness(); addPart(p.project, 'Money owed', 'figure'); addEntry(p.project, addPart(p.project, 'Jobs', 'states').id, { text: 'Miller sink' });
    const o = await open(t, p, width), { page } = o;
    assert.deepEqual(await page.locator('.rec-nav button').evaluateAll((l) => l.map((b) => b.firstChild.textContent)), PARTS);
    assert.equal(await o.part('Overview').getAttribute('aria-current'), 'page');
    await page.locator('.work-card').first().waitFor();
    assert.deepEqual(await page.locator('.rec-sub').allTextContents(), ['Your work', 'From your records']);
    await o.shot('overview');
    for (const [name, words] of [['Needs you', 'Easter Monday'], ['Running', 'order pots'], ['Planned', 'spring newsletter'], ['Stuck', 'The bank refused'], ['Finished', 'A new sign']]) {
      await o.part(name).click();
      assert.equal(await o.part(name).getAttribute('aria-current'), 'page'); assert.equal(await page.locator('.rec-nav [aria-current]').count(), 1);
      assert.ok((await o.show.textContent()).includes(words), name);
      assert.ok(await page.evaluate((w) => document.querySelector('#rec').scrollWidth <= w, width), name + ' is wider than the screen');
      await o.shot(name.replace(' ', '-').toLowerCase());
    }
    await o.part('Finished').click();
    const today = await o.show.locator('li').count(); assert.ok(!(await o.show.textContent()).includes('care notes'));
    await o.show.getByRole('button', { name: 'Last 7 days' }).click();
    assert.ok(await o.show.locator('li').count() > today); assert.match(await o.show.textContent(), /care notes/);
    await page.waitForTimeout(2300);
    assert.equal(await o.show.getByRole('button', { name: 'Last 7 days' }).getAttribute('aria-pressed'), 'true', 'the choice stays while it is read again');
    await o.part('Search').click(); await o.shot('search-empty');
    const q = page.getByLabel('Search your work and your cards'); await q.click(); await page.keyboard.type('miller');
    assert.match(await o.show.textContent(), /Your work, 1.*Miller sink/);
    await page.waitForTimeout(2300);
    assert.ok(await page.evaluate(() => document.activeElement.id === 'rec-q'), 'typing keeps its place');
    await q.fill('bank refused'); assert.match(await o.show.textContent(), /Stuck, 1.*Try the new card reader/); await o.shot('search');
    await q.fill('<img src=x> zzz'); assert.match(await o.show.textContent(), /Nothing has those words/); assert.equal(await page.locator('#rec img').count(), 0);
    await page.keyboard.press('Escape'); assert.equal(await q.inputValue(), ''); assert.ok(await page.locator('#rec').isVisible());
    await q.fill('miller'); await o.show.getByRole('button', { name: /Miller sink/ }).click();
    assert.equal(await o.part('Overview').getAttribute('aria-current'), 'page'); assert.equal(await page.locator('.rec-card').count(), 1);
    await page.getByRole('button', { name: 'Done: Miller sink' }).click(); await page.getByRole('button', { name: 'Open again: Miller sink' }).waitFor();
    assert.deepEqual(o.errors, []);
  });
}

for (const [n, width] of [[0, 390], [1, 1440], [41, 390]]) {
  test(`all records with ${n} agents at ${width}: empty parts say what fills them, and the keyboard reaches them all`, skip, async (t) => {
    const p = makeProject(n); mainLog(p);
    const o = await open(t, p, width), { page } = o;
    for (const [name, words] of [['Needs you', /waits for you.*shows here/], ['Running', /shows here/], ['Planned', /\S{3}/], ['Stuck', /Nothing is stuck/], ['Finished', /Nothing finished/], ['Alerts', /Nothing has rung yet\. A question for you or a stuck job shows here\./], ['Agent jobs', /\S{3}/], ['Search', /Type a word/]]) {
      await o.part(name).focus(); await page.keyboard.press('Enter');
      // the part is drawn only once the records have come in, which can be after the press
      await page.waitForFunction((title) => { const p = document.querySelector('.rec-part'); return p?.querySelector('h3')?.textContent === title && !/Reading your/.test(p.textContent); }, name);
      assert.match(await o.show.locator('.rec-empty').textContent(), words, name);
      assert.ok(await page.evaluate(() => !!document.activeElement.closest('.rec-nav')), 'focus stays on the list of parts');
    }
    await o.shot('empty-' + n);
    for (let i = 0; i < 20; i++) { await page.keyboard.press('Tab'); assert.ok(await page.evaluate(() => !!document.activeElement.closest('#rec')), 'focus left the view'); }
    await o.part('Overview').focus(); await page.keyboard.press('ArrowDown');
    assert.ok(await page.evaluate(() => /^Needs you/.test(document.activeElement.textContent)));
    await page.keyboard.press('Escape'); assert.equal(await page.locator('#rec').isVisible(), false);
    assert.deepEqual(o.errors, []);
  });
}

test('all records: the part in view is marked before the records have come in', skip, async (t) => {
  const o = await open(t, smallBusiness(), 1440), { page } = o;
  await o.part('Running').click();
  await page.keyboard.press('Escape');
  // held back, so that what is seen is the view as it opens
  await page.route('**/work.json', () => {});
  await page.locator('[data-records]:visible').first().click();
  assert.equal(await o.part('Overview').getAttribute('aria-current'), 'page');
  assert.equal(await page.locator('.rec-nav [aria-current]').count(), 1);
  assert.deepEqual(o.errors, []);
});

test('alerts are shown with their times, as words only, and follow a change', skip, async (t) => {
  const p = makeProject(1); mainLog(p);
  const o = await open(t, p, 1440, () => {
    const list = [{ id: 'a', type: 'need', text: '<img src=x> Which pot sizes?', who: 'Sam', at: Date.now(), seen: false }, { id: 'b', type: 'stuck', text: 'The menu will not print', who: 'Mia', at: Date.now() - 3 * 864e5, seen: true }];
    let changed = () => {};
    window.officeAlerts = { list: () => list, markSeen() {}, onChange: (fn) => { changed = fn; } };
    window.ring = () => { list.unshift({ id: 'c', type: 'need', text: 'One more', who: '', at: Date.now(), seen: false }); changed(); };
  }), { page } = o;
  await o.part('Alerts').locator('.rec-n:not([hidden])').waitFor();
  assert.equal(await o.part('Alerts').locator('.rec-n').textContent(), '1 new');
  await o.part('Alerts').click();
  assert.equal(await o.show.locator('li').count(), 2); assert.equal(await o.show.locator('time').count(), 2);
  assert.match(await o.show.locator('li').first().textContent(), /<img src=x> Which pot sizes\?Needs you, Sam, NewToday/);
  assert.equal(await page.locator('#rec img').count(), 0);
  await page.evaluate(() => window.ring()); assert.equal(await o.show.locator('li').count(), 3);
  await o.shot('alerts');
  assert.deepEqual(o.errors, []);
});
