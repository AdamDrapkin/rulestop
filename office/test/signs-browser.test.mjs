// Signs, moving in on a person, the notice and no covering, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, mainLog, DOES, fail, halt, end } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(async () => (await browser)?.close());
const chrome = () => (browser ||= import(lib).then((m) => m.default.chromium.launch()));
async function open(t, p, { width = 1440, height = 900, hash = '', more = {}, init } = {}) {
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await (await chrome()).newContext({ viewport: { width, height }, ...more });
  t.after(() => context.close());
  const page = await context.newPage();
  if (init) await context.addInitScript(init);
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  if (hash) await page.evaluate((h) => { location.hash = h; }, hash);
  await page.waitForTimeout(400);
  return { page };
}
function trouble() {
  const p = makeProject(5); session(p); asked(p);
  for (let i = 1; i <= 5; i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  fail(p, 'helper-3'); halt(p, 'helper-4');
  return p;
}
const vb = (page) => page.evaluate(() => document.querySelector('#scene').getAttribute('viewBox'));
// where the person and the card are on the screen. The person is every shape of their figure and their arms, never the
// shadow on the floor: that one leans and stretches with the sun, so it says nothing about where they are.
const spot = (page, key) => page.evaluate((k) => {
  const at = [...document.querySelectorAll(`#scene [data-agent-id="${k}"] :is([data-fig], .arms) :not(.cast, g)`)].map((e) => e.getBoundingClientRect()).filter((r) => r.width || r.height);
  const c = document.querySelector('#pop>div').getBoundingClientRect();
  const person = { l: Math.min(...at.map((r) => r.left)), r: Math.max(...at.map((r) => r.right)), t: Math.min(...at.map((r) => r.top)), b: Math.max(...at.map((r) => r.bottom)) };
  return { person, card: { l: c.left, r: c.right, t: c.top, b: c.bottom }, text: document.querySelector('#pop').textContent };
}, key);
// the same four hours on every run, winter in Tokyo: a low morning sun, noon, the afternoon and night
const HOURS = ['08:00', '12:00', '14:25', '22:00'];
const clock = (hour) => ({ more: { timezoneId: 'America/New_York' }, init: `window.__skyMs=${Date.parse(`2026-12-24T${hour}:00-05:00`)}` });
const apart = (a, b) => a.r <= b.l || b.r <= a.l || a.b <= b.t || b.b <= a.t;
async function movesIn(page, click, key, why, width, height) {
  const home = await vb(page);
  await click();
  await page.waitForTimeout(800);
  const s = await spot(page, key);
  assert.notEqual(await vb(page), home, 'the floor moved in');
  assert.ok(+(await vb(page)).split(' ')[2] < +home.split(' ')[2], 'closer');
  assert.ok(apart(s.person, s.card), 'the card covers them ' + JSON.stringify(s));
  assert.ok(s.person.l >= 0 && s.person.r <= width && s.person.t >= 0 && s.person.b <= height, JSON.stringify(s.person));
  assert.ok(s.card.l >= 0 && s.card.r <= width && s.card.t >= 0 && s.card.b <= height, JSON.stringify(s.card));
  assert.match(s.text, why);
  return home;
}
// the tests of this file share one browser and run side by side: each has its own office, server and context
test.describe('side by side', { concurrency: 3 }, () => {
for (const hour of HOURS) test(`3 at ${hour}: a person on the floor, a line under Needs you and one under Stopped: the floor moves in, the card beside, Escape goes back`, skip, async (t) => {
  const { page } = await open(t, trouble(), clock(hour));
  for (const [click, key, why] of [
    [() => page.click('#needs [data-card]'), ':main', /WhyClaude Code asked you a question/],
    [() => page.click('#slab [data-p="stopped"] li[data-card="p:helper-3"]'), 'helper-3', /WhyAn error ended its turn/],
    [async () => { await page.focus('g[data-who="helper-4"]'); await page.keyboard.press('Enter'); }, 'helper-4', /WhyYou stopped it/],
    [() => page.click('.tag.sg[data-card="p:helper-2"]'), 'helper-2', /WhyNo word since (\w+ \d+, )?\d\d:\d\d/],
  ]) {
    const home = await movesIn(page, click, key, why, 1440, 900);
    await page.keyboard.press('Escape');
    await page.waitForFunction((h) => document.querySelector('#scene').getAttribute('viewBox') === h && document.querySelector('#pop').hidden, home, { timeout: 5000 });
  }
});
for (const hour of HOURS) test(`3 at ${hour}: on the phone, from the office page: to the floor and back with Close`, skip, async (t) => {
  const { page } = await open(t, trouble(), { width: 390, height: 844, ...clock(hour) });
  await movesIn(page, () => page.click('#needs [data-card]'), ':main', /asked you a question/, 390, 844);
  await page.click('#pop .x');
  await page.waitForFunction(() => !document.documentElement.classList.contains('floor') && document.querySelector('#pop').hidden);
});
test('with reduced motion there is no glide', skip, async (t) => {
  const { page } = await open(t, trouble(), { more: { reducedMotion: 'reduce' } });
  const home = await vb(page);
  const at = await page.evaluate(() => { document.querySelector('#needs [data-card]').click(); return document.querySelector('#scene').getAttribute('viewBox'); });
  assert.notEqual(at, home);
  await page.waitForTimeout(600); assert.equal(await vb(page), at);
  assert.equal(await page.evaluate(() => { document.querySelector('#pop .x').click(); return document.querySelector('#scene').getAttribute('viewBox'); }), home);
});
// a stand-in for the computer's notices: nothing is really shown
const fake = () => { window.shown = []; window.asks = 0; let perm = 'default'; window.Notification = class { constructor(t, o) { window.shown.push(t + ' ' + (o?.body || '')); } static get permission() { return perm; } static async requestPermission() { window.asks++; perm = 'granted'; return perm; } };
  window.away = false; document.hasFocus = () => !window.away; };
test('a notice only when switched on, asked for on that click, when someone starts needing you and the page is not in front', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1');
  const { page } = await open(t, p, { init: fake });
  const get = () => page.evaluate(() => ({ asks: window.asks, shown: window.shown }));
  const waits = async (n) => { if (n) asked(p); else mainLog(p); await page.waitForFunction((v) => !!document.querySelector('#needs') === v, n); };
  await page.evaluate(() => { window.away = true; });
  await waits(true); assert.deepEqual(await get(), { asks: 0, shown: [] });
  await waits(false); await page.click('#notify');
  assert.equal(await page.getAttribute('#notify', 'aria-pressed'), 'true');
  await waits(true); assert.deepEqual(await get(), { asks: 1, shown: ['Office Someone needs you.'] });
  await waits(false); await page.evaluate(() => { window.away = false; });
  await waits(true); assert.equal((await get()).shown.length, 1);
  await waits(false); await page.click('#notify'); await page.evaluate(() => { window.away = true; });
  await waits(true); assert.equal((await get()).shown.length, 1);
});
// every third job is in trouble, three of them in one room
function crowd(n) {
  const p = makeProject(n, (i) => DOES[i <= 3 ? 0 : (i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= n; i++) { const k = i <= 3 ? i - 1 : i % 3 === 0 ? i % 9 / 3 : -1; run(p, `helper-${i}`, k === 2 ? { ageSec: 25 * 60 } : {}); if (k === 0) fail(p, `helper-${i}`); if (k === 1) halt(p, `helper-${i}`); }
  return p;
}
const clashes = (page) => page.evaluate(() => {
  const rc = (e) => e.getBoundingClientRect(), hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const signs = [...document.querySelectorAll('#tags .tag.sg:not(.gone)')].filter((e) => rc(e).width), others = [...document.querySelectorAll('#tags .tag.rt:not(.gone), #tags .tag.at, #scene .head')].filter((e) => rc(e).width);
  const bad = [];
  signs.forEach((s, i) => { signs.slice(i + 1).forEach((o) => { if (hit(rc(s), rc(o))) bad.push(s.textContent + ' / ' + o.textContent); }); if (others.some((o) => hit(rc(s), rc(o)))) bad.push(s.textContent + ' on ' + others.find((o) => hit(rc(s), rc(o))).outerHTML.slice(0, 40)); });
  return { n: signs.reduce((n, e) => n + (+(e.textContent.match(/^(\d+) needs? (?:a look|you)/) || [0, 1])[1]), 0), bad };
});
for (const n of [7, 12, 40]) for (const [width, height, hash] of [[1440, 900, ''], [390, 844, '#floor']]) {
  test(`${n} people at ${width}: no sign covers another, a head or a room's name`, skip, async (t) => {
    const { page } = await open(t, crowd(n), { width, height, hash });
    await page.waitForTimeout(500);
    const got = await clashes(page);
    assert.ok(got.n >= 4, String(got.n));
    assert.deepEqual(got.bad, []);
  });
}
});
