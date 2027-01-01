// A city by name: looked up in the list that ships with the office, by the office program; the name is not kept and not sent.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { settings, change } from '../src/store.mjs';
import { findCity, skyOf } from '../src/sky.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const file = JSON.parse(fs.readFileSync(new URL('../assets/cities.json', import.meta.url), 'utf8')), labels = (t) => findCity(t).map((c) => c.label);
test('the list names its source and licence, and every row is a name, a known state or country, and a rounded place', () => {
  assert.match(file.source, /geonames\.org/); assert.match(file.licence, /CC BY 4\.0/);
  assert.ok(file.us.length > 15000 && file.world.length > 4000, `${file.us.length} ${file.world.length}`);
  const bad = [];
  for (const [rows, names] of [[file.us, file.states], [file.world, file.countries]]) for (const r of rows) {
    const [name, code, lat, lon, more] = r.split('|');
    if (!name || !names[code] || more !== undefined || !/^-?\d+\.\d$/.test(lat) || !/^-?\d+\.\d$/.test(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) bad.push(r);
  }
  assert.deepEqual(bad, []);
  assert.equal(new Set(file.us.map((r) => r.split('|')[1])).size, Object.keys(file.states).length, 'every state has a town');
});
test('Houston is Houston, Texas first; two towns of one name are both offered with their state', () => {
  assert.equal(labels('Houston')[0], 'Houston, Texas'); assert.equal(labels('  hOUSTON ')[0], 'Houston, Texas');
  for (const [typed, want] of [['Portland', ['Portland, Oregon', 'Portland, Maine']], ['Springfield', ['Springfield, Missouri', 'Springfield, Massachusetts', 'Springfield, Illinois']], ['Paris', ['Paris, Texas', 'Paris, France']]]) for (const w of want) assert.ok(labels(typed).includes(w), `${typed}: ${labels(typed)}`);
  assert.ok(labels('Paris').indexOf('Paris, Texas') < labels('Paris').indexOf('Paris, France'), 'the United States first');
});
test('with its state or country, in letters or words, without accents, by its beginning', () => {
  for (const [typed, want] of [['Portland, Maine', 'Portland, Maine'], ['Portland ME', 'Portland, Maine'], ['paris, france', 'Paris, France'], ['Saint Louis', 'St. Louis, Missouri'], ['New York', 'New York City, New York'], ['sao paulo', 'São Paulo, Brazil'], ['Washington, DC', 'Washington, District of Columbia']]) assert.equal(labels(typed)[0], want, typed);
  for (const none of ['', '  ', ',', '...', 'qqxqqx', '<>']) assert.deepEqual(findCity(none), [], none);
});
test('no two buttons read the same', () => {
  const names = [...new Set([...file.us, ...file.world].map((r) => r.split('|')[0]))], twice = [];
  for (const n of names.filter((_, i) => i % 40 === 0).concat(['Franklin', 'Washington', 'Suzhou', 'Springfield'])) { const l = labels(n); if (new Set(l).size !== l.length) twice.push(n); }
  assert.deepEqual(twice, []);
});
function sky(set) {
  const p = makeProject(1), calls = []; if (set) change(p.project, { sky: set });
  return { p, calls, s: skyOf({ project: p.project, get: async (u) => { calls.push(u); throw new Error('no network'); } }), kept: () => settings(p.project).sky };
}
test('a typed name is told once, not kept and sends nothing', () => {
  const o = sky(); assert.equal(o.s.act({ find: 'Houston' }), true);
  assert.equal(o.s.view().found[0].label, 'Houston, Texas'); assert.equal(o.s.view().found, undefined);
  assert.equal(o.kept(), undefined); assert.deepEqual(o.calls, []);
  const dir = path.join(o.p.project, '.office'), all = fs.existsSync(dir) ? fs.readdirSync(dir, { recursive: true }).filter((f) => fs.statSync(path.join(dir, f)).isFile()) : [];
  for (const f of all) assert.doesNotMatch(fs.readFileSync(path.join(dir, f), 'utf8'), /Houston/);
});
test('a chosen city brings its sun, moon and stars, not the weather; the weather asks with the rounded place alone', async () => {
  const o = sky(), id = findCity('Houston')[0].id;
  assert.equal(o.s.act({ yes: { city: id } }), true);
  assert.deepEqual(o.kept(), { answer: 'yes', place: [29.8, -95.4], city: 'Houston, Texas', on: { sun: true, moon: true, stars: true } });
  assert.equal(o.s.view().city, 'Houston, Texas'); assert.deepEqual(o.calls, []);
  o.s.act({ on: 'weather', value: true }); await new Promise((ok) => setTimeout(ok, 20));
  assert.equal(o.calls[0], 'https://api.weather.gov/points/29.8,-95.4'); assert.doesNotMatch(o.calls.join(), /houston/i);
  o.s.act({ yes: { lat: 40, lon: -100 } }); assert.equal(o.s.view().city, undefined, 'numbers typed later take the name away');
  o.s.act({ yes: { city: id } }); assert.equal(o.kept().on.weather, true, 'a new city keeps the switches');
  o.s.act({ forget: true }); assert.doesNotMatch(JSON.stringify(settings(o.p.project)), /Houston|29\.8/);
});
test('only a city of the list is taken, and with no yes the kept name is not told', () => {
  const o = sky({ city: 'Houston, Texas', place: [29.8, -95.4] });
  for (const city of ['us999999', '', null, 3, {}, '__proto__']) assert.equal(o.s.act({ yes: { city } }), false, String(city));
  assert.equal(o.s.view().city, undefined); assert.equal(o.s.view().place, null);
});

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser; test.after(() => browser?.close());
test('in a browser: type Houston, press Return, press the city: its sun, moon and stars, and nothing leaves', skip, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  for (const welcome of [false, true]) {
    const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1'); const calls = [];
    const srv = await serve({ project: p.project, home: p.home, port: 0, welcome, sky: { get: async (u) => { calls.push(u); throw new Error('no network'); } } }), origin = `http://127.0.0.1:${srv.address().port}`;
    t.after(() => { srv.close(); srv.closeAllConnections(); });
    const page = await browser.newPage(), away = [], errors = []; page.setDefaultTimeout(8000);
    t.after(() => page.close());
    page.on('request', (r) => { if (!r.url().startsWith(origin) && !r.url().startsWith('data:')) away.push(r.url()); }); page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(`${origin}/${welcome ? 'welcome' : ''}#k=${computerKey(p.project)}`);
    if (welcome) for (const a of ['next', 'yes', 'skipwork', 'skipsee', 'open']) await page.click(`[data-a="${a}"]`); else await page.click('[data-sky]');
    if (welcome) await page.click('#skyfold > summary');
    await page.fill('#skycity', 'Atlantis Nowhere'); await page.keyboard.press('Enter'); await page.getByText('No city by that name').waitFor();
    await page.fill('#skycity', 'Portland'); await page.click('[data-s="find"]'); await page.getByRole('button', { name: 'Portland, Maine' }).waitFor(); assert.equal(await page.getByRole('button', { name: 'Portland, Oregon' }).count(), 1);
    await page.fill('#skycity', 'Houston'); await page.keyboard.press('Enter'); await page.getByRole('button', { name: 'Houston, Texas' }).click();
    if (welcome) await page.getByText('Kept: Houston, Texas.').waitFor();
    else { await page.getByText('Your place: Houston, Texas (29.8, -95.4)').waitFor(); await page.waitForFunction(() => window.__skyHome?.lat === 29.8 && window.__skyHome.lon === -95.4); }
    assert.deepEqual(settings(p.project).sky, { answer: 'yes', place: [29.8, -95.4], city: 'Houston, Texas', on: { sun: true, moon: true, stars: true } });
    assert.deepEqual(away, []); assert.deepEqual(calls, []); assert.deepEqual(errors, []);
  }
});
