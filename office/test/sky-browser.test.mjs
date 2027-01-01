// The sky on the page. Counted: the browser's own place question, every request that leaves, every call to the stand-in service.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, computerKey } from '../src/server.mjs';
import { change, settings } from '../src/store.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());
async function open(t, { sky, welcome = false, viewport = { width: 1440, height: 900 }, words = 'Light Rain', reducedMotion } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  if (sky) change(p.project, { sky });
  const calls = [];
  const get = async (url) => { calls.push(url);
    if (url.includes('/points/')) return { properties: { observationStations: 'stations' } };
    if (url.includes('/alerts/')) return { features: [] };
    if (url === 'stations') return { features: [{ id: 'st', geometry: { coordinates: [-105, 39.7] } }] };
    return { properties: { textDescription: words, temperature: { value: 5 }, timestamp: new Date().toISOString() } }; };
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome, sky: { get } }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport, reducedMotion }), page = await context.newPage(), away = [], errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  page.on('request', (r) => { if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) away.push(r.url()); });
  page.on('pageerror', (e) => errors.push(e.message));
  await context.addInitScript(() => {
    window.__asked = 0; window.__opened = [];
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (ok) => { window.__asked++; ok({ coords: { latitude: 39.7392, longitude: -104.9903 } }); } } });
    window.open = (...a) => { window.__opened.push(a); return null; };
  });
  await page.goto(`${origin}/${welcome ? 'welcome' : ''}#k=${computerKey(p.project)}`);
  return { p, page, calls, away, errors };
}
const asked = (page) => page.evaluate(() => window.__asked);
const Q = 'May the office use your place, so its sky matches yours?';

