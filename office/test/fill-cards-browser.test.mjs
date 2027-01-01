// The page fills the screen on a phone and on a desk, with one card and with twelve, and the floor with one and twelve
// agents, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright; OFFICE_SHOTS names a folder for pictures.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, run, session, asked, DOES } from './make.mjs';
import { smallBusiness } from './companies.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 }, shots = process.env.OFFICE_SHOTS;
const SIZES = [[390, 844], [1440, 900]];
let browser;
test.after(() => browser?.close());
async function open(t, p, width, height, hash = '') {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  if (hash) await page.evaluate((h) => { location.hash = h; }, hash);
  await page.waitForTimeout(900);
  const shot = async (name) => { if (shots) await page.screenshot({ path: path.join(shots, name + '.png') }); };
  return { page, errors, shot };
}

// the four kinds in turn, with a long word and a long name among them; the fourth of each four is left empty
function withCards(p, n) {
  const kinds = ['states', 'figure', 'dates', 'list'];
  const names = ['Jobs', 'Money owed', 'Deliveries', 'Things to buy', 'Repairs', 'Takings this week', 'Holidays and closed days', 'Suppliers', 'Callbacks', 'Vans', 'A card with a rather long name for its purpose', 'Ideas'];
  for (let i = 0; i < n; i++) {
    const kind = kinds[i % 4], { id } = addPart(p.project, names[i], kind);
    for (let j = 0; j < (i % 4 === 3 && i ? 0 : 1 + i % 4); j++)
      addEntry(p.project, id, kind === 'figure' ? { text: `£1,${200 + i} as of today` } : kind === 'dates' ? { text: 'Boiler service at number ' + j, date: `2031-0${j + 1}-15` }
        : { text: j ? 'Order-reference-ABCDEFGHIJKLMNOPQRSTUVWXYZ-0123456789' : 'Ring the Miller family about the sink' });
  }
  return p;
}

// Filled means: the dashboard covers the window; its body reaches the window's right edge (no more than 16px of padding)
// and the footer is at its foot; every row of cards spans its grid to both edges (a lone card, or a short last row, must
// not leave more than one card's column plus gap unused; a lone row none at all); and between one block and the next
// there is never more than 48px (the largest gap the sheet sets is 16px). Space under the last card is allowed only when
// everything is in view: there is nothing left to put there.
const measure = (page) => page.evaluate(() => {
  const rc = (e) => e.getBoundingClientRect(), seen = (e) => rc(e).width > 0 && rc(e).height > 0 && getComputedStyle(e).visibility !== 'hidden';
  const q = (s) => [...document.querySelectorAll(s)].filter(seen), hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const rec = document.querySelector('#rec'), body = rec.querySelector('.rec-body'), B = rc(body), bad = [];
  const name = (e) => e.getAttribute('data-part') || e.getAttribute('data-work') || e.className;
  if (document.documentElement.scrollWidth > innerWidth) bad.push('the page is wider than the window');
  for (const e of [rec, body, ...q('.rec-card,.work-card,.rec-start,.rec-head')]) if (e.scrollWidth > e.clientWidth + 1) bad.push('wider than itself: ' + name(e));
  const R = rc(rec);
  if (R.left || R.top || Math.abs(R.width - innerWidth) > 1 || Math.abs(R.height - innerHeight) > 1) bad.push('the dashboard does not cover the window');
  if (innerWidth - B.right > 16) bad.push('empty at the right: ' + (innerWidth - B.right));
  if (innerHeight - rc(rec.querySelector('.rec-foot')).bottom > 16) bad.push('empty under the footer');
  const cards = q('.rec-card,.work-card');
  for (const c of cards) {
    const C = rc(c);
    if (C.left < B.left - 1 || C.right > B.right + 1) bad.push('a card out of its place: ' + name(c));
    for (const k of c.querySelectorAll('*')) if (seen(k) && (rc(k).left < C.left - 1 || rc(k).right > C.right + 1)) { bad.push('out of its card: ' + name(c) + ' ' + k.tagName); break; }
    const kids = [...c.children].filter(seen);
    for (let i = 1; i < kids.length; i++) if (rc(kids[i]).top < rc(kids[i - 1]).bottom - 1) bad.push('lines over each other in ' + name(c));
  }
  cards.forEach((a, i) => cards.slice(i + 1).forEach((b) => { if (hit(rc(a), rc(b))) bad.push(name(a) + ' over ' + name(b)); }));
  const frame = q('.rec-head,.rec-nav,.rec-body,.rec-foot');
  frame.forEach((a, i) => frame.slice(i + 1).forEach((b) => { if (hit(rc(a), rc(b))) bad.push(a.className + ' over ' + b.className); }));
  for (const grid of q('.rec-grid,.work-grid')) {
    const G = rc(grid), rows = new Map();
    if (B.width - G.width > 24) bad.push('a grid narrower than the page: ' + Math.round(G.width));
    for (const c of [...grid.children].filter(seen)) { const y = Math.round(rc(c).top); rows.set(y, [...(rows.get(y) || []), rc(c)]); }
    const cols = rows.values().next().value?.length;
    [...rows.values()].forEach((row) => {
      const left = G.right - Math.max(...row.map((r) => r.right)), missing = cols - row.length;
      if (Math.min(...row.map((r) => r.left)) - G.left > 1) bad.push('a row does not start at the left');
      if (left > missing * (Math.max(...row.map((r) => r.width)) + 12) + 1) bad.push('empty at the end of a row: ' + Math.round(left));
    });
  }
  const blocks = [...body.children].filter(seen).map(rc);
  if (blocks.length && blocks[0].top - B.top > 48) bad.push('empty above the first block');
  for (let i = 1; i < blocks.length; i++) if (blocks[i].top - blocks[i - 1].bottom > 48) bad.push('empty band of ' + Math.round(blocks[i].top - blocks[i - 1].bottom));
  return { bad, cards: q('.rec-card').length, scrolls: body.scrollHeight > body.clientHeight + 1 };
});

