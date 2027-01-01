// The weather, asked of the US National Weather Service (api.weather.gov, public domain) by this program, never by the page.
// What is sent: the place rounded to a tenth of a degree, and a plain program name. It covers the United States only.
// The sky is the service's forecast for this hour; temperature and wind are the nearest station's. A station within ten
// miles that saw rain, snow, fog or thunder just now says the sky instead. No station further off speaks for anything.
const UA = 'rulestop-office (plain script)';
const API = 'https://api.weather.gov';
const COMPASS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
const cToF = (c) => (typeof c === 'number' ? Math.round((c * 9) / 5 + 32) : null);
const kmhToMph = (v) => (typeof v === 'number' ? Math.round(v * 0.621371) : null);
const num = (q) => (q && typeof q.value === 'number' && Number.isFinite(q.value) ? q.value : null);
const compass = (deg) => (typeof deg === 'number' ? COMPASS[Math.round(((deg % 360) + 360) % 360 / 22.5) % 16] : null);

// The service's words for the sky, in the reader's words (SKIES in the data file). Anything else is "unknown".
export function skyOf(text, present = []) {
  const s = [text, ...(present || []).map((p) => `${p.intensity || ''} ${p.weather || ''}`)].join(' ').toLowerCase();
  if (/thunder/.test(s)) return 'thunder';
  if (/hail|ice pellet|sleet/.test(s)) return 'hail';
  if (/snow|flurr/.test(s)) return 'snow';
  if (/heavy (rain|shower)|heavy.*rain/.test(s)) return 'heavy-rain';
  if (/rain|drizzle|shower/.test(s)) return 'rain';
  if (/fog|mist/.test(s)) return 'fog';
  if (/cloud|overcast/.test(s)) return 'cloudy';
  if (/clear|sunny|fair/.test(s)) return 'clear';
  return 'unknown';
}

// obs is the service's latest observation (its "properties"), alerts its active-alerts "features". Pure: no network.
export function readingFrom(obs, alerts, nowIso) {
  const p = obs || {};
  const temp = num(p.temperature), heat = num(p.heatIndex), chill = num(p.windChill);
  const feels = heat != null ? heat : chill != null ? chill : temp;
  const warnings = (alerts || []).map((f) => f && f.properties).filter(Boolean)
    .map((a) => ({ event: String(a.event || ''), headline: a.headline ? String(a.headline) : null, ends: a.ends || a.expires || null })).filter((w) => w.event);
  const time = nowIso;                            // when we asked: stations report about hourly, so the age the page checks is the age of our look
  return {
    sky: skyOf(p.textDescription, p.presentWeather),
    tempF: cToF(temp),
    feelsLikeF: cToF(feels),                      // dress follows "feels like"
    wind: { mph: kmhToMph(num(p.windSpeed)), gustMph: kmhToMph(num(p.windGust)), from: compass(num(p.windDirection)) },  // the gust: hats held over 25 mph
    warnings,
    time,
    words: String(p.textDescription || ''),       // the service's own words, so "Partly Cloudy" is not drawn as overcast
    observedAt: p.timestamp || null,
    from: 'station',
    source: 'National Weather Service',
    place: p.stationName || null,
  };
}

// The forecast for this hour, from the same service. The first of
// "Fog then Sunny" is this hour's. Rain or snow that is only a chance (under 60 percent) is not drawn: the sky stays unknown.
export function forecastReading(periods, alerts, nowIso) {
  const now = Date.parse(nowIso), h = (periods || []).find((x) => Date.parse(x.startTime) <= now && now < Date.parse(x.endTime));
  if (!h) return null;
  const words = String(h.shortForecast || '').split(/ then /i)[0];
  let sky = skyOf(words);
  if (['rain', 'heavy-rain', 'snow', 'hail', 'thunder'].includes(sky) && !(h.probabilityOfPrecipitation?.value >= 60)) sky = 'unknown';
  const tempF = typeof h.temperature === 'number' ? (h.temperatureUnit === 'C' ? cToF(h.temperature) : h.temperature) : null;
  const mph = Math.max(...(String(h.windSpeed || '').match(/\d+/g) || []).map(Number), -1);
  return { ...readingFrom({}, alerts, nowIso), sky, tempF, feelsLikeF: tempF, wind: { mph: mph < 0 ? null : mph, gustMph: null, from: h.windDirection || null },
    words, observedAt: h.startTime, from: 'forecast', source: 'National Weather Service forecast for this hour', place: null };
}

