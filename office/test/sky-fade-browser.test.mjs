// A change of weather fades: the old sky lies over the new one and goes. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, { reducedMotion, width = 1440, on = { weather: true, stars: true } } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  change(p.project, { sky: { answer: 'yes', place: [39.7, -105], on } });
  // the reading the office holds, written here as the service would be read
  const weather = (sky, words, when = Date.now()) => fs.writeFileSync(path.join(p.project, '.office/weather.json'), JSON.stringify({ sky, words, at: [39.7, -105], time: new Date(when).toISOString(), from: 'station' }));
  weather('clear', 'Clear');
  const srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: async () => { throw new Error('no network in a test'); } } }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, reducedMotion }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  page.on('pageerror', (e) => errors.push(e.message));
  await context.addInitScript(() => { window.__hidden = false; Object.defineProperty(document, 'hidden', { get: () => window.__hidden }); });
  // the page's clock, moved by hand
  await context.addInitScript(() => { const real = Date.now; window.__later = 0; Date.now = () => real() + window.__later; });
  const go = () => page.goto(`${origin}/#k=${computerKey(p.project)}`);
  await go();
  await page.waitForSelector('#lifesky[data-wx="clear"]', { state: 'attached' });
  const look = () => page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  return { page, weather, look, errors, reload: () => page.reload() };
}
// the fade there is: what the old sky showed and how long it takes
const fading = (page) => page.evaluate(() => { const g = document.querySelector('#lifeghost'), a = g?.getAnimations()[0]; return g && a ? { was: g.dataset.wx, ms: a.effect.getTiming().duration, floorAbove: !!(g.compareDocumentPosition(document.querySelector('#floor')) & Node.DOCUMENT_POSITION_FOLLOWING), all: document.querySelectorAll('#lifeghost').length } : null; });

