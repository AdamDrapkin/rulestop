// The weather in six American cities, for pictures of offices there. It asks the service the office already uses
// (src/weather.mjs), at most once an hour for a city, a failed ask included. When there is no real reading a made-up
// one stands in, and every caption of it says so.
//   node cities/cities-weather.mjs --cache <dir>
import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm'; import { pathToFileURL } from 'node:url';
import { once } from '../src/weather.mjs';
import { officeDir, change, write } from '../src/store.mjs';

const at = (id, name, of, latitude, longitude, zone) => Object.freeze({ id, name, state: of, latitude, longitude, timeZone: 'America/' + zone });
export const CITIES = Object.freeze([
  at('san-francisco', 'San Francisco', 'California', 37.77, -122.42, 'Los_Angeles'),
  at('houston', 'Houston', 'Texas', 29.76, -95.37, 'Chicago'),
  at('seattle', 'Seattle', 'Washington', 47.61, -122.33, 'Los_Angeles'),
  at('new-york', 'New York', 'New York', 40.71, -74.01, 'New_York'),
  at('chicago', 'Chicago', 'Illinois', 41.88, -87.63, 'Chicago'),
  at('miami', 'Miami', 'Florida', 25.76, -80.19, 'New_York'),
]);

// the office's own sun and moon sums, read from the files its page runs
function pageSums(file, extra = {}) {
  const box = vm.createContext({ ...extra });
  vm.runInContext(fs.readFileSync(new URL('../src/' + file, import.meta.url), 'utf8'), box);
  return box;
}
const sunPos = pageSums('light.js', { window: {}, document: { getElementById: () => null }, setInterval: () => 0 }).window.__sunPos;
const moonAt = pageSums('sky-moon.js').moonAt;

const HOUR = 3600000, tenth = (v) => Math.round(v * 10) / 10;
const ms = (t) => (t === undefined ? Date.now() : new Date(t).getTime());

// wanted weather -> [the office's word for the sky, the service's words by day, by night]
const KINDS = {
  fog: ['fog', 'Fog'], sun: ['clear', 'Sunny', 'Clear'], clear: ['clear', 'Sunny', 'Clear'], rain: ['rain', 'Light Rain'],
  snow: ['snow', 'Light Snow'], cloudy: ['cloudy', 'Cloudy'], partly: ['cloudy', 'Partly Cloudy'],
};
// night and sunset are a matter of the hour, which no stand-in can change: they ask for a clear sky
KINDS.night = KINDS.sunset = KINDS.clear;
const USUAL = { 'san-francisco': ['fog', 55], houston: ['sun', 68], seattle: ['rain', 46], 'new-york': ['partly', 39], chicago: ['snow', 28], miami: ['sun', 76] };

export function standInReading(city, wanted, now) {
  const t = ms(now), [usual, warmth] = USUAL[city.id];
  const [sky, byDay, byNight] = KINDS[wanted] || KINDS[usual];
  const words = sunPos(t, city.latitude, city.longitude).alt > 0 ? byDay : byNight || byDay;
  const tempF = sky === 'snow' ? Math.min(warmth, 30) : warmth;
  return { sky, tempF, feelsLikeF: tempF, wind: { mph: 7, gustMph: null, from: 'W' }, warnings: [], time: new Date(t).toISOString(), words,
    observedAt: null, from: 'stand-in', source: 'stand-in, not a real reading', place: null };
}

const asking = new Map(); // one ask at a time for one cache file in this program

function readCache(file) { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return null; } }
function save(file, value) { write(file, JSON.stringify(value, null, 1)); }

async function ask(city, file, now, get) {
  const kept = readCache(file);
  if (kept && Math.abs(now - kept.askedAt) < HOUR) return kept;
  // written before the ask, so that an ask cut short still counts, and another program started meanwhile does not ask
  const mark = { askedAt: now, reading: null, error: 'an ask begun within the last hour gave no answer yet' };
  save(file, mark);
  let entry;
  try { entry = { askedAt: now, reading: await once(city.latitude, city.longitude, { get, now }), error: null }; }
  catch (e) { entry = { askedAt: now, reading: null, error: String(e?.message || e).slice(0, 200) }; }
  save(file, entry);
  return entry;
}

// standIn: the weather to make up if there is no real reading ('fog','sun','rain','snow','night','sunset','cloudy','partly',
// or a whole reading). A real reading always wins over it.
export async function conditionsFor(city, { cacheDir, now, get, standIn } = {}) {
  if (!cacheDir) throw new Error('conditionsFor needs cacheDir, the folder that keeps it to one ask an hour');
  const t = ms(now);
  fs.mkdirSync(cacheDir, { recursive: true });
  const file = path.resolve(cacheDir, city.id + '.json');
  if (!asking.has(file)) asking.set(file, ask(city, file, t, get).finally(() => asking.delete(file)));
  const entry = await asking.get(file);
  const base = { city, at: new Date(t).toISOString() };
  if (entry.reading) return { ...base, reading: entry.reading, standIn: false, why: 'the weather service, asked at ' + new Date(entry.askedAt).toISOString() };
  const reading = standIn && typeof standIn === 'object' ? standIn : standInReading(city, standIn, t);
  return { ...base, reading, standIn: true, why: `no reading from the weather service (${entry.error}), so a stand-in is used` };
}

