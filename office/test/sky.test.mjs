// The sky: asked for first. With no yes no place is read and nothing is called; the weather needs its own yes.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { serve, computerKey } from '../src/server.mjs';
import { settings, change } from '../src/store.mjs';
import { makeProject, session } from './make.mjs';

import { promise } from '../src/reads.mjs';
const NAME = 'my-computer.tail1234.ts.net';
const ask = (port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); });
  r.on('error', no); r.end(body);
});
// a stand-in for the weather service: every call is counted, none leaves this computer
function service(outside = false) {
  const calls = [];
  const get = async (url) => {
    calls.push(url);
    if (outside) throw Object.assign(new Error('404'), { status: 404 });
    if (url.includes('/points/')) return { properties: { observationStations: 'stations', forecastHourly: 'hourly' } };
    if (url.includes('/alerts/')) return { features: [] };
    if (url === 'stations') return { features: [{ id: 'st', geometry: { coordinates: [-105, 39.7] }, properties: { name: 'A station' } }] };
    return { properties: { textDescription: 'Light Rain', temperature: { value: 5 }, timestamp: new Date().toISOString() } };
  };
  return { calls, get };
}
// counts every time the stored place is looked at
function counted() {
  const n = { reads: 0 };
  n.read = (project) => { const s = settings(project); if (s.sky && 'place' in s.sky) { const v = s.sky.place; Object.defineProperty(s.sky, 'place', { get: () => { n.reads++; return v; } }); } return s; };
  return n;
}
async function office(t, { sky, outside, phone } = {}) {
  const p = makeProject(1); session(p);
  if (sky) change(p.project, { sky });
  if (phone) change(p.project, { phone: NAME });
  const w = service(outside), c = counted();
  const srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: w.get, read: c.read } }), port = srv.address().port, key = computerKey(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const look = async (more = {}) => JSON.parse((await ask(port, '/sky.json', { 'x-office-key': key, ...more })).text);
  const press = async (body, more = {}) => ask(port, '/sky', { 'x-office-key': key, origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json', ...more }, 'POST', JSON.stringify(body));
  const settle = () => new Promise((ok) => setTimeout(ok, 60));
  return { p, w, c, port, key, look, press, settle };
}

for (const [name, sky] of [['not asked', undefined], ['answered no', { answer: 'no' }], ['a place but no yes', { place: [39.7, -105], on: { weather: true, sun: true } }]]) {
  test(`${name}: no place is read and nothing is called`, async (t) => {
    const o = await office(t, { sky });
    const got = await o.look(); await o.settle();
    assert.equal(got.place, null); assert.equal(got.weather, null);
    assert.deepEqual(Object.values(got.on).filter(Boolean), []);
    assert.equal(o.c.reads, 0); assert.deepEqual(o.w.calls, []);
  });
}
test('a switch cannot be turned on without a yes', async (t) => {
  const o = await office(t);
  for (const on of ['sun', 'moon', 'stars', 'weather']) assert.equal((await o.press({ on, value: true })).code, 400, on);
  await o.settle(); assert.deepEqual(o.w.calls, []); assert.equal(o.c.reads, 0);
});
test('a yes keeps the place rounded, turns nothing on and calls nothing', async (t) => {
  const o = await office(t);
  await o.press({ yes: { lat: 39.7392, lon: -104.9903 } }); await o.settle();
  assert.deepEqual(settings(o.p.project).sky, { answer: 'yes', place: [39.7, -105], on: {} });
  await o.look(); await o.settle(); assert.deepEqual(o.w.calls, []);
});
test('what is not a place is refused', async (t) => {
  const o = await office(t);
  for (const yes of [{ lat: '', lon: 1 }, { lat: 91, lon: 0 }, { lat: 1, lon: 181 }, { lat: null, lon: null }, {}]) assert.equal((await o.press({ yes })).code, 400, JSON.stringify(yes));
});
test('the weather has its own switch: then the rounded place goes to the service, once per quarter hour', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: {} } });
  await o.press({ on: 'weather', value: true }); await o.settle();
  assert.equal(o.w.calls[0], 'https://api.weather.gov/points/39.7,-105');
  const n = o.w.calls.length, got = await o.look();
  assert.equal(got.weather.sky, 'rain');
  await o.press({ on: 'weather', value: false }); await o.press({ on: 'weather', value: true }); await o.settle();
  assert.equal(o.w.calls.length, n);
  assert.equal((await o.look()).weather.sky, 'rain');
});
test('changing or deleting the place takes the stored weather with it', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  const file = path.join(o.p.project, '.office', 'weather.json');
  await o.settle(); assert.ok(fs.existsSync(file));
  await o.press({ forget: true });
  assert.ok(!fs.existsSync(file));
  assert.deepEqual(settings(o.p.project).sky, { answer: 'no', on: {} });
  await o.press({ yes: { lat: 39.7, lon: -105 } }); await o.press({ on: 'weather', value: true }); await o.settle();
  await o.press({ yes: { lat: 40.7, lon: -105 } }); await o.settle();
  assert.equal(o.w.calls.at(-1).includes('39.7'), false);
  assert.ok(o.w.calls.includes('https://api.weather.gov/points/40.7,-105'));
});
test('outside the United States it is said, and nothing is drawn', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } }, outside: true });
  await o.settle();
  const got = await o.look();
  assert.equal(got.weather, null); assert.equal(got.note, 'No weather for this place: the service covers the United States only');
});
test('the phone sees the sky and changes nothing', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { moon: true } }, phone: true });
  const through = { host: NAME, 'x-forwarded-host': NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' };
  const got = await o.look(through);
  assert.equal(got.can, false); assert.equal(got.on.moon, true);
  for (const body of [{ on: 'weather', value: true }, { yes: { lat: 1, lon: 2 } }, { forget: true }, { no: true }]) assert.equal((await o.press(body, { ...through, origin: 'https://' + NAME })).code, 403);
  assert.deepEqual(settings(o.p.project).sky.on, { moon: true }); assert.deepEqual(o.w.calls, []);
});
test('another website cannot answer for the person', async (t) => {
  const o = await office(t);
  assert.equal((await o.press({ yes: { lat: 1, lon: 2 } }, { origin: 'http://elsewhere.test' })).code, 403);
  assert.equal(settings(o.p.project).sky, undefined);
});
test('a stored reading of rain seen over 40 minutes ago is told as cloud, not rain', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: {} } });
  const file = path.join(o.p.project, '.office', 'weather.json'), ago = (min) => new Date(Date.now() - min * 60000).toISOString();
  const kept = (seen, from = 'station') => fs.writeFileSync(file, JSON.stringify({ sky: 'rain', words: 'Light Rain', from, observedAt: ago(seen), time: ago(1), at: [39.7, -105] }));
  change(o.p.project, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  kept(41); let w = (await o.look()).weather; assert.deepEqual([w.sky, w.words, w.observedAt !== null], ['cloudy', 'Cloudy', true]);
  kept(39); assert.equal((await o.look()).weather.sky, 'rain');
  kept(59, 'forecast'); assert.equal((await o.look()).weather.sky, 'rain'); // this hour's forecast is not a sighting
});
test('an old reading is not told as the weather now: the page is told there is none, and why', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: {} } });
  const file = path.join(o.p.project, '.office', 'weather.json'), kept = (min) => fs.writeFileSync(file, JSON.stringify({ sky: 'heavy-rain', words: 'Heavy Rain', time: new Date(Date.now() - min * 60000).toISOString(), at: [39.7, -105] }));
  change(o.p.project, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  kept(3 * 24 * 60); let got = await o.look();
  assert.equal(got.weather, null); assert.match(got.note, /^No weather reading/);
  kept(46); assert.equal((await o.look()).weather, null);
  kept(44); got = await o.look(); assert.equal(got.weather.words, 'Heavy Rain'); assert.equal(got.note, '');
});
test('deleting the place leaves it nowhere in the folder, spare copies of damaged files included', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
  await o.settle();
  const dir = path.join(o.p.project, '.office');
  for (const f of ['settings.json.broken', 'weather.json.broken']) fs.writeFileSync(path.join(dir, f), '{"place":[39.7,-105]');
  await o.press({ forget: true });
  const left = fs.readdirSync(dir, { recursive: true }).filter((f) => fs.statSync(path.join(dir, f)).isFile() && /39\.7/.test(fs.readFileSync(path.join(dir, f), 'utf8')));
  assert.deepEqual(left, []);
});
test('deleting the place with a damaged settings file leaves it nowhere, nor in what a killed write left', async (t) => {
  for (const press of [{ forget: true }, { no: true }]) {
    const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } });
    await o.settle();
    const dir = path.join(o.p.project, '.office');
    fs.writeFileSync(path.join(dir, 'settings.json'), '{"sky":{"place":[39.7,-105]');
    for (const f of ['settings.json.0123456789ab.tmp', 'weather.json.0123456789ab.tmp',
      'settings.json.broken.0123456789ab.tmp', 'weather.json.broken.0123456789ab.tmp']) fs.writeFileSync(path.join(dir, f), '{"place":[39.7,-105]');
    await o.press(press);
    const left = fs.readdirSync(dir, { recursive: true }).filter((f) => fs.statSync(path.join(dir, f)).isFile() && /39\.7/.test(fs.readFileSync(path.join(dir, f), 'utf8')));
    assert.deepEqual(left, []);
    assert.equal(settings(o.p.project).sky.answer, 'no');
  }
});
test('the welcome does not promise that nothing is ever sent', () => {
  assert.doesNotMatch(promise(), /I send nothing over the internet\./);
  assert.match(promise(), /weather/);
});
test('outside the United States it is still said after the switch went off and on', async (t) => {
  const o = await office(t, { sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } }, outside: true });
  await o.settle();
  await o.press({ on: 'weather', value: false }); assert.equal((await o.look()).note, '');
  await o.press({ on: 'weather', value: true }); await o.settle();
  assert.match((await o.look()).note, /covers the United States only/);
});
