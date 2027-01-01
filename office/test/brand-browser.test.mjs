// The name and logo on the page. Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { brandAct } from '../src/brand.mjs';
import { change } from '../src/store.mjs';
import { makeProject, run, session, mainLog, temp } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, { name, logo, welcome = false, width = 1440 } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  if (name) change(p.project, { name });
  if (logo) assert.equal(brandAct(p.project, { a: 'logo', data: logo.toString('base64') }), undefined);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, permissions: ['clipboard-read', 'clipboard-write'] }), page = await context.newPage(), away = [], errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  page.on('request', (r) => { if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) away.push(r.url()); });
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`${origin}/${welcome ? 'welcome' : ''}#k=${computerKey(p.project)}`);
  return { p, page, away, errors };
}
const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, name + '.png') }); };
// pictures made by the browser itself, so that they are real and of a known shape
async function picture(w, h, words) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  await page.setContent(`<body style="margin:0;width:${w}px;height:${h}px;background:#B4432E;color:#fff;font:700 ${Math.round(h * 0.6)}px/${h}px sans-serif;text-align:center;white-space:nowrap">${words}</body>`);
  const bytes = await page.screenshot(); await page.close(); return bytes;
}
// nothing in the bar lies over anything else, and nothing leaves it
const bar = (page) => page.evaluate(() => {
  const top = document.querySelector('#top').getBoundingClientRect();
  const all = [...document.querySelectorAll('#top .brand, #top .said, #top .right')].map((e) => e.getBoundingClientRect()).filter((r) => r.width);
  return { inside: all.every((r) => r.left >= top.left - 0.5 && r.right <= top.right + 0.5 && r.top >= top.top - 0.5 && r.bottom <= top.bottom + 0.5), apart: all.every((r, i) => !i || r.left >= all[i - 1].right - 0.5), page: document.documentElement.scrollWidth <= innerWidth };
});
const whole = { inside: true, apart: true, page: true };

