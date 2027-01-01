import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { CITIES, conditionsFor, showsOf, caption, standInReading, writeSky } from '../cities/cities-weather.mjs';
import { skyOf } from '../src/sky.mjs';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'cw-'));
const city = (id) => CITIES.find((c) => c.id === id);
const NOON = Date.parse('2026-12-24T20:00:00Z');     // noon in San Francisco
const NIGHT = Date.parse('2026-12-25T07:00:00Z');    // 11 p.m.
const SUNSET = Date.parse('2026-12-25T00:45:00Z');   // 4:45 p.m.
const STAND = 'made with a stand-in, not a real reading';
// a stand-in for the service: a forecast that says `words`, and no stations
function service(words, log = []) {
  return async (url) => {
    log.push(url);
    if (url.includes('/points/')) return { properties: { forecastHourly: 'https://api.weather.gov/h', observationStations: 'https://api.weather.gov/s' } };
    if (url.endsWith('/h')) return { properties: { periods: [{ startTime: '2026-12-01T00:00:00Z', endTime: '2027-01-31T00:00:00Z', shortForecast: words, temperature: 54, temperatureUnit: 'F', windSpeed: '5 mph', probabilityOfPrecipitation: { value: 90 } }] } };
    return { features: [] };
  };
}
const points = (log) => log.filter((u) => u.includes('/points/')).length;
const down = (log = []) => async (url) => { log.push(url); throw new Error('refused by the network policy'); };

test('six cities with places and zones', () => {
  assert.deepEqual(CITIES.map((c) => c.id), ['san-francisco', 'houston', 'seattle', 'new-york', 'chicago', 'miami']);
  for (const c of CITIES) { assert.ok(c.name && Math.abs(c.latitude) < 50 && c.longitude < -70); new Intl.DateTimeFormat('en-US', { timeZone: c.timeZone }); }
});

test('asks once an hour for each city', async () => {
  const cacheDir = tmp(), log = [], get = service('Fog', log);
  const a = await conditionsFor(city('san-francisco'), { cacheDir, now: NOON, get });
  const b = await conditionsFor(city('san-francisco'), { cacheDir, now: NOON + 59 * 60000, get });
  assert.equal(points(log), 1); assert.equal(a.standIn, false); assert.equal(b.reading.sky, 'fog'); assert.equal(b.standIn, false);
  await conditionsFor(city('seattle'), { cacheDir, now: NOON, get }); assert.equal(points(log), 2);
  await conditionsFor(city('san-francisco'), { cacheDir, now: NOON + 61 * 60000, get }); assert.equal(points(log), 3);
});

test('a failed ask counts too, and a stand-in says so', async () => {
  const cacheDir = tmp(), log = [], get = down(log);
  const a = await conditionsFor(city('houston'), { cacheDir, now: NOON, get, standIn: 'rain' });
  const b = await conditionsFor(city('houston'), { cacheDir, now: NOON + 60000, get, standIn: 'snow' });
  assert.equal(log.length, 1); assert.equal(a.standIn, true); assert.match(a.why, /refused/);
  assert.equal(a.reading.sky, 'rain'); assert.equal(b.reading.sky, 'snow'); assert.match(b.why, /refused/);
});

test('calls at the same moment ask once', async () => {
  const cacheDir = tmp(), log = [], get = service('Fog', log);
  await Promise.all([1, 2, 3].map(() => conditionsFor(city('miami'), { cacheDir, now: NOON, get })));
  assert.equal(points(log), 1);
});

test('stand-ins are the same each time', () => {
  for (const c of CITIES) assert.deepEqual(standInReading(c, undefined, NOON), standInReading(c, undefined, NOON));
  assert.equal(standInReading(city('chicago'), 'fog', NOON).sky, 'fog');
});

test('what is really there: fog, sun, night, sunset, rain, snow', () => {
  const c = city('san-francisco'), of = (w, t) => showsOf(standInReading(c, w, t), c, t);
  assert.deepEqual(of('fog', NOON), ['fog']);
  assert.deepEqual(of('sun', NOON), ['sun']);
  assert.deepEqual(of('rain', NOON), ['rain']);
  assert.deepEqual(of('snow', NIGHT), ['night', 'snow']);
  assert.deepEqual(of('clear', NIGHT), ['night']);
  assert.ok(of('clear', SUNSET).includes('sunset')); assert.ok(!of('clear', SUNSET).includes('night'));
});

test('caption: city, date, hour, weather, moon', async () => {
  const r = await conditionsFor(city('san-francisco'), { cacheDir: tmp(), now: NOON, get: service('Fog') });
  const s = caption(r, 'fog');
  for (const w of ['San Francisco', 'December 24, 2026', '12 p.m.', 'fog', '54°F']) assert.ok(s.includes(w), w + ' in ' + s);
  assert.match(s, /moon phase (waxing|waning|full|new|first|last)/); assert.ok(!s.includes('stand-in')); assert.ok(!/instead/.test(s));
  assert.equal(s.match(/[.!?](\s+[A-Z]|$)/g).length, 1, s);
});

test('caption says what it was when the wanted weather is not there, and marks a stand-in', async () => {
  const r = await conditionsFor(city('seattle'), { cacheDir: tmp(), now: NOON, get: down() });
  assert.ok(caption(r).includes(STAND));
  assert.match(caption(r, 'snow'), /no snow.*rain.*instead/);
  assert.match(caption(r, 'sunset'), /not sunset.*daytime.*instead/);
  assert.match(caption(r, 'sun'), /no sun.*instead/);
});

test('writeSky: the office reads this place and weather, and asks nobody', async () => {
  const project = tmp(), now = Date.now();
  const r = await conditionsFor(city('new-york'), { cacheDir: tmp(), now, get: down(), standIn: 'fog' });
  const how = await writeSky(project, r);
  const log = [], sky = skyOf({ project, ...how.sky, now: () => now + 20 * 60000 });
  await sky.tick();
  const v = sky.view();
  assert.equal(v.weather.sky, 'fog'); assert.deepEqual(v.place, [40.7, -74]); assert.ok(v.on.sun && v.on.moon && v.on.stars && v.on.weather);
  assert.equal(how.env.TZ, 'America/New_York'); assert.equal(log.length, 0);
  await assert.rejects(how.sky.get('https://api.weather.gov/points/1,1'));
});
