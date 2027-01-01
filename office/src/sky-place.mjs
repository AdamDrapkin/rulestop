// The places that ship with the office, and the two ways to choose one of them. Nothing here is kept or sent.
import fs from 'node:fs';

// The cities that ship with the office (assets/cities.json, GeoNames, CC BY 4.0). A typed name is looked up here, by the office
// program on this computer; it is not kept and goes nowhere. Read on the first name typed, not before.
let cities = null;
const plain = (t) => String(t).normalize('NFD').replace(/[\u0300-\u036f'’.]/g, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().replace(/^saint /, 'st ');
function all() {
  if (cities) return cities;
  const f = JSON.parse(fs.readFileSync(new URL('../assets/cities.json', import.meta.url), 'utf8'));
  const from = (rows, names, kind) => rows.map((r, i) => { const [name, code, lat, lon] = r.split('|'); return { id: kind + i, name, key: plain(name), code, of: names[code], place: [Number(lat), Number(lon)] }; });
  cities = [...from(f.us, f.states, 'us'), ...from(f.world, f.countries, 'w')];
  return cities;
}
// every city of just that name, the United States first and the largest first, then up to twelve that begin with it. "Portland, Maine" and "Portland ME" ask for one.
export function findCity(typed) {
  const [first, ...rest] = String(typed).slice(0, 80).split(','), words = plain(first).split(' '), said = plain(rest.join(' '));
  if (!words[0]) return [];
  const within = (c, w) => !w || plain(c.of) === w || c.code.toLowerCase() === w;
  const look = (key, w) => { const inside = all().filter((c) => c.key.startsWith(key) && within(c, w)); const same = inside.filter((c) => c.key === key); return [...same, ...inside.filter((c) => c.key !== key).slice(0, 12)]; };
  let got = look(words.join(' '), said);
  for (let n = words.length - 1; !got.length && !said && n > 0; n--) got = look(words.slice(0, n).join(' '), words.slice(n).join(' '));
  const label = (c) => `${c.name}, ${c.of}`, times = {};
  for (const c of got) times[label(c)] = (times[label(c)] || 0) + 1;
  // two of one name in one state are told apart by their numbers
  return got.map((c) => ({ id: c.id, label: label(c) + (times[label(c)] > 1 ? ` (${c.place.join(', ')})` : '') }));
}

// one of the list, by the id a button carries
export const cityById = (id) => all().find((c) => c.id === id);
// the ten largest cities of a state ("Texas", "TX") or a country ("France"). The list is kept largest first.
export function bigCities(typed) {
  const said = plain(String(typed).slice(0, 80));
  if (!said) return [];
  const state = all().filter((c) => c.id.startsWith('us') && (plain(c.of) === said || c.code.toLowerCase() === said)).slice(0, 10);
  const country = all().filter((c) => c.id.startsWith('w') && plain(c.of) === said).slice(0, 10);
  return [...state, ...country].map((c) => ({ id: c.id, label: `${c.name}, ${c.of}` }));
}
// there is no table of zip codes here, so a typed one is said to be unknown, never guessed at
export const zipWhy = (typed) => (/\b\d{5}\b/.test(String(typed)) || /^[\d\s-]+$/.test(String(typed).trim()) ? 'Zip codes are not known yet. Type the name of your town.' : '');
