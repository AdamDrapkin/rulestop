// The choice of how the office knows your place. Every sentence under each choice, and every sentence of
// docs/office-weather.md, has a proof here that fails when the sentence stops being true. A new sentence needs one.
// The weather service is a stand-in: fetch is replaced, so the real get() runs and nothing leaves this computer.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm';
import { RULE } from './sky-page-rule.mjs';
import { skyOf, findCity, PARTS } from '../src/sky.mjs';
import { bigCities } from '../src/sky-place.mjs';
import { settings, change } from '../src/store.mjs';
import { makeProject } from './make.mjs';

const START = Date.parse('2026-12-23T18:14:00Z'), tick = () => new Promise((ok) => setTimeout(ok, 30));
let sent = [], clock = START;
globalThis.fetch = async (url, opts) => {
  sent.push({ url: String(url), headers: opts?.headers || {} });
  const iso = (min) => new Date(clock + min * 60000).toISOString(), u = String(url), at = /\/points\/(.*)$/.exec(u);
  const body = at ? { properties: { observationStations: 'https://api.weather.gov/st', forecastHourly: 'https://api.weather.gov/hourly' } }
    : u.includes('/alerts/') ? { features: [] }
    : u.endsWith('/st') ? { features: [{ id: 'https://api.weather.gov/st/1', geometry: { coordinates: [-95.4, 29.8] }, properties: { name: 'A field', stationIdentifier: '1' } }] }
    : u.endsWith('/hourly') ? { properties: { periods: [{ startTime: iso(-14), endTime: iso(46), shortForecast: 'Sunny', temperature: 40, temperatureUnit: 'F' }] } }
    : { properties: { textDescription: 'Clear', temperature: { value: 5 }, timestamp: iso(-5) } };
  return { ok: true, json: async () => body };
};
function office(sky) {
  sent = []; clock = START;
  const p = makeProject(1); if (sky) change(p.project, { sky });
  const s = skyOf({ project: p.project, now: () => clock }), dir = path.join(p.project, '.office');
  const files = () => (fs.existsSync(dir) ? fs.readdirSync(dir, { recursive: true }).filter((f) => fs.statSync(path.join(dir, f)).isFile()) : []);
  const text = (f) => fs.readFileSync(path.join(dir, f), 'utf8');
  // the names of the files under .office that hold any of these
  const holding = (...words) => files().filter((f) => words.some((w) => text(f).includes(w)));
  const press = async (b) => { const ok = s.act(b); await tick(); return ok; };
  return { p, s, dir, files, text, holding, press, kept: () => settings(p.project).sky };
}
const houston = () => findCity('Houston')[0].id, portland = () => findCity('Portland, Maine')[0].id;
const OLD = ['Houston', '29.8', '95.4'];
// a place in use, with the weather read, and every kind of spare copy lying beside it
async function used() {
  const o = office(); await o.press({ yes: { city: houston() } }); await o.press({ on: 'weather', value: true });
  assert.ok(o.files().includes('weather.json'));
  for (const f of ['settings.json', 'weather.json']) for (const end of ['.broken', '.0123456789ab.tmp', '.broken.0123456789ab.tmp']) fs.writeFileSync(path.join(o.dir, f + end), '{"city":"Houston, Texas","place":[29.8,-95.4]');
  return o;
}
async function chosen(how) {
  const o = office(); await o.press(how === 'town' ? { yes: { city: houston() } } : { yes: { city: bigCities('Texas')[0].id } });
  return o;
}

// the page's script, without a page
function script(extra = {}) {
  const box = vm.createContext({ window: {}, sessionStorage: { getItem: () => '' }, ...extra });
  box.officeFetch = box.fetch; // the key check of key.js, tried in attack3-page.test.mjs
  vm.runInContext(fs.readFileSync(new URL('../src/sky-ask.js', import.meta.url), 'utf8'), box);
  return box.window;
}
const HEADS = { off: 'Off', big: 'A big city near me', town: 'My town', other: 'Other ways' };