for (const [width, height] of SIZES) for (const n of [1, 12]) for (const [where, make] of [['bare', () => makeProject(1)], ['small-business', smallBusiness]]) {
  test(`${n} card${n > 1 ? 's' : ''} at ${width}x${height}, ${where}: the dashboard fills the screen and nothing lies over anything`, skip, async (t) => {
    const o = await open(t, withCards(make(), n), width, height), { page } = o;
    await page.locator('[data-records]:visible').first().click(); await page.locator('.rec-card').first().waitFor();
    if (where === 'small-business') await page.locator('.work-card').first().waitFor();
    await page.waitForTimeout(500);
    const name = `fill-${width}-${n}${where === 'small-business' ? '-work' : ''}`;
    await o.shot(name);
    const g = await measure(page);
    assert.equal(g.cards, n); assert.deepEqual(g.bad, []);
    if (n === 12) {
      assert.ok(g.scrolls);
      await page.locator('.rec-body').evaluate((e) => { e.scrollTop = e.scrollHeight; }); await o.shot(name + '-end');
      assert.deepEqual((await measure(page)).bad, []);
    }
    assert.deepEqual(o.errors, []);
  });
}

test('the measure notices a narrow grid and a gap, so a pass above means something', skip, async (t) => {
  const o = await open(t, withCards(makeProject(1), 1), 1440, 900), { page } = o;
  await page.locator('[data-records]:visible').first().click(); await page.locator('.rec-card').first().waitFor();
  await page.addStyleTag({ content: '#rec .rec-grid{max-width:600px;margin-top:120px}' });
  const { bad } = await measure(page);
  assert.ok(bad.some((b) => b.startsWith('a grid narrower')), bad.join()); assert.ok(bad.some((b) => b.startsWith('empty band')), bad.join());
});

// The floor: the drawing's frame is the window (on a desk) or the room under the bar and above the tabs (on a phone),
// the drawn office spans at least half of one side of it (floor.mjs does not blow a small office up, and on a phone the
// building stands in the upper part, so the sky left round it is meant), and no tag or sign that is seen lies over a
// panel or another tag, or past the window's sides.
for (const [width, height] of SIZES) for (const n of [1, 12]) {
  test(`${n} agent${n > 1 ? 's' : ''} at ${width}x${height}: the floor fills the screen and nothing lies over anything`, skip, async (t) => {
    const p = makeProject(n, (i) => DOES[(i - 1) % DOES.length]); session(p); asked(p);
    for (let i = 1; i <= n; i++) run(p, `helper-${i}`);
    const phone = width <= 600, o = await open(t, p, width, height, phone ? '#floor' : ''), { page } = o;
    await o.shot(`floor-${width}-${n}`);
    const g = await page.evaluate(() => {
      const rc = (e) => e.getBoundingClientRect(), seen = (e) => rc(e).width > 0 && rc(e).height > 0 && getComputedStyle(e).visibility !== 'hidden' && !e.matches('.gone,.off');
      const q = (s) => [...document.querySelectorAll(s)].filter(seen), hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
      const phone = innerWidth <= 600, panels = q(phone ? '#top,.chips,.tabs' : '#top,#slab,#strip,.zoom'), tags = q('#tags .tag'), over = [];
      tags.forEach((a, i) => {
        if (rc(a).left < -1 || rc(a).right > innerWidth + 1) over.push(a.textContent + ' past the side');
        for (const p of panels) if (hit(rc(a), rc(p))) over.push(a.textContent + ' on ' + (p.id || p.className));
        for (const b of tags.slice(i + 1)) if (hit(rc(a), rc(b))) over.push(a.textContent + ' on ' + b.textContent);
      });
      const svg = document.querySelector('#scene'), F = rc(svg), D = svg.getBBox(), m = svg.getScreenCTM();
      const bar = phone ? [rc(document.querySelector('#top')).bottom, rc(document.querySelector('.tabs')).top] : [0, innerHeight];
      return { over, frame: [F.left, F.top, F.width, F.height], bar, fill: [Math.min(D.width * m.a, F.width) / F.width, Math.min(D.height * m.d, F.height) / F.height], wide: document.documentElement.scrollWidth - innerWidth };
    });
    t.diagnostic(JSON.stringify(g));
    assert.ok(g.wide <= 0, 'wider than the window');
    assert.equal(g.frame[0], 0); assert.equal(g.frame[2], width);
    assert.ok(g.frame[1] <= g.bar[0] + 16 && g.frame[1] + g.frame[3] >= g.bar[1] - 16, 'the floor reaches from the bar to the foot');
    assert.ok(Math.max(...g.fill) >= 0.5, `the office is small in its frame: ${g.fill}`);
    assert.deepEqual(g.over, []); assert.deepEqual(o.errors, []);
  });
}
