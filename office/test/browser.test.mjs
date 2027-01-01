// The page in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright already on this computer.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, mainLog, session, asked, DOES } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;
let browser;
test.after(async () => (await browser)?.close());
const chrome = () => (browser ||= import(lib).then((m) => m.default.chromium.launch()));
async function office(t, p, { width = 1440, height = 900, hash = '' } = {}) {
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  const close = () => { srv.close(); srv.closeAllConnections(); };
  t.after(close);
  const context = await (await chrome()).newContext({ viewport: { width, height } });
  t.after(() => context.close());
  const page = await context.newPage();
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  if (hash) await page.evaluate((h) => { location.hash = h; }, hash);
  return { page, close };
}
const end = (p, id) => fs.appendFileSync(path.join(p.records, 'sess1', 'subagents', `agent-${id}.jsonl`), JSON.stringify({ type: 'assistant', message: { role: 'assistant', stop_reason: 'end_turn', content: [] } }) + '\n');
const five = { timeout: 5000 };

// the tests of this file share one browser and run side by side: each has its own office, server and context
test.describe('side by side', { concurrency: 3 }, () => {
test('an open card follows what happens, and the keyboard keeps its place', { skip: !lib }, async (t) => {
  const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1', { title: 'Build the form' });
  const { page } = await office(t, p);
  await page.click('#slab li[data-card="p:helper-1"]');
  await page.focus('#pop [data-look="shuffle"]');
  end(p, 'helper-1');
  await page.waitForFunction(() => /Not working/.test(document.querySelector('#pop').textContent), null, five);
  assert.equal(await page.evaluate(() => document.activeElement.dataset.look), 'shuffle');
});
test('an open list follows too, and keeps its scroll and the keyboard\'s place', { skip: !lib }, async (t) => {
  const p = makeProject(30); session(p); mainLog(p);
  for (let i = 1; i <= 29; i++) run(p, `helper-${i}`);
  const { page } = await office(t, p, { height: 500 });
  await page.click('[data-list="running"]');
  await page.focus('#pop li >> nth=20');
  const before = await page.evaluate(() => ({ top: document.querySelector('#pop>div').scrollTop, at: document.activeElement.dataset.card }));
  assert.ok(before.top > 0);
  run(p, 'helper-30');
  await page.waitForFunction(() => document.querySelectorAll('#pop li').length === 31, null, five);
  assert.deepEqual(await page.evaluate(() => ({ top: document.querySelector('#pop>div').scrollTop, at: document.activeElement.dataset.card })), before);
});
test('the phone floor says when it was updated, and when it stopped', { skip: !lib, timeout: 90e3 }, async (t) => {
  const p = makeProject(2); session(p); mainLog(p);
  const { page, close } = await office(t, p, { width: 390, height: 844, hash: '#floor' });
  const line = page.locator('#top .updated');
  await page.waitForFunction(() => /Updated/.test(document.querySelector('#top .updated').textContent));
  assert.ok(await line.isVisible());
  close();
  await page.waitForFunction(() => /Stopped updating at/.test(document.querySelector('#top .updated').textContent), null, { timeout: 45e3 });
  assert.ok(await line.isVisible());
  const b = await line.boundingBox(); assert.ok(b.x >= 0 && b.x + b.width <= 390, JSON.stringify(b));
});
const tab = (page) => page.evaluate(() => document.querySelector('.tabs a[aria-current]')?.textContent.replace(/\d+/g, ''));
test('the phone\'s "Needs you" tab shows its heading under the name bar and is marked', { skip: !lib }, async (t) => {
  const p = makeProject(6, (i) => DOES[i]); session(p); asked(p); for (let i = 1; i <= 6; i++) run(p, `helper-${i}`);
  const { page } = await office(t, p, { width: 390, height: 844 });
  await page.waitForSelector('#needs');
  await page.click('.tabs a[href="#needs"]');
  await page.waitForTimeout(600);
  const bar = await page.locator('#top').boundingBox(), h = await page.locator('#needs h2').boundingBox();
  assert.ok(h.y >= bar.y + bar.height && h.y < 772, `heading at ${h.y}, bar ends ${bar.y + bar.height}`);
  assert.equal(await tab(page), 'Needs you');
  await page.click('.tabs a[href="#"]'); assert.equal(await tab(page), 'Office');
});
test('with nothing waiting the "Needs you" tab says so', { skip: !lib }, async (t) => {
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  const { page } = await office(t, p, { width: 390, height: 844 });
  assert.ok(!(await page.getByText('Nothing is waiting for you.').isVisible()));
  await page.click('.tabs a[href="#needs"]');
  await page.getByText('Nothing is waiting for you.').waitFor(five);
  assert.equal(await tab(page), 'Needs you');
  asked(p);
  await page.waitForSelector('#needs', five);
  assert.ok(!(await page.getByText('Nothing is waiting for you.').isVisible()));
});
test('on the phone floor the view moves to whoever has the keyboard', { skip: !lib, timeout: 90e3 }, async (t) => {
  const p = makeProject(7, (i) => DOES[i - 1]); session(p); mainLog(p); for (let i = 1; i <= 7; i++) run(p, `helper-${i}`);
  const { page } = await office(t, p, { width: 390, height: 844, hash: '#floor' });
  await page.waitForTimeout(500);
  const seen = new Set();
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press('Tab');
    const at = await page.evaluate(() => { const e = document.activeElement; if (!e?.dataset?.who) return null; const r = e.getBoundingClientRect(); return { who: e.dataset.who, x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
    if (!at) continue;
    seen.add(at.who);
    assert.ok(at.x > 0 && at.x < 390 && at.y > 60 && at.y < 720, JSON.stringify(at));
  }
  assert.ok(seen.size >= 6, [...seen].join());
});
test('the phone floor opens with the whole floor in view, and can still be moved and zoomed', { skip: !lib, timeout: 90e3 }, async (t) => {
  // the last one is a crowd with many in trouble, so that many signs have to be placed
  for (const [n, many] of [[2, false], [9, false], [40, false], [40, true]]) {
    const p = makeProject(n, (i) => DOES[(i - 1) % DOES.length]); session(p); asked(p);
    for (let i = 1; i <= (many ? n : Math.min(n, 8)); i++) run(p, `helper-${i}`, i === 2 || (many && i % 3 === 0) ? { ageSec: 25 * 60 } : {});
    const { page } = await office(t, p, { width: 390, height: 844, hash: '#floor' });
    const seen = await page.evaluate(() => {
      const box = (e) => e.getBoundingClientRect(), top = box(document.querySelector('#top')).bottom, bottom = box(document.querySelector('.chips')).top;
      const all = [document.querySelector('#world'), ...document.querySelectorAll('#tags .tag:not(.gone):not(.off)')].map((e) => [e.textContent.slice(0, 30), box(e)]).filter(([, r]) => r.width);
      return { world: box(document.querySelector('#world')).toJSON(), signs: document.querySelectorAll('#tags .tag').length, out: all.filter(([, r]) => r.left < 0 || r.right > 390 || r.top < top || r.bottom > bottom).map(([text, r]) => [text, Math.round(r.left), Math.round(r.right), Math.round(r.top), Math.round(r.bottom)]) };
    });
    assert.ok(seen.signs > 0);
    assert.deepEqual(await page.evaluate(() => {
      const all = [...document.querySelectorAll('#tags .tag:not(.gone):not(.off)')].map((e) => [e.textContent, e.getBoundingClientRect()]).filter(([, r]) => r.width);
      return all.flatMap(([a, p], i) => all.slice(i + 1).filter(([, q]) => p.left < q.right && q.left < p.right && p.top < q.bottom && q.top < p.bottom).map(([b]) => a + ' / ' + b));
    }), [], `${n} agents: names and signs over each other`);
    assert.deepEqual(seen.out, [], `${n} agents`);
    assert.ok(seen.world.top < 844 / 3, `${n} agents: empty down to ${seen.world.top}`);
    assert.ok(seen.world.width > 300, `${n} agents: only ${seen.world.width} wide`);
    const view = () => page.evaluate(() => document.querySelector('#scene').getAttribute('viewBox'));
    const open = await view();
    await page.mouse.move(195, 600); await page.mouse.down(); await page.mouse.move(120, 560, { steps: 4 }); await page.mouse.up();
    const moved = await view(); assert.notEqual(moved, open);
    await page.mouse.wheel(0, -200); await page.waitForFunction((v) => document.querySelector('#scene').getAttribute('viewBox') !== v, moved, five);
    await page.click('.chips [data-go="lead"]');
    assert.ok(Number((await view()).split(' ')[2]) < Number(open.split(' ')[2]), 'a room button comes closer');
  }
});
});
