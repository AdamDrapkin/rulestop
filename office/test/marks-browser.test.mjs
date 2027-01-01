// The whole floor on a phone: a room's sign is its mark and number and hides nobody; names and words come with a zoom or a room button.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, DOES, fail } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 };
let browser;
test.after(async () => (await browser)?.close());
const chrome = () => (browser ||= import(lib).then((m) => m.default.chromium.launch()));
function office(n) {
  const p = makeProject(n, (i) => DOES[(i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= Math.min(n, 12); i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  if (n >= 3) fail(p, 'helper-3');
  return p;
}
async function open(t, [width, height], n) {
  const p = office(n), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await (await chrome()).newContext({ viewport: { width, height }, hasTouch: true, isMobile: true });
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' });
  await page.evaluate(() => { location.hash = '#floor'; }); await page.waitForTimeout(800);
  return page;
}
const see = (page) => page.evaluate(() => {
  const rc = (e) => e.getBoundingClientRect(), tags = [...document.querySelectorAll('#tags .tag')];
  const drawn = tags.filter((e) => rc(e).width && getComputedStyle(e).visibility !== 'hidden' && +getComputedStyle(e).opacity > 0);
  const share = (r) => { let hit = 0; for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) { const x = r.left + (i + .5) * r.width / 12, y = r.top + (j + .5) * r.height / 12; if (drawn.some((t) => { const q = rc(t); return x >= q.left && x <= q.right && y >= q.top && y <= q.bottom; })) hit++; } return hit / 144; };
  const people = [...document.querySelectorAll('#scene .ppl')].map(rc).filter((r) => r.width).map(share);
  const world = rc(document.querySelector('#world')), top = rc(document.querySelector('#top')).bottom, low = rc(document.querySelector('.chips')).top;
  const tabs = rc(document.querySelector('.tabs')), right = tabs.height > tabs.width ? tabs.left : innerWidth;
  const wordy = drawn.filter((e) => parseFloat(getComputedStyle(e).fontSize) > 0).map((e) => e.textContent);
  const edge = drawn.filter((e) => { const ring = document.querySelector(`#scene .plate[data-plate="${e.dataset.room}"] .selring`); if (!ring || e.matches('.sg:not(.sg-group)')) return false; const f = rc(ring), x = (f.left + f.right) / 2, y = (f.top + f.bottom) / 2; return x < 0 || x > right || y < top || y > low; }).map((e) => e.textContent);
  return { worst: Math.max(0, ...people), mean: people.reduce((a, b) => a + b, 0) / (people.length || 1), wordy, edge,
    said: tags.filter((e) => getComputedStyle(e).visibility !== 'hidden').map((e) => e.textContent),
    used: Math.max(world.width / right, world.height / (low - top)) };
});
// the tests of this file share one browser and run side by side: each has its own office, server and context
test.describe('side by side', { concurrency: 3 }, () => {
for (const size of [[390, 664], [360, 780], [320, 568], [780, 360], [560, 320]]) {
  test(`the whole floor at ${size.join('x')}: marks only, nobody hidden, the space used; words after a room button`, skip, async (t) => {
    const wrong = [];
    for (const n of [1, 3, 9, 40]) {
      const page = await open(t, size, n), g = await see(page);
      if (g.wordy.length) wrong.push(`${n}: words drawn ${g.wordy}`);
      if (g.mean > .08 || g.worst > .45) wrong.push(`${n}: people covered mean ${Math.round(g.mean * 100)}% worst ${Math.round(g.worst * 100)}%`);
      if (g.used < .75) wrong.push(`${n}: floor uses ${Math.round(g.used * 100)}%`);
      if (!g.said.some((s) => /\d|[a-z]{4}/i.test(s))) wrong.push(`${n}: no words left for a screen reader`);
      if (n === 40) {
        await page.click('.chips button >> nth=0'); await page.waitForTimeout(500);
        const z = await see(page);
        if (!z.wordy.length) wrong.push(`${n}: no words after a room button`);
        if (z.edge.length) wrong.push(`${n}: signs of rooms out of view ${z.edge}`);
      }
      await page.context().close();
    }
    assert.deepEqual(wrong, []);
  });
}
});
