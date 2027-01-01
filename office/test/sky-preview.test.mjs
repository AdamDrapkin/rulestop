// A preview: one kind of sky at one hour, marked as a preview, on this page alone. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { change, settings } from '../src/store.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 }, shots = process.env.OFFICE_SHOTS;
const PHONE = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true };
let browser; test.after(() => browser?.close());
async function open(t, { more = {}, search = '', sky } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1'); if (sky) change(p.project, { sky });
  const calls = [], srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: async (u) => { calls.push(u); throw new Error('no network'); } } }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, timezoneId: 'America/New_York', ...more }), page = await context.newPage(), away = [], errors = [], posts = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()); if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) away.push(r.url()); }); page.on('pageerror', (e) => errors.push(e.message));
  const go = async (q) => { await page.goto('about:blank'); await page.goto(`${origin}/${q}#k=${computerKey(p.project)}`); await page.waitForSelector('#floor svg', { state: 'attached' }); if (q) await page.waitForSelector('#skypre'); await page.waitForFunction(() => document.body.dataset.tod); };
  await go(search);
  return { p, page, calls, away, errors, posts, go };
}
const seen = (page) => page.evaluate(() => { const up = (s) => { const e = document.querySelector('#lifesky ' + s); return !!e && getComputedStyle(e).display !== 'none'; };
  return { wx: document.querySelector('#lifesky').dataset.wx, falls: [...new Set([...document.querySelectorAll('#lifesky .fall')].map((e) => e.dataset.kind))], sun: up('.sn'), moon: up('.mn'), stars: up('canvas.st') && +document.querySelector('#lifesky canvas.st').dataset.n > 50, fog: getComputedStyle(document.querySelector('#lifefog')).display !== 'none', tod: document.body.dataset.tod, says: document.querySelector('#skypre')?.textContent || '' }; });
const none = { falls: [], sun: false, moon: false, stars: false, fog: false };
const KINDS = [['sun', 12, { ...none, wx: 'plain', sun: true, tod: 'day' }], ['moon', 22, { ...none, wx: 'plain', moon: true, tod: 'night' }], ['stars', 23, { ...none, wx: 'plain', stars: true, tod: 'night' }], ['fog', 12, { ...none, wx: 'fog', fog: true, tod: 'day' }],
  ['rain', 23, { ...none, wx: 'rain', falls: ['rain'], tod: 'night' }], ['heavy-rain', 12, { ...none, wx: 'heavy', falls: ['heavy'], tod: 'day' }], ['snow', 12, { ...none, wx: 'snow', falls: ['snow'], tod: 'day' }], ['thunder', 23, { ...none, wx: 'storm', falls: ['heavy'], tod: 'night' }], ['cloudy', 12, { ...none, wx: 'cloudy', tod: 'day' }]];

test('each kind alone, at its hour, by the address, and marked as a preview', skip, async (t) => {
  const o = await open(t);
  for (const [kind, hour, want] of KINDS) {
    await o.go(`?sky=${kind}&hour=${hour}`);
    const { says, ...got } = await seen(o.page); assert.deepEqual(got, want, kind);
    assert.match(says, /^Preview: .* at (noon|10 pm|11 pm)\. Made up, not your sky now\./, kind); assert.ok(await o.page.locator('#skypre').isVisible());
    if (kind === 'sun' || kind === 'moon') { // it stands free of the mark and of every panel
      const under = await o.page.evaluate((s) => { const a = document.querySelector('#lifesky ' + s).getBoundingClientRect(); return ['#skypre', '#slab', '#strip', '#top'].filter((q) => { const b = document.querySelector(q).getBoundingClientRect(); return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; }); }, kind === 'sun' ? '.sn' : '.mn');
      assert.deepEqual(under, [], kind);
    }
    if (shots) await o.page.screenshot({ path: path.join(shots, `sky-${kind}.png`) });
  }
  assert.deepEqual([o.away, o.calls, o.posts, o.errors], [[], [], [], []]);
});
test('from "The sky" by hand: it shows, keeps and sends nothing, and ends with one press', skip, async (t) => {
  const mine = { answer: 'yes', place: [39.7, -105], on: { moon: true } }, o = await open(t, { sky: mine });
  await o.page.click('[data-sky]'); await o.page.selectOption('#skyhour', '21'); await o.page.click('[data-s="see-snow"]');
  await o.page.getByText('Preview: snow at 9 pm.').waitFor(); assert.equal((await seen(o.page)).wx, 'snow');
  await o.page.getByRole('button', { name: 'End preview' }).click();
  await o.page.waitForSelector('#lifesky[data-wx="plain"]', { state: 'attached' });
  assert.equal(await o.page.locator('#skypre, #lifesky .fall').count(), 0); assert.equal(await o.page.evaluate(() => window.__skyMs), 0);
  assert.deepEqual(settings(o.p.project).sky, mine); assert.ok(!fs.existsSync(path.join(o.p.project, '.office', 'weather.json')));
  assert.deepEqual([o.away, o.calls, o.posts, o.errors], [[], [], [], []]);
});
test('an unknown kind or hour in the address shows no made-up sky, or the kind at its own hour', skip, async (t) => {
  const o = await open(t, { search: '?sky=snow&hour=99' }); assert.match((await seen(o.page)).says, /snow at 2 pm/);
  for (const bad of ['constructor', '%3Cb%3E', '']) { await o.page.evaluate((k) => history.replaceState(null, '', '/?sky=' + k), bad); await o.page.reload(); await o.page.waitForSelector('#lifesky', { state: 'attached' }); await o.page.waitForTimeout(200); assert.equal(await o.page.locator('#skypre').count(), 0, bad); }
  assert.deepEqual(o.errors, []);
});
test('for a person who asked for less motion nothing in the sky moves, whatever the kind', skip, async (t) => {
  const moving = (page) => page.evaluate(() => document.querySelector('#lifesky').getAnimations({ subtree: true }).length);
  const still = await open(t, { more: { reducedMotion: 'reduce' } }), lively = await open(t, { search: '?sky=snow' });
  assert.ok(await moving(lively.page) > 0, 'the measure sees motion where there is some');
  for (const [kind, hour] of KINDS) { await still.go(`?sky=${kind}&hour=${hour}`); assert.equal(await moving(still.page), 0, kind); }
});
test('on a phone: every kind fits, the mark is whole on the screen, and a browser bar that comes and goes redraws nothing', skip, async (t) => {
  const o = await open(t, { more: PHONE });
  for (const kind of ['fog', 'rain', 'snow', 'thunder', 'sun', 'moon']) {
    await o.go(`?sky=${kind}`);
    const b = await o.page.locator('#skypre').boundingBox(); assert.ok(b.x >= 0 && b.x + b.width <= 390 && b.y > 60 && b.y + b.height < 844, kind + JSON.stringify(b));
    assert.equal(await o.page.evaluate(() => document.documentElement.scrollWidth), 390, kind);
    if (kind === 'sun' || kind === 'moon') assert.match((await seen(o.page)).says, /A phone shows the light, not the/);
    if (shots) await o.page.screenshot({ path: path.join(shots, `sky-phone-${kind}.png`) });
  }
  await o.go('?sky=rain'); await o.page.evaluate(() => { window.__was = document.querySelector('#lifesky .fall'); });
  for (const height of [734, 844]) { await o.page.setViewportSize({ width: 390, height }); await o.page.waitForTimeout(150); }
  assert.ok(await o.page.evaluate(() => window.__was.isConnected), 'the same drops are still there');
  await o.page.setViewportSize({ width: 844, height: 390 }); await o.page.waitForFunction(() => !window.__was.isConnected);
});