export async function get(url) {
  if (!String(url).startsWith(API + '/')) throw new Error('not the weather service: nothing is sent there');
  const r = await fetch(url, { headers: { 'User-Agent': UA, Accept: 'application/geo+json' }, signal: AbortSignal.timeout(20000) });
  if (!r.ok) throw Object.assign(new Error('the weather service answered ' + r.status), { status: r.status });
  return r.json();
}
const OLD_MS = 2 * 3600000; // an observation older than this is not the weather now
// rain, snow, fog or thunder stops within the hour: only a report this new says it is so now
const SEEN_MS = 40 * 60000, SEEN = ['rain', 'heavy-rain', 'snow', 'hail', 'thunder', 'fog'];
// a kept reading ages: what a station saw falling, or the fog, is only cloud once the sighting is that old (sky-draw.js has the same rule)
export const asNow = (r, now) => (r.from === 'station' && SEEN.includes(r.sky) && now - Date.parse(r.observedAt) > SEEN_MS ? { ...r, sky: 'cloudy', words: 'Cloudy' } : r);
const NEAR = 10, ASKED = 6; // miles; the most stations asked
const tenth = (v) => Math.round(v * 10) / 10;
// miles from the rounded point to a station; one with no place of its own is not near
function milesTo(lat, lon, st) {
  const c = st?.geometry?.coordinates;
  if (!Array.isArray(c) || !Number.isFinite(c[0]) || !Number.isFinite(c[1])) return Infinity;
  const rad = Math.PI / 180, h = Math.sin(((c[1] - lat) * rad) / 2) ** 2 + Math.cos(lat * rad) * Math.cos(c[1] * rad) * Math.sin(((c[0] - lon) * rad) / 2) ** 2;
  return 2 * 3958.8 * Math.asin(Math.sqrt(h));
}
// the recent reports of the stations within ten miles, nearest first
async function nearby(ask, url, lat, lon, now) {
  const got = [];
  try {
    const list = ((await ask(url)).features || []).map((st) => ({ st, miles: milesTo(lat, lon, st) })).filter((x) => x.miles <= NEAR).sort((a, b) => a.miles - b.miles).slice(0, ASKED);
    for (const { st, miles } of list) {
      try {
        const o = (await ask(`${st.id}/observations/latest`)).properties, age = now - Date.parse(o?.timestamp);
        if (age <= OLD_MS) got.push({ o, age, miles, name: st.properties?.name || null, sky: skyOf(o.textDescription, o.presentWeather) });
      } catch {}
    }
  } catch {}
  return got;
}
const whence = (n) => (n ? { name: n.name, miles: Math.round(n.miles), at: n.o.timestamp } : null);

// one reading for a rounded place, or an error. An error with .outside: the service does not cover the place.
export async function once(latitude, longitude, { get: ask = get, now = Date.now() } = {}) {
  const lat = tenth(latitude), lon = tenth(longitude); // whatever it is given, nothing finer is sent
  let pt;
  try { pt = await ask(`${API}/points/${lat},${lon}`); } catch (e) { if (e.status === 404) e.outside = true; throw e; }
  let alerts = []; try { alerts = (await ask(`${API}/alerts/active?point=${lat},${lon}`)).features || []; } catch {}
  const nowIso = new Date(now).toISOString();
  let forecast = null;
  if (pt.properties.forecastHourly) { try { forecast = forecastReading((await ask(pt.properties.forecastHourly)).properties.periods, alerts, nowIso); } catch {} }
  const near = await nearby(ask, pt.properties.observationStations, lat, lon, now);
  const warm = near.filter((n) => num(n.o.temperature) != null);
  const measured = warm.find((n) => num(n.o.windSpeed) != null) || warm[0];
  const justSeen = (n) => n.age <= SEEN_MS && SEEN.includes(n.sky);
  // with no forecast, the nearest station that says anything of the sky does
  const seen = near.find(justSeen) || (forecast ? undefined : near.find((n) => n.sky !== 'unknown'));
  if (!forecast && !seen && !measured) throw new Error('no station within ten miles and no forecast gave a reading');
  const reading = forecast || readingFrom({}, alerts, nowIso);
  if (measured) { const { tempF, feelsLikeF, wind } = readingFrom(measured.o, alerts, nowIso); Object.assign(reading, { tempF, feelsLikeF, wind }); }
  if (seen) {
    const old = SEEN.includes(seen.sky) && !justSeen(seen); // an old report of rain is only cloud
    Object.assign(reading, { sky: old ? 'cloudy' : seen.sky, words: old ? 'Cloudy' : String(seen.o.textDescription || ''), observedAt: seen.o.timestamp, from: 'station', source: 'National Weather Service' });
  }
  return { ...reading, measured: whence(measured), seen: whence(seen), place: (seen || measured)?.name ?? null };
}
