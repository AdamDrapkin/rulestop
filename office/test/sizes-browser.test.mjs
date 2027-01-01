// The phone page takes its sizes from the screen: every phone, upright, sideways and folded, with and without the browser's own bar.
// Measured by the boxes of the real parts against the visible screen. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, DOES, fail } from './make.mjs';
import { noWebKit } from './engines.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
const safari = { skip: noWebKit, timeout: 120e3 };
const shots = process.env.OFFICE_SHOTS; // a folder for pictures, when wanted
const browsers = {};
test.after(() => Promise.all(Object.values(browsers).map((b) => b.close())));
const launch = async (kind) => (browsers[kind] ||= await (await import(lib)).default[kind].launch());

const CHROMIUM = { s24: [360, 780], a55: [480, 1040], flip: [360, 764], flipcover: [474, 448], foldcover: [360, 764], foldopen: [984, 1016], foldopenwide: [1028, 876], px7: [412, 839], px10: [360, 732] };
const WEBKIT = { se: [320, 568], ip13: [390, 664], mini: [375, 629], promax: [430, 740] };
const UPRIGHT = { small: [320, 560], tall: [480, 960] };
const SIDEWAYS = { s24side: [780, 360], a55side: [1040, 480], px10side: [756, 308], side560: [560, 320], side960: [960, 480], ip13side: [750, 342] };
const SHORTER = ['s24', 'a55', 'flip', 'foldcover', 'px7', 'px10', 'ip13', 'mini', 'promax'];