test('the first sky does not fade; a change lies the old sky over the new for about six seconds, then it is gone', skip, async (t) => {
  for (const width of [1440, 390]) {
    const o = await open(t, { width });
    await o.page.waitForTimeout(600);
    assert.equal(await fading(o.page), null);
    o.weather('rain', 'Light Rain'); await o.look();
    await o.page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
    assert.deepEqual(await fading(o.page), { was: 'clear', ms: 6000, floorAbove: true, all: 1 });
    if (shots) for (const at of [0, 1500, 3000, 4500, 5900]) {
      await o.page.evaluate((ms) => { const a = document.querySelector('#lifeghost').getAnimations()[0]; a.pause(); a.currentTime = ms; }, at);
      await o.page.screenshot({ path: path.join(shots, `fade-${width}-${at}.png`) });
    }
    await o.page.evaluate(() => document.querySelector('#lifeghost').getAnimations()[0].finish());
    await o.page.waitForSelector('#lifeghost', { state: 'detached' });
    assert.deepEqual(o.errors, []);
  }
});
test('less motion: a short plain fade', skip, async (t) => {
  const o = await open(t, { reducedMotion: 'reduce' });
  o.weather('cloudy', 'Cloudy'); await o.look();
  await o.page.waitForSelector('#lifeghost', { state: 'attached' });
  assert.equal((await fading(o.page)).ms, 800);
});
test('while the page is not watched nothing is redrawn, and on coming back the sky that was left fades', skip, async (t) => {
  const o = await open(t);
  await o.page.evaluate(() => { window.__hidden = true; });
  o.weather('snow', 'Snow'); await o.look(); await o.page.evaluate(() => window.dispatchEvent(new Event('resize'))); await o.page.waitForTimeout(800);
  assert.equal(await o.page.getAttribute('#lifesky', 'data-wx'), 'clear');
  await o.page.evaluate(() => { window.__hidden = false; }); await o.look();
  await o.page.waitForSelector('#lifesky[data-wx="snow"]', { state: 'attached' });
  assert.equal((await fading(o.page)).was, 'clear');
});
test('the fog veil comes and goes with the fade', skip, async (t) => {
  const o = await open(t), veil = () => o.page.evaluate(() => [getComputedStyle(document.querySelector('#lifefog')).display, document.querySelector('#lifefog').getAnimations().length, document.querySelectorAll('#lifefogghost').length]);
  await o.page.waitForTimeout(600);
  o.weather('fog', 'Fog'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="fog"]', { state: 'attached' });
  assert.deepEqual(await veil(), ['block', 1, 0]);
  o.weather('clear', 'Clear'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="clear"]', { state: 'attached' });
  assert.deepEqual((await veil()).slice(0, 1).concat((await veil())[2]), ['none', 1]);
  await o.page.evaluate(() => document.querySelector('#lifefogghost').getAnimations()[0].finish());
  await o.page.waitForSelector('#lifefogghost', { state: 'detached' });
});
test('opened again later: the sky last seen comes first, then the fade', skip, async (t) => {
  const o = await open(t);
  await o.page.waitForTimeout(600);
  o.weather('fog', 'Fog'); await o.reload();
  await o.page.waitForSelector('#lifeghost', { state: 'attached' });
  assert.equal((await fading(o.page)).was, 'clear');
  assert.equal(await o.page.getAttribute('#lifesky', 'data-wx'), 'fog');
});
// what lies over the new sky, from the bottom up
const ghosts = (page) => page.evaluate(() => [...document.querySelectorAll('#lifeghost')].map((g) => g.dataset.wx));
test('hours gone by at night, the same colour of sky: the moon and the rest still fade, they do not snap', skip, async (t) => {
  const o = await open(t, { on: { weather: true, stars: true, sun: true, moon: true } }), night = Date.parse('2027-01-10T06:00:00Z'), to = async (when) => { // late evening in Denver
    o.weather('clear', 'Clear', when);
    await o.page.evaluate((ms) => { window.__later += ms - Date.now(); }, when);
    const read = o.page.waitForResponse(/sky\.json/); await o.look(); await read; await o.page.waitForTimeout(300);
  };
  await to(night);
  await o.page.evaluate(() => document.querySelectorAll('#lifeghost').forEach((g) => g.remove()));
  await to(night + 3 * 3600000);
  assert.deepEqual(await ghosts(o.page), ['clear']);
});
test('a second change in the middle of a fade: the first goes on, nothing snaps', skip, async (t) => {
  const o = await open(t);
  await o.page.waitForTimeout(600);
  o.weather('rain', 'Light Rain'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
  o.weather('snow', 'Snow'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="snow"]', { state: 'attached' });
  assert.deepEqual(await ghosts(o.page), ['rain', 'clear']); // the older lies on top, as it was seen
  await o.page.evaluate(() => document.querySelectorAll('#lifeghost').forEach((g) => g.getAnimations()[0].finish()));
  await o.page.waitForSelector('#lifeghost', { state: 'detached' });
});
test('the fog veil turned round in the middle of a fade goes on from where it was', skip, async (t) => {
  const o = await open(t);
  await o.page.waitForTimeout(600);
  const to = async (sky, words) => { o.weather(sky, words); await o.look(); await o.page.waitForSelector(`#lifesky[data-wx="${sky}"]`, { state: 'attached' }); };
  const half = (id) => o.page.evaluate((i) => { const a = document.querySelector(i).getAnimations()[0]; a.pause(); a.currentTime = 3000; }, id);
  const thick = (id) => o.page.evaluate((i) => { const e = document.querySelector(i); e.getAnimations().forEach((a) => { a.pause(); a.currentTime = 0; }); return Number(getComputedStyle(e).opacity); }, id);
  await to('fog', 'Fog'); await half('#lifefog');
  await to('clear', 'Clear'); const going = await thick('#lifefogghost');
  assert.ok(going > 0.3 && going < 0.7, `went from ${going}`);
  await half('#lifefogghost'); // from there, half of the way down
  await to('fog', 'Fog'); const coming = await thick('#lifefog');
  assert.ok(coming > 0.1 && coming < 0.4, `came from ${coming}`);
});
test('the old rain in the fading copy goes on where it was, it does not start over', skip, async (t) => {
  const o = await open(t);
  await o.page.waitForTimeout(600);
  o.weather('rain', 'Light Rain'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="rain"]', { state: 'attached' });
  await o.page.evaluate(() => document.querySelectorAll('#lifeghost').forEach((g) => g.remove()));
  await o.page.evaluate(() => document.querySelector('#lifesky .fall canvas').getAnimations()[0].currentTime = 500500);
  o.weather('fog', 'Fog'); await o.look(); await o.page.waitForSelector('#lifesky[data-wx="fog"]', { state: 'attached' });
  assert.ok(await o.page.evaluate(() => document.querySelector('#lifeghost .fall canvas').getAnimations()[0].currentTime) >= 500500);
});
