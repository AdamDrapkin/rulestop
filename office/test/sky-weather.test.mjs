// The reading, on canned answers: no network. And the moon's words.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import vm from 'node:vm';
import { skyOf, once, readingFrom, forecastReading } from '../src/weather.mjs';
test('the service\'s words become kinds of sky', () => {
  for (const [words, kind] of [['Clear', 'clear'], ['Partly Cloudy', 'cloudy'], ['Light Rain', 'rain'], ['Heavy Rain', 'heavy-rain'], ['Light Snow', 'snow'], ['Thunderstorm', 'thunder'], ['Fog/Mist', 'fog'], ['', 'unknown']]) assert.equal(skyOf(words), kind, words);
});
test('no station with words: the forecast, called a forecast; nothing at all: no reading', async () => {
  const now = Date.parse('2026-12-23T12:30:00Z');
  const get = async (url) => (url.includes('/points/') ? { properties: { forecastHourly: 'h' } } : url === 'h' ? { properties: { periods: [{ startTime: '2026-12-23T12:00:00Z', endTime: '2026-12-23T13:00:00Z', shortForecast: 'Sunny', temperature: 40, temperatureUnit: 'F' }] } } : {});
  const r = await once(39.7, -105, { get, now });
  assert.equal(r.from, 'forecast'); assert.match(r.source, /forecast/);
  await assert.rejects(once(39.7, -105, { get: async (u) => (u.includes('/points/') ? { properties: {} } : {}), now }));
});
test('the page draws nothing older than 45 minutes', () => {
  const box = vm.createContext({ window: {} }); vm.runInContext(fs.readFileSync(new URL('../src/sky-draw.js', import.meta.url), 'utf8'), box);
  const at = Date.parse('2026-12-23T12:00:00Z'), r = { sky: 'rain', time: '2026-12-23T12:00:00Z' };
  assert.equal(box.skyKind(r, at + 44 * 60000), 'rain'); assert.equal(box.skyKind(r, at + 46 * 60000), 'plain'); assert.equal(box.skyKind(null, at), 'plain');
});
test('an open page stops drawing a station\'s rain, snow, hail, thunder or fog 40 minutes after it was seen', () => {
  const box = vm.createContext({ window: {} }); vm.runInContext(fs.readFileSync(new URL('../src/sky-draw.js', import.meta.url), 'utf8'), box);
  const at = Date.parse('2026-12-23T12:00:00Z'), seen = '2026-12-23T12:00:00Z', time = '2026-12-23T12:30:00Z';
  for (const [sky, kind] of [['rain', 'rain'], ['heavy-rain', 'heavy'], ['snow', 'snow'], ['hail', 'snow'], ['thunder', 'storm'], ['fog', 'fog']]) {
    const r = { sky, from: 'station', observedAt: seen, time };
    assert.equal(box.skyKind(r, at + 40 * 60000), kind, sky); assert.equal(box.skyKind(r, at + 41 * 60000), 'cloudy', sky);
  }
  assert.equal(box.skyKind({ sky: 'rain', from: 'forecast', observedAt: seen, time }, at + 59 * 60000), 'rain');
});
test('the moon of 2026-12-23 at nine in the evening, seen from Denver', () => {
  const box = vm.createContext({ Intl, Date, Math }); vm.runInContext(fs.readFileSync(new URL('../src/sky-moon.js', import.meta.url), 'utf8'), box);
  const ms = Date.parse('2026-12-23T21:00:00-07:00');
  const words = box.moonSay(ms, 39.7, -105, 'America/Denver');
  assert.match(words, /^(Full moon|Waxing gibbous), (99|100) percent lit\. Sets at \d+:\d\d [ap]m\. Full moon today\.$/, words);
  assert.ok(box.moonAt(ms, 39.7, -105).up);
});

test('only the weather service itself is called, whatever address an answer names', async (t) => {
  const asked = [], real = globalThis.fetch;
  globalThis.fetch = async (u) => { asked.push(String(u)); return { ok: true, json: async () => ({}) }; };
  t.after(() => { globalThis.fetch = real; });
  const { get } = await import('../src/weather.mjs');
  for (const u of ['https://example.com/x', 'https://api.weather.gov.example.com/x', 'http://api.weather.gov/x']) await assert.rejects(get(u), /not the weather service/);
  await get('https://api.weather.gov/points/39.7,-105');
  assert.deepEqual(asked, ['https://api.weather.gov/points/39.7,-105']);
});

