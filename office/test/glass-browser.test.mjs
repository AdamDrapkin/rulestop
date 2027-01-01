// The panels are clear glass over the sky: in six skies their colour stays near the sky behind, and the words keep
// 4.5 to 1 in the drawn page with the lightest, the darkest and the loudest thing behind them.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, run, session, mainLog, asked, fail } from './make.mjs';
import { faint } from './faint.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
// name, the preview's sky, its hour
export const SKIES = [['day', 'sun', 12], ['dusk', 'sun', 16], ['night', 'sun', 22], ['rain', 'rain', 14], ['fog', 'fog', 8], ['snow', 'snow', 14]];
async function open(t, kind, hour, width = 1440) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(4); session(p); mainLog(p); asked(p); run(p, 'helper-1'); run(p, 'helper-2', { ageSec: 25 * 60 }); fail(p, 'helper-3');
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, timezoneId: 'America/New_York' }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  // one winter day for every run. Only the date is held: the page's own timers and its record of what was opened stay
  await context.addInitScript(() => { const Real = Date, at = Real.parse('2026-12-21T12:00:00-05:00');
    window.Date = class extends Real { constructor(...a) { super(...(a.length ? a : [at])); } static now() { return at; } }; });
  await page.goto(`${origin}/?sky=${kind}&hour=${hour}#k=${computerKey(p.project)}`);
  await page.waitForSelector(`#lifesky[data-wx="${kind === 'sun' ? 'plain' : kind}"]`, { state: 'attached' });
  await page.waitForSelector('#slab h2');
  await page.addStyleTag({ content: '#skypre,#moontip{display:none!important}*{animation:none!important;transition:none!important}' });
  return page;
}
// the picture of the page, read back inside the page: for each box the mean colour, and every pixel's row by row
const read = async (page, boxes) => {
  const png = (await page.screenshot()).toString('base64');
  return page.evaluate(async ({ png, boxes }) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
    return boxes.map(([l, t, w, h]) => {
      const d = x.getImageData(l, t, w, h).data, mean = [0, 0, 0]; let low = null, high = null, lo = 1e9, hi = -1;
      for (let i = 0; i < d.length; i += 4) { const y = .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]; for (let k = 0; k < 3; k++) mean[k] += d[i + k] / (d.length / 4);
        if (y < lo) { lo = y; low = [d[i], d[i + 1], d[i + 2]]; } if (y > hi) { hi = y; high = [d[i], d[i + 1], d[i + 2]]; } }
      return { mean, low, high };
    });
  }, { png, boxes });
};
const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
// CIELAB, so that "near" is as an eye has it
const lab = (c) => { const [r, g, b] = c.map(lin), f = (v) => (v > 0.008856 ? Math.cbrt(v) : 7.787 * v + 16 / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), y = f(0.2126 * r + 0.7152 * g + 0.0722 * b), z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)]; };
const apart = (a, b) => Math.hypot(...lab(a).map((v, i) => v - lab(b)[i]));
// the inside of each panel, below its lit upper edge and clear of its round corners
const boxes = (page) => page.evaluate(() => ['#top', '#slab', '#strip'].map((s) => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.left + 24), Math.round(r.top + 14), Math.round(r.width - 48), Math.round(r.height - 22)]; }));
const BARE = '#top>*,#slab>*,#strip>*{visibility:hidden!important}';

// The limit: 24 apart in CIELAB (colour difference, 1976). The painted panels of before stood 25 and more from a day sky
// and far more from fog; a light sky takes pale glass, which is a step lighter than a mid sky behind it, so the limit is
// not set tighter than that step needs.
// And the glass is never a dark slab: its lightness (L*) is no more than 18 under the sky's. The painted panels were 19 to 23
// under a clear day sky.
const LIMIT = 24, DARKER = 18;
test('in day, dusk, night, rain, fog and snow each panel stays near the colour of the sky behind it', skip, async (t) => {
  const far = [], seen = [];
  for (const [name, kind, hour] of SKIES) {
    const page = await open(t, kind, hour), at = await boxes(page);
    if (shots) await page.screenshot({ path: path.join(shots, `sky-${name}-1440.png`) });
    const only = await page.addStyleTag({ content: 'body>*:not(#lifesky):not(#lifefog){visibility:hidden!important}' });
    const sky = await read(page, at);
    await only.evaluate((e) => e.remove());
    await page.addStyleTag({ content: BARE + '#floor,#tags,.zoom{visibility:hidden!important}' });
    const glass = await read(page, at);
    glass.forEach((g, i) => { const d = apart(g.mean, sky[i].mean), line = `${name} ${['bar', 'side', 'strip'][i]} ${d.toFixed(1)} glass ${g.mean.map(Math.round)} sky ${sky[i].mean.map(Math.round)}`; const under = lab(sky[i].mean)[0] - lab(g.mean)[0]; seen.push(`${line} darker ${under.toFixed(1)}`); if (d > LIMIT || under > DARKER) far.push(`${line} darker ${under.toFixed(1)}`); });
  }
  if (process.env.OFFICE_FIGURES) console.log(seen.join('\n'));
  assert.deepEqual(far, []);
});

