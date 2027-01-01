// The sky's one rule: asked for first. Without a yes the stored place is never looked at, and nothing is sent anywhere.
// The weather has a switch of its own, because it sends the place. Kept in .office/settings.json and .office/weather.json.
import fs from 'node:fs'; import path from 'node:path';
import { officeDir, settings, change, write, read as readFile, remove } from './store.mjs';
import { once, asNow, get as fromService } from './weather.mjs';
import { findCity, bigCities, cityById, zipWhy } from './sky-place.mjs';
export { findCity };

export const PARTS = ['sun', 'moon', 'stars', 'weather', 'fm'];
const QUARTER = 15 * 60000;
const YEAR = 366 * 24 * 3600000; // a reading dated further ahead than this was never taken
const OLD = 45 * 60000; // the drawing's own limit (sky-draw.js): what is not drawn is not told either
const NONE = 'No weather reading at the moment, so the sky is drawn plain';
const OUTSIDE = 'No weather for this place: the service covers the United States only';
const tenth = (v, most) => (typeof v === 'number' || (typeof v === 'string' && v.trim())) && Math.abs(Number(v)) <= most ? Math.round(Number(v) * 10) / 10 : null;

const figure = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
function figures(r) {
  const station = (m, key) => (m && typeof m === 'object' ? { ...m, [key]: figure(m[key]) } : undefined);
  return JSON.parse(JSON.stringify({ ...r, tempF: figure(r.tempF), wind: station(r.wind, 'mph'), seen: station(r.seen, 'miles'), measured: station(r.measured, 'miles') }));
}

// may: false until the person said yes to this office on this computer, and until then nothing is sent
export function skyOf({ project, get = fromService, read = settings, now = Date.now, may = () => true }) {
  let timer = null, tried = null, outside = '', found = null;
  const file = () => path.join(officeDir(project), 'weather.json');
  const stored = () => { const s = read(project).sky; return s && typeof s === 'object' ? s : {}; };
  const onOf = (s) => Object.fromEntries(PARTS.map((p) => [p, (p === 'fm' || s.answer === 'yes') && s.on?.[p] === true]));
  // the only place the place is looked at, and only after a yes
  const placeOf = (s) => { if (s.answer !== 'yes') return null; const p = s.place; return Array.isArray(p) && tenth(p[0], 90) !== null && tenth(p[1], 180) !== null ? [tenth(p[0], 90), tenth(p[1], 180)] : null; };
  const same = (a, b) => !!a && !!b && a[0] === b[0] && a[1] === b[1];
  const wantedAt = () => { const s = stored(); return may() && onOf(s).weather ? placeOf(s) : null; };
  async function tick() {
    const at = wantedAt();
    if (!at || (tried && same(tried.at, at) && now() - tried.when < QUARTER)) return;
    const kept = readFile(file());
    // one dated ahead is asked for again, or a planted one would stand in for the reading
    if (!tried && same(kept.at, at) && Math.abs(now() - Date.parse(kept.time)) < QUARTER) return;
    tried = { at, when: now() }; outside = '';
    try {
      const got = await once(at[0], at[1], { get, now: now() });
      // the place or the switch may have changed while the service was thinking
      if (same(wantedAt(), at)) write(file(), JSON.stringify({ ...got, at }, null, 1));
    } catch (e) { if (e.outside && same(wantedAt(), at)) outside = OUTSIDE; }
  }
  function drop() { remove(file()); remove(file() + '.broken'); tried = null; outside = ''; }
  // spare copies of damaged files, and what a write that was killed half way left
  function spares() {
    const dir = officeDir(project);
    for (const f of fs.readdirSync(dir)) if (/^(settings|weather)\.json\.(broken|(broken\.)?[0-9a-f]{12}\.tmp)$/.test(f)) remove(path.join(dir, f));
  }
  const keep = (sky) => change(project, { sky });
  return {
    tick,
    start() { tick(); timer = setInterval(tick, 60000); timer.unref(); },
    stop() { clearInterval(timer); },
    view() {
      const s = stored(), on = onOf(s), place = placeOf(s), kept = on.weather && place ? readFile(file()) : null;
      // the file is in the project and may hold anything: figures must be figures, and a time far ahead is no reading
      const age = kept ? now() - Date.parse(kept.time) : NaN;
      const good = kept && same(kept.at, place) && age <= OLD && age >= -YEAR ? figures(kept) : null;
      const told = found; found = null; // told once, to the one who typed
      return { ...(told || {}), answer: s.answer === 'yes' || s.answer === 'no' ? s.answer : null, place, ...(place && typeof s.city === 'string' ? { city: s.city.slice(0, 120) } : {}), on, weather: good && asNow(good, now()), note: on.weather && !good ? outside || NONE : '' };
    },
    // one press on the computer; false: it cannot be done
    act(b) {
      const s = stored(), fm = s.on?.fm === true ? { fm: true } : {};
      // a search: told once to the one who typed, kept nowhere, sent nowhere
      if (typeof b.find === 'string') { const why = zipWhy(b.find); found = why ? { found: [], why } : { found: findCity(b.find) }; return true; }
      if (typeof b.big === 'string') { found = { found: bigCities(b.big) }; return true; }
      // the answer first: writing it over a damaged file makes a spare copy (store.mjs), which can hold the place too
      if (b.no === true || b.forget === true) { keep({ answer: 'no', on: fm }); drop(); spares(); return true; }
      if (b.yes) {
        const city = b.yes.city === undefined ? null : cityById(b.yes.city);
        if (city === undefined) return false;
        const lat = tenth(city ? city.place[0] : b.yes.lat, 90), lon = tenth(city ? city.place[1] : b.yes.lon, 180);
        if (lat === null || lon === null) return false;
        const before = placeOf(s);
        if (!same(before, [lat, lon])) drop();
        // a city chosen by name brings its sun, moon and stars; the weather, which sends the place, waits for its own switch
        keep({ answer: 'yes', place: [lat, lon], ...(city ? { city: `${city.name}, ${city.of}` } : {}), on: s.answer === 'yes' ? { ...s.on } : city ? { sun: true, moon: true, stars: true, ...fm } : fm });
        spares(); // a damaged or half written copy could still hold the old place
        tick();
        return true;
      }
      if (!PARTS.includes(b.on) || typeof b.value !== 'boolean' || (b.on !== 'fm' && s.answer !== 'yes')) return false;
      keep({ ...s, on: { ...s.on, [b.on]: b.value } });
      if (b.on === 'weather' && b.value) tick();
      return true;
    },
  };
}