const PROOFS = {
  'Used for: nothing; the sky goes by this computer\'s clock.': async () => {
    const o = await used(); await o.press({ no: true }); const v = o.s.view();
    assert.equal(v.place, null); assert.equal(v.weather, null); assert.deepEqual(Object.values(v.on).filter(Boolean), []);
  },
  'Sent: nothing.': async () => {
    const o = await used(); await o.press({ no: true }); sent = []; clock += 3600000; await o.s.tick(); o.s.view();
    assert.deepEqual(sent, []);
  },
  'Kept: your answer, no, and the Claude FM switch, in .office/settings.json.': async () => {
    const o = await used(); await o.press({ on: 'fm', value: true }); await o.press({ no: true });
    assert.deepEqual(o.kept(), { answer: 'no', on: { fm: true } });
  },
  'Your old place is deleted at once, with the last weather reading and spare copies.': async () => {
    const o = await used(); assert.equal(o.s.act({ no: true }), true);
    assert.deepEqual(o.holding(...OLD), []);
    assert.deepEqual(o.files().filter((f) => f !== '.gitignore' && f !== 'settings.json'), []);
  },
  'Not recorded: any earlier place.': async () => {
    const o = await used(); await o.press({ no: true }); assert.deepEqual(o.holding(...OLD), []);
  },
  'A state or country you type is looked up in a list inside the office, and you pick one of its largest cities.': async () => {
    const o = office(); await o.press({ big: 'Texas' }); const v = o.s.view();
    assert.deepEqual(v.found.slice(0, 3).map((c) => c.label), ['Houston, Texas', 'San Antonio, Texas', 'Dallas, Texas']);
    assert.equal(o.kept(), undefined); assert.deepEqual(sent, []); assert.deepEqual(o.holding('Texas'), []);
    await o.press({ yes: { city: v.found[1].id } }); assert.equal(o.kept().city, 'San Antonio, Texas');
  },
  'The town you type is looked up in a list inside the office: towns of the United States with 1,000 people or more, and cities of 100,000 or more elsewhere.': async () => {
    const o = office(); await o.press({ find: 'Marfa' }); await o.press({ find: 'Bend' });
    assert.equal(o.s.view().found[0].label, 'Bend, Oregon'); assert.deepEqual(sent, []);
    const list = JSON.parse(fs.readFileSync(new URL('../assets/cities.json', import.meta.url), 'utf8'));
    assert.match(list.changed, /United States with 1,000 people or more, then cities of 100,000 or more elsewhere/);
  },
  'Zip codes are not known yet.': async () => {
    for (const typed of ['77002', ' 77002-1234 ', 'Houston 77002', 'Houston, TX 77002']) {
      const o = office(); await o.press({ find: typed }); const v = o.s.view();
      assert.deepEqual(v.found, [], typed); assert.equal(v.why, 'Zip codes are not known yet. Type the name of your town.');
      assert.equal(o.kept(), undefined); assert.deepEqual(sent, []); assert.deepEqual(o.holding('77002'), []);
    }
  },
  'Used for: your sun, moon and stars, and the weather if you switch it on.': async (how) => {
    const o = await chosen(how), on = o.s.view().on;
    assert.deepEqual([on.sun, on.moon, on.stars, on.weather], [true, true, true, false]);
    await o.press({ on: 'weather', value: true }); assert.ok(o.s.view().weather);
  },
  'Sent: nothing until the Weather switch is on.': async (how) => {
    const o = await chosen(how); o.s.view(); clock += 3600000; await o.s.tick();
    assert.deepEqual(sent, []);
  },
  'Then, while the office runs, every 15 minutes the US National Weather Service (api.weather.gov) is asked about your place, rounded to a tenth of a degree (about seven miles), with the program name rulestop-office.': async (how) => {
    const o = await chosen(how); await o.press({ on: 'weather', value: true });
    assert.equal(sent[0].url, 'https://api.weather.gov/points/29.8,-95.4');
    for (const r of sent) assert.match(r.headers['User-Agent'], /^rulestop-office\b/);
    for (const r of sent) assert.doesNotMatch(r.url, /\d\.\d\d/, 'nothing finer than a tenth');
    const n = sent.length; clock += 14 * 60000; await o.s.tick(); assert.equal(sent.length, n);
    clock += 2 * 60000; await o.s.tick(); assert.ok(sent.length > n);
  },
  'It is asked directly, so it also sees your internet address.': async (how) => {
    const o = await chosen(how); await o.press({ on: 'weather', value: true }); assert.ok(sent.length);
    for (const r of sent) assert.equal(new URL(r.url).host, 'api.weather.gov');
  },
  'The city\'s name is not sent.': async (how) => {
    const o = await chosen(how); await o.press({ on: 'weather', value: true });
    assert.doesNotMatch(JSON.stringify(sent), /houston|texas/i);
  },
  'The weather covers the United States only.': async () => {
    const real = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 404 });
    try { const o = office(); await o.press({ yes: { city: bigCities('France')[0].id } }); await o.press({ on: 'weather', value: true });
      assert.match(o.s.view().note, /covers the United States only/);
    } finally { globalThis.fetch = real; }
  },
  'Kept: the city\'s name, its rounded place and your switches in .office/settings.json, and the last weather reading, with that place, in .office/weather.json.': async (how) => {
    const o = await chosen(how); await o.press({ on: 'weather', value: true });
    assert.deepEqual(o.kept(), { answer: 'yes', place: [29.8, -95.4], city: 'Houston, Texas', on: { sun: true, moon: true, stars: true, weather: true } });
    assert.deepEqual(JSON.parse(o.text('weather.json')).at, [29.8, -95.4]);
    assert.deepEqual(o.files().sort(), ['.gitignore', 'settings.json', 'weather.json']);
  },
  'Not recorded: what you type to search, and any earlier place.': async (how) => {
    const o = office(); await o.press(how === 'town' ? { find: 'zzqx village' } : { big: 'zzqx land' });
    await o.press({ yes: { city: houston() } }); await o.press({ on: 'weather', value: true }); await o.press({ yes: { city: portland() } });
    assert.deepEqual(o.holding('zzqx', ...OLD), []);
  },
  'A new choice or Off deletes the old place at once.': async () => {
    for (const next of [{ yes: { city: portland() } }, { yes: { lat: 40, lon: -100 } }, { no: true }]) {
      const o = await used(); assert.equal(o.s.act(next), true);
      assert.deepEqual(o.holding(...OLD), [], JSON.stringify(next));
    }
  },
  'These have the same use, sending and files, with no city name: your numbers are rounded to a tenth of a degree before they are kept.': async () => {
    const o = office(); await o.press({ yes: { lat: 29.7604, lon: -95.3698 } });
    assert.deepEqual(o.kept(), { answer: 'yes', place: [29.8, -95.4], on: {} }); assert.deepEqual(sent, []);
    assert.deepEqual(o.holding('29.76', '95.36'), []);
    await o.press({ on: 'weather', value: true }); assert.equal(sent[0].url, 'https://api.weather.gov/points/29.8,-95.4');
  },
  'Your browser is asked where you are only after you press its button.': async () => {
    let asks = 0; const bodies = [];
    const w = script({ navigator: { geolocation: { getCurrentPosition: (ok) => { asks++; ok({ coords: { latitude: 29.7604, longitude: -95.3698 } }); } } }, fetch: async (u, o) => { bodies.push(o.body); return { ok: true, json: async () => ({}) }; } });
    w.skyAsk.html({ can: true, answer: null, on: {} }, false); assert.equal(asks, 0);
    w.skyAsk.press('browser', {}, {}, () => {}, () => {}); await tick();
    assert.equal(asks, 1); assert.deepEqual(bodies, ['{"yes":{"lat":29.8,"lon":-95.4}}']);
  },
  // the docs page alone
  'You choose on the welcome page, or later under "The sky" in the office.': async () => {
    const box = {}, sky = { answer: null, can: true, on: {} };
    const w = script({ document: { getElementById: () => box }, fetch: async () => ({ ok: true, json: async () => sky }) });
    w.skyStep('office'); await tick();
    for (const html of [box.innerHTML, w.skyAsk.html(sky, false)]) for (const h of Object.values(HEADS)) assert.ok(html.includes(`>${h}</h4>`), h);
  },
  'Weather is a switch of its own, and nothing is sent until it is on.': async () => {
    const o = await chosen('town'); await o.s.tick(); assert.deepEqual(sent, []); assert.ok(PARTS.includes('weather'));
    assert.match(script().skyAsk.html({ can: true, answer: 'yes', place: [29.8, -95.4], on: {} }, false), /data-s="weather" aria-pressed="false"/);
  },
  'If the Weather switch is already on, a new place is asked about at once.': async () => {
    const o = await used(); sent = []; await o.press({ yes: { city: portland() } });
    assert.match(sent[0].url, /points\/43\.7,-70\.3$/);
  },
  'To change your place, open "The sky" and press Change.': async () => {
    const w = script(), s = { can: true, answer: 'yes', place: [29.8, -95.4], on: {} };
    assert.match(w.skyAsk.html(s, false), /data-s="change">Change</); assert.doesNotMatch(w.skyAsk.html(s, false), /skycity/); assert.match(w.skyAsk.html(s, true), /skycity/);
  },
};