async function open(t, kind, [width, height], p, hash = '') {
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); }); // before the browser: a launch that fails must not leave the server holding the run open
  const context = await (await launch(kind)).newContext({ viewport: { width, height }, hasTouch: true, ...(kind === 'chromium' ? { isMobile: true } : {}) }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' });
  if (hash) await page.evaluate((h) => { location.hash = h; }, hash);
  await page.waitForTimeout(700);
  return page;
}
function office(n) {
  const p = makeProject(n, (i) => DOES[(i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= Math.min(n, 12); i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  fail(p, 'helper-3');
  return p;
}
// every part that must be seen: inside the screen, over no other part, stretched to the sides
const measure = (page, floor) => page.evaluate((floor) => {
  const W = innerWidth, H = innerHeight, out = [];
  const q = (s) => [...document.querySelectorAll(s)].filter((e) => e.getBoundingClientRect().width && getComputedStyle(e).visibility !== 'hidden');
  const box = (s) => q(s)[0]?.getBoundingClientRect();
  const inside = (name, r, scrolls) => { if (!r) return out.push(name + ' missing'); if (r.left < -.5 || r.right > W + .5 || (!scrolls && (r.top < -.5 || r.bottom > H + .5))) out.push(`${name} cut ${[r.left, r.right, r.top, r.bottom].map(Math.round)} of ${W}x${H}`); };
  const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  if (document.documentElement.scrollWidth > W) out.push('scrolls sideways ' + document.documentElement.scrollWidth);
  const top = box('#top'), tabs = box('.tabs');
  inside('name bar', top); inside('bottom bar', tabs);
  for (const a of q('.tabs a')) inside('tab ' + a.textContent, a.getBoundingClientRect());
  if (top && tabs && hit(top, tabs)) out.push('bar over bar');
  const rail = tabs && tabs.height > tabs.width, far = rail ? tabs.left : W;
  if (top && (top.left > 24 || W - top.right > 24)) out.push('strip beside the name bar ' + [top.left, W - top.right].map(Math.round));
  if (floor) {
    const chips = box('.chips'), world = box('#world');
    inside('room buttons', chips);
    inside('room button', box('.chips button'));
    if (chips && tabs && hit(chips, tabs)) out.push('room buttons under the bar');
    if (chips && top && hit(chips, top)) out.push('room buttons under the name bar');
    inside('floor', world);
    if (world && chips && top && (world.top < top.bottom - 1 || world.bottom > chips.top + 1 || world.right > far + 1)) out.push('floor under a panel ' + [world.top, world.bottom, world.right, top.bottom, chips.top, far].map(Math.round));
    for (const t of q('#tags .tag:not(.chip1)')) { const r = t.getBoundingClientRect(); if (chips && hit(r, chips) || tabs && hit(r, tabs) || top && hit(r, top)) out.push('sign on a panel: ' + t.textContent); }
  } else {
    for (const s of ['#slab', '.biz', '.paper', '.sentence']) for (const e of q(s)) inside(s, e.getBoundingClientRect(), true);
    const slab = box('#slab'); if (slab && (slab.left > 24 || far - slab.right > 24)) out.push('strip beside the panels ' + [slab.left, far - slab.right].map(Math.round));
    const first = box('.paper'); if (first && first.top > H - 40) out.push('nothing but the small floor on the first screen ' + Math.round(first.top));
  }
  return out;
}, floor);

const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, name + '.png') }); };
const APPLE = { ...WEBKIT, ip13side: SIDEWAYS.ip13side };
// Apple's screen sizes are measured in Chromium too, so that they are still checked where there is no WebKit. That is not Safari's engine.
async function fits(t, kind, sizes) {
    const wrong = [];
    for (const [name, size] of Object.entries(sizes)) {
      const p = office(9);
      for (const hash of ['', '#floor']) {
        const page = await open(t, kind, size, p, hash), floor = hash === '#floor', tag = `${name} ${floor ? 'floor' : 'office'}`;
        const say = async (when) => wrong.push(...(await measure(page, floor)).map((w) => `${tag}${when}: ${w}`));
        await say(''); await shot(page, `${kind}-${name}-${floor ? 'floor' : 'office'}`);
        if (SHORTER.includes(name)) { // the browser shows its own bar, then hides it
          await page.setViewportSize({ width: size[0], height: size[1] - 130 }); await page.waitForTimeout(300); await say(', browser bar shown');
          await page.setViewportSize({ width: size[0], height: size[1] }); await page.waitForTimeout(300); await say(', browser bar gone');
        }
        await page.context().close();
      }
    }
    assert.deepEqual(wrong, []);
}
test('every phone size fits, chromium', skip, (t) => fits(t, 'chromium', { ...CHROMIUM, ...UPRIGHT, ...SIDEWAYS }));
test("every phone size fits, Apple's sizes in chromium", skip, (t) => fits(t, 'chromium', APPLE));
test('every phone size fits, webkit', safari, (t) => fits(t, 'webkit', APPLE));
test('a card opened on a short or sideways phone stands whole on the screen, and a room button moves the view', skip, async (t) => {
  for (const size of [[320, 560], [360, 650], [780, 360], [756, 308], [984, 1016]]) {
    const page = await open(t, 'chromium', size, office(9), '#floor');
    const view = () => page.evaluate(() => document.querySelector('#scene').getAttribute('viewBox'));
    const was = await view(); await page.click('.chips button >> nth=0'); assert.notEqual(await view(), was, `${size}`);
    await page.evaluate(() => { location.hash = ''; }); await page.waitForTimeout(300);
    await page.click('#needs [data-card]'); await page.waitForTimeout(700);
    const got = await page.evaluate(() => { const c = document.querySelector('#pop>div').getBoundingClientRect(), e = document.querySelector('#scene [data-agent-id=":main"] .cast').getBoundingClientRect(), x = e.x + e.width / 2, y = e.y;
      return { card: [c.left, c.top, c.right, c.bottom], W: innerWidth, H: innerHeight, person: [x, y], under: x > c.left && x < c.right && y > c.top && y < c.bottom }; });
    assert.ok(got.card[0] >= 0 && got.card[1] >= 0 && got.card[2] <= got.W && got.card[3] <= got.H, `${size} card ${JSON.stringify(got)}`);
    assert.ok(!got.under && got.person[0] > 0 && got.person[0] < got.W && got.person[1] > 50 && got.person[1] < got.H, `${size} person ${JSON.stringify(got)}`);
    await shot(page, `card-${size.join('x')}`);
    await page.context().close();
  }
});
test('two fingers zoom the phone floor, so that 40 agents can be read', skip, async (t) => {
  const page = await open(t, 'chromium', [360, 780], office(40), '#floor');
  const wide = () => page.evaluate(() => +document.querySelector('#scene').getAttribute('viewBox').split(' ')[2]);
  const before = await wide();
  await page.evaluate(() => {
    const at = (type, id, x) => (type === 'pointerdown' ? document.querySelector('#floor') : window).dispatchEvent(new PointerEvent(type, { pointerId: id, pointerType: 'touch', clientX: x, clientY: 400, bubbles: true }));
    at('pointerdown', 1, 140); at('pointerdown', 2, 220); at('pointermove', 1, 100); at('pointermove', 2, 260); at('pointerup', 1, 100); at('pointerup', 2, 260);
  });
  assert.ok(await wide() < before * .6, `${before} to ${await wide()}`);
});