test('measured in the drawn page: the words keep 4.5 to 1 with white, black, yellow or cyan behind the glass', skip, async (t) => {
  const low = [], least = {};
  for (const [name, kind, hour] of SKIES) {
    const page = await open(t, kind, hour), at = await boxes(page);
    const ink = await page.evaluate(() => ['.name', '.meta'].map((s) => { const e = document.querySelector('#top ' + s) || document.querySelector('#slab ' + s) || document.querySelector('#strip ' + s); return getComputedStyle(e).color.match(/[\d.]+/g).map(Number); }));
    await page.addStyleTag({ content: BARE + '#behind{position:fixed;inset:0;z-index:3;visibility:visible}' });
    await page.evaluate(() => { const d = document.createElement('div'); d.id = 'behind'; document.body.appendChild(d); });
    for (const under of ['#fff', '#000', '#ff0', '#0ff']) {
      await page.evaluate((c) => { document.getElementById('behind').style.background = c; }, under);
      (await read(page, at)).forEach((g, i) => {
        for (const bg of [g.low, g.high]) for (const c of ink) {
          const a = c[3] ?? 1, r = ratio(bg.map((v, k) => c[k] * a + v * (1 - a)), bg);
          least[name] = Math.min(least[name] ?? 99, r);
          if (r < 4.5) low.push(`${name} ${['bar', 'side', 'strip'][i]} over ${under}: ${r.toFixed(2)} on ${bg}`);
        }
      });
    }
  }
  if (process.env.OFFICE_FIGURES) console.log(JSON.stringify(least));
  assert.deepEqual(low, []);
});

test('under a fog, snow or cloud sky, on a computer and a phone, every word on the panels and the dashboard reads', skip, async (t) => {
  const low = [];
  for (const [kind, hour] of [['fog', 8], ['snow', 14], ['cloudy', 14], ['fog', 22]]) for (const width of [1440, 390]) {
    const page = await open(t, kind, hour, width);
    assert.equal(await page.evaluate(() => document.documentElement.dataset.sky), 'light');
    const got = await faint(page); assert.ok(got.words > 15, String(got.words)); low.push(...got.low.map((l) => `${kind} ${width}: ${l}`));
    await page.click(width < 600 ? '.scroll [data-records]' : '#top [data-records]'); await page.waitForSelector('#rec');
    low.push(...(await faint(page)).low.map((l) => `${kind} ${width} dashboard: ${l}`));
    if (shots) await page.screenshot({ path: path.join(shots, `dashboard-${kind}-${hour}-${width}.png`) });
  }
  assert.deepEqual(low, []);
});

// Search stays a deep glass under a light sky, so the ring round what has the keyboard must not be the light page's dark one
test('under a light sky the ring round what has the keyboard in Search shows, 3 to 1 or more, clear and Solid', skip, async (t) => {
  const low = [], seen = [];
  for (const [kind, hour] of [['fog', 8], ['snow', 14], ['cloudy', 14]]) {
    const page = await open(t, kind, hour);
    assert.equal(await page.evaluate(() => document.documentElement.dataset.sky), 'light', `${kind} ${hour}`);
    await page.locator('[data-search]:visible').focus(); await page.keyboard.press('/');
    await page.waitForSelector('#find:not([hidden])');
    for (const solid of [false, true]) {
      await page.evaluate((s) => { if (s) document.documentElement.dataset.glass = 'solid'; document.querySelector('#find-q').focus(); }, solid);
      for (const [name, sel] of [['box', '#find-q'], ['Close', '#find .find-x']]) {
        if (name === 'Close') await page.keyboard.press('Shift+Tab');
        const at = await page.evaluate((s) => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return { here: document.activeElement === e, left: r.left, mid: Math.round(r.top + r.height / 2) }; }, sel);
        assert.ok(at.here, `${name} has the keyboard`);
        // the ring is 2 px wide and 2 px out from the edge; the glass is read a little further out
        const [ring, glass] = await read(page, [[Math.floor(at.left) - 3, at.mid, 1, 1], [Math.floor(at.left) - 8, at.mid, 1, 1]]);
        const r = ratio(ring.mean, glass.mean), line = `${kind} ${solid ? 'Solid' : 'clear'} ${name}: ${r.toFixed(2)} ring ${ring.mean.map(Math.round)} glass ${glass.mean.map(Math.round)}`;
        seen.push(line); if (r < 3) low.push(line);
        if (shots) await page.screenshot({ path: path.join(shots, `find-ring-${kind}-${solid ? 'solid' : 'clear'}-${name}.png`) });
      }
    }
  }
  if (process.env.OFFICE_FIGURES) console.log(seen.join('\n'));
  assert.deepEqual(low, []);
});