const under = (html, head) => html.split(`>${head}</h4>`)[1].match(/<p class="skysays"><small>(.*?)<\/small>/)[1].replace(/<br>/g, ' ');
const says = () => script().skyAsk.says;
test('every sentence under a choice has a proof, and is shown under it', () => {
  const html = script().skyAsk.html({ can: true, answer: null, on: {} }, false), all = says();
  assert.deepEqual(Object.keys(all), Object.keys(HEADS));
  for (const [k, lines] of Object.entries(all)) {
    assert.equal(under(html, HEADS[k]), lines.join(' '), k);
    for (const line of lines) assert.ok(PROOFS[line], `no proof: ${line}`);
  }
  // each choice says what it is used for, where it goes, what is kept and where, and what is not recorded
  for (const k of ['off', 'big', 'town']) for (const start of ['Used for:', 'Sent:', 'Kept:', 'Not recorded:']) assert.ok(all[k].some((l) => l.startsWith(start)), `${k} ${start}`);
});
Object.assign(PROOFS, RULE); // the page's sentences on the sky, temperature and wind
for (const [line, proof] of Object.entries(PROOFS)) test(line, async () => { await proof('town'); if (says().big.includes(line)) await proof('big'); });

const page = () => fs.readFileSync(new URL('../../docs/office-weather.md', import.meta.url), 'utf8').split('\n').filter((l) => l.trim() && !/^(#|!\[)/.test(l));
test('every sentence of docs/office-weather.md has a proof, the choices\' sentences are all there, and its pictures exist', () => {
  for (const line of page()) assert.ok(PROOFS[line], `no proof: ${line}`);
  for (const line of Object.values(says()).flat()) assert.ok(page().includes(line), `not on the page: ${line}`);
  const all = fs.readFileSync(new URL('../../docs/office-weather.md', import.meta.url), 'utf8'), pictures = [...all.matchAll(/!\[[^\]]+\]\(([^)]+)\)/g)].map((m) => m[1]);
  assert.equal(pictures.length, 4);
  for (const f of pictures) assert.ok(fs.existsSync(new URL('../../docs/' + f, import.meta.url)), f);
});
test('a state or a country gives its largest cities, in order; what is neither gives none', () => {
  assert.equal(bigCities('tx')[0].label, 'Houston, Texas'); assert.equal(bigCities(' oregon ')[0].label, 'Portland, Oregon');
  assert.equal(bigCities('France')[0].label, 'Paris, France'); assert.equal(bigCities('Texas').length, 10);
  assert.deepEqual(bigCities('Georgia').map((c) => c.label).filter((l) => /^(Atlanta|Tbilisi)/.test(l)), ['Atlanta, Georgia', 'Tbilisi, Georgia']);
  for (const none of ['', 'qqxqqx', 'United States', '<>']) assert.deepEqual(bigCities(none), [], none);
});
