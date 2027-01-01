// The sky, the glass and the light with nothing typed: they follow the computer's own clock, and the words on every panel keep
// 4.5 to 1 at each hour. The first tests need no browser; the last ones run only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import vm from 'node:vm';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, run, session, mainLog, asked, fail } from './make.mjs';
import { faint } from './faint.mjs';

const read = (f) => fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const light = () => { const window = {}; vm.runInNewContext(read('src/light.js'), { window, document: { getElementById: () => null }, setInterval: () => 0, Date, Math }); return window; };
const HOUR = 3600000, DAYS = ['2026-03-20', '2026-06-21', '2026-09-22', '2026-12-21'];
const lum = (c) => c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
const over = (top, a, under) => under.map((u, i) => top[i] * a + u * (1 - a));
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('the clock alone gives dawn, day, dusk and night, in New York, Sydney and Tokyo', () => {
  const w = light();
  // the zone's offsets in January and July, as a browser gives them
  for (const [name, jan, jul, south] of [['New York', 300, 240, false], ['Sydney', -660, -600, true], ['Tokyo', -540, -540, false]]) {
    const at = w.__zoneHome(jan, jul); assert.equal(at.lat < 0, south, name);
    for (const day of DAYS) {
      const alt = (h) => w.__sunPos(Date.parse(day + 'T00:00:00Z') + h * HOUR + Math.max(jan, jul) * 60000, at.lat, at.lon);
      assert.ok(alt(12).alt > 20, `${name} ${day} noon ${alt(12).alt}`); assert.ok(alt(0).alt < -20, `${name} ${day} midnight`);
      const kinds = new Set(); for (let h = 0; h < 24; h += 0.25) { const p = alt(h); kinds.add(p.alt >= 6 ? 'day' : p.alt < -6 ? 'night' : h < 12 ? 'dawn' : 'dusk'); }
      assert.equal(kinds.size, 4, `${name} ${day}`);
    }
    const summer = (d) => w.__sunPos(Date.parse(d + 'T12:00:00Z') + jan * 60000, at.lat, at.lon).alt;
    assert.equal(summer('2026-12-21') > summer('2026-06-21'), south, name + ': its own summer');
  }
});
// what blur, saturate, contrast and brightness make of one colour behind the glass, each step held to 0..255 as the browser does
const cut = (c) => c.map((v) => Math.max(0, Math.min(255, v)));
const through = (x, v) => { const y = 0.213 * v[0] + 0.715 * v[1] + 0.072 * v[2], sat = cut(v.map((q) => y + x.s * (q - y)));
  return cut(sat.map((q) => (x.c * q + 127.5 * (1 - x.c)) * x.b)); };