// made-up stations, told by miles north of the rounded point 39.7,-105, and a forecast for the hour of `now`
const NOW = Date.parse('2026-12-23T18:14:00Z');
const at = (min) => new Date(NOW - min * 60000).toISOString();
const service = (stations, forecast, asked = []) => async (url) => {
  asked.push(url);
  const API = 'https://api.weather.gov';
  if (url.includes('/points/')) return { properties: { observationStations: API + '/stations', ...(forecast ? { forecastHourly: API + '/hourly' } : {}) } };
  if (url.includes('/alerts/')) return { features: [] };
  if (url === API + '/stations') return { features: stations.map((s, i) => ({ id: `${API}/stations/S${i}`, ...(s.miles === undefined ? {} : { geometry: { coordinates: [-105, 39.7 + s.miles / 69.09] } }), properties: { name: 'Field ' + i } })) };
  if (url === API + '/hourly') return { properties: { periods: [{ startTime: at(14), endTime: at(-46), temperature: 40, temperatureUnit: 'F', windSpeed: '5 mph', windDirection: 'N', ...forecast }] } };
  const s = stations[Number(url.match(/S(\d+)\/observations/)[1])];
  return { properties: { textDescription: s.words ?? 'Clear', temperature: { value: s.temp === undefined ? 5 : s.temp }, windSpeed: { value: s.wind ?? 16 }, timestamp: at(s.age ?? 14) } };
};
const read = (stations, forecast = { shortForecast: 'Mostly Sunny' }) => once(39.7, -105, { get: service(stations, forecast), now: NOW });
const chance = (words, value) => ({ shortForecast: words, probabilityOfPrecipitation: { value } });