test('no name: Office and no mark', skip, async (t) => {
  const o = await open(t);
  await o.page.waitForSelector('#floor svg', { state: 'attached' }); await o.page.waitForTimeout(1500);
  assert.equal(await o.page.textContent('#top .name'), 'Office');
  assert.equal(await o.page.locator('#top .mark:visible').count(), 0);
  await shot(o.page, 'no-name-1440'); assert.deepEqual(o.errors, []);
});
for (const width of [1440, 390]) {
  test(`letters, a logo, a very long name and a wide logo keep the bar whole at ${width}`, skip, async (t) => {
    const long = 'Harbourside Heating, Cooling and Emergency Drain Cleaning Co';
    for (const [kind, name, logo] of [['letters', 'Maple Street Plumbing'], ['logo', 'Maple Street Plumbing', await picture(128, 128, 'M')], ['long', long], ['wide', long, await picture(900, 90, 'MAPLE STREET PLUMBING')]]) {
      const o = await open(t, { name, logo, width });
      await o.page.waitForSelector(logo ? '#top .mark img' : '#top .mark:not([hidden])');
      await o.page.waitForFunction(() => document.querySelector('#top .said').textContent !== 'Loading');
      assert.equal(await o.page.textContent('#top .name'), name);
      if (!logo) assert.equal(await o.page.textContent('#top .mark'), kind === 'long' ? 'HH' : 'MS');
      else await o.page.waitForFunction(() => document.querySelector('#top .mark img').naturalWidth > 0);
      await o.page.waitForTimeout(400);
      assert.deepEqual(await bar(o.page), whole, kind);
      await shot(o.page, `${kind}-${width}`);
      assert.deepEqual(o.away, []); assert.deepEqual(o.errors, []);
    }
  });
  test(`from the page at ${width}: name, logo, the prompt copied, and the logo taken away`, skip, async (t) => {
    const o = await open(t, { width });
    await o.page.click('[data-brand]');
    await o.page.fill('#brandpop [data-b="name"]', 'Maple Street Plumbing');
    await o.page.click('#brandpop [data-b="save"]');
    await o.page.waitForFunction(() => document.querySelector('#top .name').textContent === 'Maple Street Plumbing');
    await o.page.setInputFiles('#brandpop [data-b="file"]', { name: 'x.png', mimeType: 'image/png', buffer: Buffer.from('<svg/>') });
    await o.page.getByText('A logo has to be a png, jpg or webp file.').waitFor();
    await o.page.setInputFiles('#brandpop [data-b="file"]', { name: 'x.png', mimeType: 'image/png', buffer: await picture(128, 128, 'M') });
    await o.page.waitForSelector('#top .mark img');
    await o.page.click('#brandpop summary');
    await o.page.fill('#brandpop [data-b="work"]', 'plumbing'); await o.page.fill('#brandpop [data-b="colours"]', 'brick red and cream');
    await o.page.click('#brandpop [data-b="copy"]'); await o.page.getByText('Copied.').waitFor();
    const got = await o.page.evaluate(() => navigator.clipboard.readText());
    for (const word of ['Maple Street Plumbing', 'plumbing', 'brick red and cream', 'square']) assert.match(got, new RegExp(word));
    assert.equal(await o.page.locator('#brandpop ol li').count(), 4);
    assert.doesNotMatch(await o.page.textContent('#brandpop'), /free/i);
    await shot(o.page, `dialog-${width}`);
    await o.page.click('#brandpop [data-b="remove"]');
    await o.page.waitForSelector('#top .mark img', { state: 'detached' });
    assert.equal(await o.page.textContent('#top .mark'), 'MS');
    await o.page.keyboard.press('Escape');
    assert.equal(await o.page.locator('#brandpop').count(), 0);
    assert.ok(await o.page.evaluate(() => document.activeElement.hasAttribute('data-brand')));
    assert.deepEqual(o.away, []); assert.deepEqual(o.errors.filter((e) => !/400/.test(e)), []);
  });
}
test('the welcome offers it once the office stands, and it can be skipped', skip, async (t) => {
  const o = await open(t, { welcome: true });
  for (const a of ['next', 'yes', 'skipwork', 'skipsee']) await o.page.click(`[data-a="${a}"]`);
  assert.equal(await o.page.locator('#brandq [data-b="name"]:visible').count(), 0);
  await o.page.click('[data-a="open"]');
  await o.page.click('#brandfold > summary');
  await o.page.fill('#brandq [data-b="name"]', 'Maple Street Plumbing'); await o.page.waitForTimeout(1500);
  assert.equal(await o.page.inputValue('#brandq [data-b="name"]'), 'Maple Street Plumbing', 'kept while the page reads again');
  await shot(o.page, 'welcome-1440');
  await o.page.click('#brandq [data-b="skip"]');
  await o.page.locator('#brandq [data-b="name"]').waitFor({ state: 'hidden' });
  await o.page.click('[data-a="done"]'); await o.page.waitForSelector('#top .name');
  assert.deepEqual(o.errors, []);
});
// a see-through picture with its mark in one colour, made by the browser
async function cut(colour) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const page = await browser.newPage({ viewport: { width: 128, height: 128 } });
  await page.setContent(`<body style="margin:0;background:transparent;color:${colour};font:800 110px/128px sans-serif;text-align:center">M</body>`);
  const bytes = await page.screenshot({ omitBackground: true }); await page.close(); return bytes;
}
test('no plate behind a logo: only a dark one is given a soft light edge, never a box', skip, async (t) => {
  for (const [kind, logo, edge] of [['dark', await cut('#14163A'), true], ['light', await cut('#FFF6D8'), false], ['with its own ground', await picture(128, 128, 'M'), false]]) {
    const o = await open(t, { name: 'Maple Street Plumbing', logo });
    await o.page.waitForFunction(() => document.querySelector('#top .mark img')?.naturalWidth > 0); await o.page.waitForTimeout(600);
    const got = await o.page.evaluate(() => { const m = getComputedStyle(document.querySelector('#top .mark')), i = getComputedStyle(document.querySelector('#top .mark img'));
      return [m.backgroundColor, m.backgroundImage, m.boxShadow, m.borderTopWidth, i.backgroundColor, i.filter.includes('drop-shadow')]; });
    assert.deepEqual(got, ['rgba(0, 0, 0, 0)', 'none', 'none', '0px', 'rgba(0, 0, 0, 0)', edge], kind);
  }
});
test('the words for making a logo ask for a see-through background', () => {
  const js = fs.readFileSync(new URL('../src/brand.js', import.meta.url), 'utf8');
  assert.match(js, /square, on a see-through \(transparent\) background/); assert.doesNotMatch(js, /plain background/);
});