test('each hour of four days, in every weather: the words keep 4.5 to 1 on the glass, whatever colour passes behind it', () => {
  const w = light(), at = w.__zoneHome(300, 240), seen = new Set(), low = [];
  const INK = [21, 25, 54], BEHIND = [[255, 255, 255], [0, 0, 0], [255, 255, 0], [0, 255, 255], [255, 0, 255], [255, 0, 0], [0, 0, 255], [0, 255, 0]];
  for (const day of DAYS) for (let h = 0; h < 24; h++) {
    const al = w.__sunPos(Date.parse(day + 'T05:00:00Z') + h * HOUR, at.lat, at.lon).alt, sky = w.__skyAt(al); seen.add(sky.glass.join());
    for (const kind of ['plain', 'clear', 'partly', 'cloudy', 'rain', 'heavy', 'storm', 'snow', 'fog']) {
      const x = w.__glassAt(al, kind), ink = x.light ? INK : [255, 255, 255];
      for (const v of [...BEHIND, [...sky.top], [...sky.foot]]) {
        const bg = over([...x.g], x.a, through(x, v));
        for (const pale of [1, 0.94]) { const r = ratio(over(ink, pale, bg), bg); if (r < 4.5) low.push([day, h, kind, v, pale, r.toFixed(2)].join(' ')); }
      }
    }
    // where the glass cannot be drawn the panels are solid, in the sky's dark colour, with white words
    const r = ratio([255, 255, 255], [...sky.glass]); if (r < 4.5) low.push([day, h, 'solid', r.toFixed(2)].join(' '));
  }
  assert.deepEqual(low.slice(0, 20), []); assert.ok(seen.size > 8, 'the dark colour changes through the day');
});

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser; test.after(() => browser?.close());
async function open(t, { viewport = { width: 1440, height: 900 }, more = {}, at = '2026-12-21T12:00:00-05:00', search = '' } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(4); session(p); mainLog(p); asked(p); run(p, 'helper-1'); run(p, 'helper-2', { ageSec: 25 * 60 }); fail(p, 'helper-3');
  const calls = [], srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: async (u) => { calls.push(u); throw new Error('no network'); } } }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport, timezoneId: 'America/New_York', ...more }), page = await context.newPage(), away = [], errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  page.on('request', (r) => { if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) away.push(r.url()); }); page.on('pageerror', (e) => errors.push(e.message));
  await page.clock.setFixedTime(new Date(at));
  await page.goto(`${origin}/${search}#k=${computerKey(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' }); await page.waitForSelector('#lifesky', { state: 'attached' });
  await page.waitForFunction(() => document.body.hasAttribute('data-tod'));
  return { page, calls, away, errors, p };
}
test('with nothing typed the page has its sky, glass and light, and nobody is asked', skip, async (t) => {
  const o = await open(t), seen = {};
  for (const [name, at] of [['day', '12:00'], ['dusk', '16:45'], ['night', '23:00'], ['dawn', '07:15']]) {
    await o.page.clock.setFixedTime(new Date(`2026-12-21T${at}:00-05:00`)); await o.page.evaluate(() => dispatchEvent(new Event('resize'))); await o.page.evaluate(() => window.__paint());
    seen[name] = await o.page.evaluate(() => ({ tod: document.body.dataset.tod, sky: document.querySelector('#lifesky').style.background, glass: getComputedStyle(document.querySelector('#slab')).backgroundColor, floor: document.querySelector('#gpour0').getAttribute('stop-color') + document.querySelector('#gpour0').getAttribute('stop-opacity') }));
    assert.equal(seen[name].tod, name);
  }
  for (const part of ['sky', 'glass', 'floor']) assert.ok(new Set(Object.values(seen).map((s) => s[part])).size >= 3, part + JSON.stringify(seen));
  assert.equal(await o.page.locator('#lifesky .sn:visible, #lifesky .mn:visible').count(), 0);
  assert.deepEqual(o.away, []); assert.deepEqual(o.calls, []); assert.deepEqual(o.errors, []);
});
for (const [name, set] of [['computer', {}], ['phone', { viewport: { width: 390, height: 844 }, more: { hasTouch: true, isMobile: true } }]]) {
  test(`each hour of a day, on the ${name}: every word on every panel keeps 4.5 to 1`, skip, async (t) => {
    const o = await open(t, set), low = [];
    for (let h = 0; h < 24; h++) {
      await o.page.clock.setFixedTime(new Date(Date.parse('2026-12-21T05:00:00Z') + h * HOUR)); await o.page.evaluate(() => window.__paint());
      const got = await faint(o.page); assert.ok(got.words > 15, String(got.words)); low.push(...got.low.map((l) => `${h}: ${l}`));
    }
    await o.page.click(name === 'phone' ? '.scroll [data-records]' : '#top [data-records]'); await o.page.waitForSelector('#rec');
    for (let h = 0; h < 24; h++) {
      await o.page.clock.setFixedTime(new Date(Date.parse('2026-12-21T05:00:00Z') + h * HOUR)); await o.page.evaluate(() => window.__paint());
      low.push(...(await faint(o.page)).low.map((l) => `dashboard ${h}: ${l}`));
    }
    assert.deepEqual(low, []);
  });
}