test('the sky is the forecast\'s, temperature and wind the nearest station\'s', async () => {
  const r = await read([{ miles: 7, temp: 20, age: 5 }, { miles: 3.2, words: 'Cloudy', temp: 10, age: 30 }]);
  assert.deepEqual([r.sky, r.words, r.from, r.tempF, r.wind.mph, r.seen], ['clear', 'Mostly Sunny', 'forecast', 50, 10, null]);
  assert.deepEqual(r.measured, { name: 'Field 1', miles: 3, at: at(30) });
  assert.equal(r.place, 'Field 1');
});
test('a station within ten miles that saw rain, snow, fog, hail or thunder in the last 40 minutes wins the sky', async () => {
  for (const [words, sky] of [['Light Rain', 'rain'], ['Heavy Snow', 'snow'], ['Fog/Mist', 'fog'], ['Thunderstorm', 'thunder'], ['Ice Pellets', 'hail']]) {
    const r = await read([{ miles: 2 }, { miles: 9.6, words, age: 40, temp: null }]);
    assert.deepEqual([r.sky, r.words, r.from, r.observedAt], [sky, words, 'station', at(40)], words);
    assert.deepEqual(r.seen, { name: 'Field 1', miles: 10, at: at(40) });
    assert.equal(r.measured.name, 'Field 0');
  }
  const old = await read([{ miles: 2, words: 'Light Rain', age: 41 }], chance('Sunny', 0));
  assert.deepEqual([old.sky, old.from, old.seen], ['clear', 'forecast', null]);
});
test('no station further than ten miles, or without a place of its own, speaks for anything', async () => {
  for (const far of [{ miles: 10.2, words: 'Heavy Rain', temp: 30 }, { words: 'Heavy Rain', temp: 30 }]) {
    const r = await read([far]);
    assert.deepEqual([r.sky, r.from, r.tempF, r.wind.mph, r.measured, r.seen, r.place], ['clear', 'forecast', 40, 5, null, null, null]);
  }
});
test('a station without a temperature, or with an old one, does not give it', async () => {
  const r = await read([{ miles: 1, temp: null }, { miles: 2, age: 121 }, { miles: 4, temp: 0 }]);
  assert.deepEqual([r.tempF, r.measured.name], [32, 'Field 2']);
});
test('a forecast of a small chance of rain is not drawn as rain', async () => {
  assert.equal((await read([], chance('Slight Chance Light Rain', 20))).sky, 'unknown');
  assert.equal((await read([], chance('Light Rain Likely', 60))).sky, 'rain');
});
test('with no forecast a station within ten miles says the sky, and an old rain report is only cloud', async () => {
  const r = await once(39.7, -105, { get: service([{ miles: 2, words: 'Partly Cloudy' }], null), now: NOW });
  assert.deepEqual([r.sky, r.from, r.seen.name], ['cloudy', 'station', 'Field 0']);
  const wet = await once(39.7, -105, { get: service([{ miles: 2, words: 'Light Rain', age: 62 }], null), now: NOW });
  assert.equal(wet.sky, 'cloudy');
  await assert.rejects(once(39.7, -105, { get: service([{ miles: 20 }], null), now: NOW }));
});
test('the card names the person\'s place first, then in small where, how far off and when', () => {
  const box = vm.createContext({ window: {}, sessionStorage: { getItem: () => '' } });
  vm.runInContext(fs.readFileSync(new URL('../src/sky-ask.js', import.meta.url), 'utf8'), box);
  const s = (weather, city = 'Denver, Colorado') => box.window.skyAsk.html({ can: true, answer: 'yes', place: [39.7, -105], ...(city ? { city } : {}), on: { weather: true }, weather }, false);
  const t = (m) => new Date(at(m)).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const wx = { words: 'Cloudy', from: 'forecast', observedAt: at(14), tempF: 41, wind: { mph: 8, from: 'NW' }, measured: { name: 'Denver <b>Field', miles: 3, at: at(20) }, seen: null };
  assert.ok(s(wx).includes(`<p>Denver, Colorado: Cloudy, 41°F, wind NW 8 mph<br><small>Sky: the forecast for the hour from ${t(14)}. Temperature and wind: measured at Denver bField, 3 miles off, at ${t(20)}.</small></p>`), s(wx));
  const seen = s({ ...wx, words: 'Fog', from: 'station', seen: { name: 'Hill', miles: 1, at: at(9) }, measured: { name: 'Hill', miles: 0, at: at(9) } });
  assert.ok(seen.includes(`Sky: seen at Hill, 1 mile off, at ${t(9)}. Temperature and wind: measured at Hill, less than a mile off, at ${t(9)}.`), seen);
  const none = s({ ...wx, measured: null }, null);
  assert.ok(none.includes('<p>39.7, -105: Cloudy'), none);
  assert.ok(none.includes('No station within ten miles has a temperature, so temperature and wind are the forecast\'s too.'), none);
});

// everything once() and get() send out
function onlyRounded(url) {
  const u = new URL(url);
  assert.equal(u.origin, 'https://api.weather.gov', url);
  assert.doesNotMatch(decodeURIComponent(u.pathname + u.search), /\d\.\d\d/, 'finer than a tenth of a degree: ' + url);
}
test('every request goes to the weather service, with the place no finer than a tenth and two plain headers', async (t) => {
  const sent = [], real = globalThis.fetch;
  t.after(() => { globalThis.fetch = real; });
  const answers = service([{ miles: 2 }, { miles: 5, words: 'Light Rain' }, { miles: 40 }], { shortForecast: 'Sunny' });
  globalThis.fetch = async (u, o) => { sent.push([String(u), o]); return { ok: true, json: () => answers(String(u)) }; };
  await once(39.739236, -104.990251, { now: NOW });
  assert.ok(sent.length >= 6, String(sent.length));
  for (const [url, o] of sent) {
    onlyRounded(url);
    assert.deepEqual(Object.keys(o).sort(), ['headers', 'signal'], url);
    assert.deepEqual(Object.keys(o.headers).sort(), ['Accept', 'User-Agent'], url);
    assert.equal(o.headers['User-Agent'], 'rulestop-office (plain script)');
  }
  assert.ok(sent.some(([u]) => u.includes('/points/39.7,-105')));
  assert.ok(!sent.some(([u]) => u.includes('/S2/')), 'a station out of reach is not even asked');
});
