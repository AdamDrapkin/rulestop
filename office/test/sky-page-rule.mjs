// What docs/office-weather.md says of the sky, the temperature and the wind, each sentence held to what once() does.
import assert from 'node:assert/strict'; import fs from 'node:fs';
import { once } from '../src/weather.mjs';

const NOW = Date.parse('2026-06-01T18:30:00Z');
const at = (minutes) => new Date(NOW - minutes * 60000).toISOString();
const [LAT, LON] = [39.7, -105.0]; // Denver
// stations so many miles due north of the point, each with what it last saw
const service = (stations) => async (url) => {
  if (url.includes('/points/')) return { properties: { forecastHourly: 'https://api.weather.gov/h', observationStations: 'https://api.weather.gov/s' } };
  if (url.includes('/alerts/')) return { features: [] };
  if (url.endsWith('/h')) return { properties: { periods: [{ startTime: at(30), endTime: at(-30), shortForecast: 'Sunny', temperature: 70, temperatureUnit: 'F', windSpeed: '5 mph', windDirection: 'N' }] } };
  if (url.endsWith('/s')) return { features: stations.map((s, i) => ({ id: `https://api.weather.gov/st/${i}`, properties: { name: `S${i}` }, geometry: { coordinates: [LON, LAT + s.miles / 69.09] } })) };
  const s = stations[Number(url.match(/st\/(\d+)/)[1])];
  return { properties: { timestamp: at(s.age ?? 10), textDescription: s.words ?? 'Clear', temperature: { value: s.c === undefined ? 10 : s.c }, windSpeed: { value: 16 } } };
};
const read = (stations) => once(LAT, LON, { get: service(stations), now: NOW });
export const RULE = {};

RULE['The sky is the forecast for this hour for the map square of your rounded place.'] = async () => {
  const r = await read([{ miles: 2, words: 'Cloudy' }]);
  assert.deepEqual([r.sky, r.from, r.seen], ['clear', 'forecast', null]);
};

RULE['Temperature and wind come from the nearest station within ten miles that has them.'] = async () => {
  const r = await read([{ miles: 8, c: 20 }, { miles: 3, c: 10 }]);
  assert.deepEqual([r.tempF, r.measured.miles], [50, 3]);
};

RULE['A station within ten miles that saw rain, snow, fog or thunder in the last 40 minutes wins over the forecast.'] = async () => {
  for (const [words, sky] of [['Rain', 'rain'], ['Snow', 'snow'], ['Fog', 'fog'], ['Thunderstorm', 'thunder']])
    assert.equal((await read([{ miles: 9, words, age: 39 }])).sky, sky);
  assert.equal((await read([{ miles: 9, words: 'Rain', age: 41 }])).sky, 'clear');
};

RULE['No station further off speaks for anything.'] = async () => {
  const r = await read([{ miles: 12, words: 'Rain' }]);
  assert.deepEqual([r.sky, r.tempF, r.measured, r.seen, r.place], ['clear', 70, null, null, null]);
};
RULE['With no station that near, the temperature and wind are the forecast\'s, and the card says so.'] = RULE['No station further off speaks for anything.'];

RULE['At most the six nearest of those stations are asked.'] = async () => {
  const r = await read([...[1, 2, 3, 4, 5, 6].map((miles) => ({ miles })), { miles: 7, words: 'Rain' }]);
  assert.equal(r.sky, 'clear');
};

RULE['The card names your place first, then in small where it was measured, how far off and when.'] = () => {
  const js = fs.readFileSync(new URL('../src/sky-ask.js', import.meta.url), 'utf8');
  assert.match(js, /s\.city \? clean\(s\.city\)[^\n]*<br><small>/);
  assert.match(js, /' off' \+ \(t \? ', at ' \+ t/);
};
RULE['A station is often an airfield. Distances are counted from your rounded place, so they are rough.'] = async () => {
  const r = await read([{ miles: 3 }]);
  assert.equal(r.measured.miles, 3); // whole miles, from the point rounded to a tenth of a degree
};