test('with no yes: no browser question, no request that leaves, no call; the sky is the clock\'s, with no sun, moon, stars or weather', skip, async (t) => {
  for (const sky of [undefined, { answer: 'no' }]) {
    const o = await open(t, { sky });
    await o.page.waitForSelector('#floor svg', { state: 'attached' });
    await o.page.click('[data-sky]');
    await o.page.getByText(Q).waitFor();
    assert.equal(await asked(o.page), 0); assert.deepEqual(o.away, []); assert.deepEqual(o.calls, []);
    assert.equal(await o.page.locator('.fmbtn').count(), 0);
    await o.page.waitForSelector('#lifesky[data-wx="plain"]', { state: 'attached' });
    assert.equal(await o.page.locator('#lifesky .sn:visible, #lifesky .mn:visible, #lifesky .fall, #lifesky canvas.st:visible').count(), 0);
    assert.equal(await o.page.evaluate(() => window.__skyHome), null);
    assert.deepEqual(o.errors, []);
  }
});
test('the browser is asked only after its button is pressed; then each part has its switch, all off', skip, async (t) => {
  const o = await open(t);
  await o.page.click('[data-sky]');
  await o.page.click('[data-s="browser"]');
  await o.page.waitForSelector('[data-s="weather"]');
  assert.equal(await asked(o.page), 1);
  assert.deepEqual(settings(o.p.project).sky.place, [39.7, -105]);
  assert.deepEqual(await o.page.$$eval('#skypop [aria-pressed]', (all) => all.map((b) => b.getAttribute('aria-pressed'))), ['false', 'false', 'false', 'false', 'false']);
  assert.match(await o.page.textContent('#skypop'), /National Weather Service.*your rounded place/s);
  assert.deepEqual(o.calls, []);
  for (const part of ['sun', 'moon', 'stars', 'weather', 'fm']) { await o.page.click(`#skypop [data-s="${part}"]`); await o.page.waitForSelector(`#skypop [data-s="${part}"][aria-pressed="true"]`); }
  await o.page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
  assert.equal(await o.page.locator('#lifesky .mn, #lifesky .sn').count(), 2);
  await o.page.waitForFunction(() => document.body.hasAttribute('data-sun-alt'));
  await o.page.waitForFunction(() => Number(document.querySelector('#lifesky canvas.st').dataset.n) >= 0);
  await o.page.click('#skypop [data-s="forget"]');
  await o.page.getByText(Q).waitFor();
  await o.page.waitForSelector('#lifesky[data-wx="plain"]', { state: 'attached' }); assert.equal(await o.page.locator('#lifesky .sn:visible, #lifesky .mn:visible, #lifesky .fall').count(), 0);
  assert.equal(await o.page.evaluate(() => window.__skyHome), null);
  assert.deepEqual(o.away, []); assert.deepEqual(o.errors, []);
});
test('two numbers typed by hand are a yes', skip, async (t) => {
  const o = await open(t);
  await o.page.click('[data-sky]');
  await o.page.fill('#skylat', '39.7392'); await o.page.fill('#skylon', '-104.9903');
  await o.page.click('[data-s="yes"]');
  await o.page.waitForSelector('[data-s="moon"]');
  assert.deepEqual(settings(o.p.project).sky.place, [39.7, -105]); assert.equal(await asked(o.page), 0);
});
test('typed numbers stay when the page refreshes itself with something new', skip, async (t) => {
  const o = await open(t);
  await o.page.click('[data-sky]');
  await o.page.fill('#skylat', '39.7'); await o.page.fill('#skylon', '-105'); await o.page.focus('[data-s="yes"]');
  change(o.p.project, { sky: { on: { fm: true } } });
  await o.page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await o.page.waitForSelector('#skypop [data-s="fm"][aria-pressed="true"]');
  assert.deepEqual(await o.page.evaluate(() => [document.querySelector('#skylat').value, document.querySelector('#skylon').value]), ['39.7', '-105']);
});
test('sun and moon lie behind the floor, rise on the right, set on the left, never jump', skip, async (t) => {
  const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: { sun: true, moon: true } } });
  await o.page.waitForSelector('#lifesky .mn', { state: 'attached' });
  const got = await o.page.evaluate(() => {
    const z = (s) => +getComputedStyle(document.querySelector(s)).zIndex, jumps = [];
    for (const day of ['2026-12-23', '2027-06-21']) for (const lat of [39.7, 20, 25, 0, -35, 65, 70]) for (const [name, at] of [['sun', window.__sunPos], ['moon', window.moonAt]]) {
      let was = null;
      for (let ms = Date.parse(day + 'T00:00:00Z'), i = 0; i < 288; i++, ms += 600000) {
        const p = at(ms, lat, -105); if (p.alt <= 0) { was = null; continue; }
        const x = window.skyX(p.az, lat, p.alt); if (was !== null && (Math.abs(x - was) > 10 || (lat === 39.7 && x > was + 0.01))) jumps.push([day, lat, name, was, x]); was = x;
      }
    }
    return { back: z('#lifesky') < z('#floor'), east: window.skyX(90, 39.7), west: window.skyX(270, 39.7), jumps };
  });
  assert.ok(got.back); assert.ok(got.east > 50 && got.west < 20, JSON.stringify(got)); assert.deepEqual(got.jumps, []);
});
test('by keyboard: focus stays on the pressed switch, Tab stays inside, Escape goes back to the button', skip, async (t) => {
  const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: {} } }), at = () => o.page.evaluate(() => [document.activeElement.dataset.s || null, !!document.activeElement.closest('#skypop'), document.activeElement.hasAttribute('data-sky')]);
  await o.page.waitForFunction(() => window.skyAsk); await o.page.waitForTimeout(300);
  await o.page.focus('[data-sky]'); await o.page.keyboard.press('Enter'); await o.page.waitForSelector('#skypop [data-s="stars"]');
  await o.page.focus('#skypop [data-s="stars"]'); await o.page.keyboard.press('Enter');
  await o.page.waitForSelector('#skypop [data-s="stars"][aria-pressed="true"]');
  assert.deepEqual(await at(), ['stars', true, false]);
  for (let i = 0; i < 12; i++) { await o.page.keyboard.press('Tab'); assert.equal((await at())[1], true, 'Tab ' + i); }
  await o.page.keyboard.press('Escape');
  assert.deepEqual(await at(), [null, false, true]);
});
test('at night with no weather switched on there are stars, and the moon says what it is', skip, async (t) => {
  const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: { stars: true, moon: true } } });
  await o.page.clock.setFixedTime(new Date('2026-12-23T21:00:00-07:00'));
  await o.page.reload();
  await o.page.waitForFunction(() => Number(document.querySelector('#lifesky canvas.st')?.dataset.n) > 50);
  const b = await o.page.locator('#lifesky .mn').boundingBox();
  await o.page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
  assert.match(await o.page.textContent('#moontip'), /percent lit\..*Full moon today\./);
});
test('a phone has stars and weather but no sun or moon', skip, async (t) => {
  for (const width of [390, 430]) {
    const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: { sun: true, moon: true, stars: true, weather: true } }, viewport: { width, height: 844 }, words: 'Snow' });
    await o.page.waitForSelector('#lifesky[data-wx="snow"]', { state: 'attached' });
    assert.equal(await o.page.locator('#lifesky .sn:visible, #lifesky .mn:visible').count(), 0);
  }
});
test('an open page that hears no more lets the rain go as the sighting ages', skip, async (t) => {
  const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  await o.page.clock.install({ time: new Date() });
  await o.page.reload();
  await o.page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
  await o.page.route('**/sky.json', (r) => r.abort());
  await o.page.clock.fastForward('42:00');
  await o.page.waitForSelector('#lifesky[data-wx="cloudy"]', { state: 'attached' });
});
test('reduced motion stands still', skip, async (t) => {
  const o = await open(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } }, reducedMotion: 'reduce' });
  await o.page.waitForSelector('#lifesky .fall canvas', { state: 'attached' });
  assert.equal(await o.page.$eval('#lifesky .fall canvas', (e) => getComputedStyle(e).animationName), 'none');
});
test('Claude FM: nothing is asked of anyone before the press; a second press offers it again', skip, async (t) => {
  const o = await open(t, { sky: { on: { fm: true } } });
  await o.page.waitForSelector('.fmbtn');
  assert.equal(await o.page.evaluate(() => window.__opened.length), 0); assert.deepEqual(o.away, []);
  await o.page.click('.fmbtn');
  assert.deepEqual(await o.page.evaluate(() => window.__opened), [['https://clau.de/radio', '_blank', 'noopener,noreferrer']]);
  assert.equal(await o.page.textContent('.fmbtn'), 'Open it again');
  assert.deepEqual(o.away, []);
});
test('the welcome asks once, and never after an answer', skip, async (t) => {
  const o = await open(t, { welcome: true });
  for (const a of ['next', 'yes', 'skipwork', 'skipsee', 'open']) await o.page.click(`[data-a="${a}"]`);
  await o.page.click('#skyfold > summary');
  await o.page.getByText(Q).waitFor();
  await o.page.click('[data-s="no"]');
  await o.page.getByText(Q).waitFor({ state: 'detached' });
  assert.equal(await asked(o.page), 0); assert.equal(settings(o.p.project).sky.answer, 'no');
  await o.page.reload(); await o.page.waitForSelector('[data-a="done"]'); await o.page.waitForTimeout(1500);
  assert.equal(await o.page.getByText(Q).count(), 0); assert.deepEqual(o.calls, []); assert.deepEqual(o.errors, []);
});