export function showsOf(reading, city, now) {
  const { alt, az } = sunPos(ms(now), city.latitude, city.longitude);
  const sky = reading?.sky, words = String(reading?.words || '');
  const open = sky === 'clear' || (sky === 'cloudy' && /few|partly|scattered|mostly sunny/i.test(words));
  const there = {
    fog: sky === 'fog',
    sun: open && alt > 0,
    rain: sky === 'rain' || sky === 'heavy-rain' || (sky === 'thunder' && /rain|shower/i.test(words)),
    night: alt < -6,
    snow: sky === 'snow',
    sunset: az > 180 && alt >= -6 && alt <= 6,
  };
  return Object.keys(there).filter((k) => there[k]);
}

const SAID = { clear: 'clear', cloudy: 'cloudy', rain: 'rain', 'heavy-rain': 'heavy rain', snow: 'snow', hail: 'hail', fog: 'fog', thunder: 'thunderstorms' };
function weatherSaid(r) {
  if (!SAID[r.sky]) return 'a sky the reading does not make clear';
  return String(r.words || '').trim().toLowerCase() || SAID[r.sky];
}

// one plain sentence; `wanted` (one of the words showsOf gives) is checked against what was really there
export function caption(result, wanted) {
  const { city, reading } = result, t = ms(result.at);
  const say = (o) => new Intl.DateTimeFormat('en-US', { timeZone: city.timeZone, ...o }).format(t);
  const day = say({ month: 'long', day: 'numeric', year: 'numeric' });
  const hour = say({ hour: 'numeric' }).replace(/\s*AM$/, ' a.m.').replace(/\s*PM$/, ' p.m.');
  const shows = showsOf(reading, city, t), { alt } = sunPos(t, city.latitude, city.longitude);
  const light = shows.includes('night') ? 'night' : shows.includes('sunset') ? 'sunset' : alt < 0 ? 'twilight' : alt < 6 ? 'early morning' : 'daytime';
  const temp = typeof reading.tempF === 'number' ? `, ${reading.tempF}°F` : '';
  let what = (reading.from === 'forecast' ? 'forecast ' : '') + weatherSaid(reading) + temp;
  if (wanted && !shows.includes(wanted)) {
    what = wanted === 'night' || wanted === 'sunset'
      ? `not ${wanted} (it was ${light} instead), ${what}`
      : `no ${wanted} (it was ${light === 'night' ? 'night, ' : ''}${weatherSaid(reading)} instead)${temp}`;
  }
  const moon = moonAt(t, city.latitude, city.longitude).name.toLowerCase().replace(/ moon$/, '');
  return `${city.name}, ${day}, about ${hour}: ${what}, moon phase ${moon}${result.standIn ? ', made with a stand-in, not a real reading' : ''}.`;
}

const noAsk = async () => { throw new Error('pictures: the weather written for this office stays as it is'); };

// Writes what the office reads to draw this place and weather: <projectDir>/.office/settings.json (the sky: a yes, the place
// to a tenth of a degree, sun, moon, stars and weather on) and <projectDir>/.office/weather.json. Use a project made for
// pictures: its sky settings are replaced. Then:
//   const how = await writeSky(dir, result);
//   await serve({ project: dir, port: 0, sky: how.sky });        // src/server.mjs
//   browser.newContext({ timezoneId: how.timeZone });
// how.sky stops the office asking the service itself (it would every 15 minutes, and its answer would replace ours).
// The office and its page drop a reading 45 minutes after result.at, by the real clock: take the pictures before that,
// or set the browser's and the server's clock to how.clockMs. The page draws sun and moon by the browser's clock.
export async function writeSky(projectDir, result) {
  const { city, reading } = result, place = [tenth(city.latitude), tenth(city.longitude)];
  change(projectDir, { sky: { answer: 'yes', place, city: `${city.name}, ${city.state}`, on: { sun: true, moon: true, stars: true, weather: true } } });
  write(path.join(officeDir(projectDir), 'weather.json'), JSON.stringify({ ...reading, time: result.at, at: place }, null, 1));
  return { sky: { get: noAsk }, env: { TZ: city.timeZone }, timeZone: city.timeZone, clockMs: ms(result.at) };
}

async function main(argv) {
  const i = argv.indexOf('--cache'), cacheDir = i >= 0 ? argv[i + 1] : '';
  if (!cacheDir) { console.error('usage: node cities/cities-weather.mjs --cache <dir>'); process.exit(1); }
  const all = await Promise.all(CITIES.map((c) => conditionsFor(c, { cacheDir })));
  for (const r of all) console.log(`${caption(r)}\n  shows: ${showsOf(r.reading, r.city, r.at).join(', ') || 'none of the six'}; ${r.why}`);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main(process.argv.slice(2));
