// The floor fills the window, nothing lies over the panels, a sign says whose it is, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, DOES, fail, halt } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());
async function open(t, p, width, height, hash = '') {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height } }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  if (hash) await page.evaluate((h) => { location.hash = h; }, hash);
  await page.waitForTimeout(900);
  return page;
}
function crowd(n) {
  const p = makeProject(n, (i) => DOES[i <= 3 ? 0 : (i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= n; i++) { const k = i <= 3 ? i - 1 : i % 3 === 0 ? i % 9 / 3 : -1; run(p, `helper-${i}`, k === 2 ? { ageSec: 25 * 60 } : {}); if (k === 0) fail(p, `helper-${i}`); if (k === 1) halt(p, `helper-${i}`); }
  return p;
}
// every tag and sign that is seen, against the panels; each stem against names and other signs
const look = (page) => page.evaluate(() => {
  const rc = (e) => e.getBoundingClientRect(), seen = (e) => rc(e).width && getComputedStyle(e).visibility !== 'hidden';
  const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const phone = innerWidth <= 600, panels = [...document.querySelectorAll(phone ? '#top,.chips,.tabs' : '#top,#slab,#strip,.zoom')].filter(seen);
  const tags = [...document.querySelectorAll('#tags .tag')].filter(seen), over = [], through = [];
  for (const t of tags) for (const p of panels) if (hit(rc(t), rc(p))) over.push(t.textContent + ' on ' + (p.id || p.className));
  for (const s of tags.filter((t) => t.matches('.sg[data-stem]'))) {
    const len = parseFloat(s.style.getPropertyValue('--len')), ang = parseFloat(s.style.getPropertyValue('--ang')), r = rc(s), x = r.left + r.width / 2, y = r.bottom;
    for (let d = 2; d < len; d += 3) { const px = x - Math.sin(ang) * d, py = y + Math.cos(ang) * d;
      const o = tags.find((t) => t !== s && t.matches('.rt,.at,.sg') && px > rc(t).left + 1 && px < rc(t).right - 1 && py > rc(t).top + 1 && py < rc(t).bottom - 1);
      if (o) { through.push(s.textContent + ' through ' + o.textContent); break; } }
  }
  const f = rc(document.querySelector('#scene')), e = (s) => rc(document.querySelector(s));
  const plain = [...document.querySelectorAll("#tags .sg .sh, .paper .s.need")].filter((e) => getComputedStyle(e).backgroundColor === "rgb(30, 27, 22)").length;
  return { plain, over, through, floor: [f.left, f.top, f.width, f.height], slab: phone ? null : [innerWidth - e('#slab').right, innerHeight - e('#slab').bottom], strip: phone ? null : innerHeight - e('#strip').bottom, signs: tags.filter((t) => t.matches('.sg')).map((t) => t.textContent) };
});
for (const [width, height] of [[1440, 900], [1700, 1000], [2000, 1100]]) {
  test(`at ${width} the floor fills the window and nothing lies over the panels, at home, zoomed, dragged and moved in`, skip, async (t) => {
    const page = await open(t, crowd(12), width, height);
    const good = async (when) => { const g = await look(page); assert.deepEqual(g.floor, [0, 0, width, height], when); assert.deepEqual([g.slab, g.strip], [[16, 16], 16], when); assert.deepEqual(g.over, [], when); assert.deepEqual(g.through, [], when); };
    await good('home');
    for (let i = 0; i < 4; i++) await page.click('.zoom[aria-label="Zoom in"]');
    await good('zoomed');
    await page.mouse.move(400, 400); await page.mouse.down(); await page.mouse.move(800, 600, { steps: 5 }); await page.mouse.up(); await page.waitForTimeout(200);
    await good('dragged');
    await page.click('.zoom[aria-label="Home view"]'); await page.click('#needs [data-card]'); await page.waitForTimeout(700);
    await good('moved in');
  });
}
test('the mouse wheel zooms at the pointer', skip, async (t) => {
  const page = await open(t, crowd(7), 1440, 900);
  const at = () => page.evaluate(() => { const s = document.querySelector('#scene'), p = new DOMPoint(300, 500).matrixTransform(s.getScreenCTM().inverse()); return [p.x, p.y, s.getScreenCTM().a]; });
  const a = await at(); await page.mouse.move(300, 500); await page.mouse.wheel(0, -400); await page.waitForTimeout(200); const b = await at();
  assert.ok(b[2] > a[2] * 1.2, 'closer'); assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) < 1, 'the point under the pointer stayed');
});
for (const [n, width, height, hash] of [[7, 1440, 900, ''], [40, 1440, 900, ''], [40, 390, 844, '#floor']]) {
  test(`${n} people at ${width}: a sign says whose it is, and no stem runs through a name or a sign`, skip, async (t) => {
    const g = await look(await open(t, crowd(n), width, height, hash));
    assert.ok(g.signs.length >= 3, g.signs.join());
    for (const s of g.signs) assert.match(s, /^(helper-\d+|Your main assistant): (needs you|stopped by an error|stopped|silent|finished)$|^\d+ needs? (a look|you)$/);
    assert.deepEqual(g.through, []); assert.deepEqual(g.over, []); assert.equal(g.plain, 0, "each sign has its state's colour");
  });
}
