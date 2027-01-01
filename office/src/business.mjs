// The one file that fits the office to a business: <project>/.office/business.json. Optional. A wrong value is named in one
// plain sentence and left out; everything else still works. The office only reads this file, it never writes it.
import fs from 'node:fs'; import path from 'node:path';
import { ROOMS, suggestRoom } from './rooms.mjs';
import { STANDARD } from './limits.mjs';

const KEYS = ['name', 'rooms', 'agents', 'panels', 'seats', 'others', 'limits'];
// what "limits" may set, each a whole number in a range
export const LIMITS = { quietMinutes: [1, 120], silentMinutes: [5, 720], givenUpHours: [1, 24], seats: [1, 200], seenDays: [1, 365], panelLines: [1, 10] };
export const PANELS = ['needs', 'running', 'silent', 'listed', 'done', 'stopped'];
const object = (v) => v && typeof v === 'object' && !Array.isArray(v);
const text = (v, max) => (typeof v === 'string' ? v.replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max) : '');
const q = (v) => `"${typeof v === 'object' ? '' : String(v).slice(0, 40)}"`;

// names: the agents found, or null when they are not needed
export function business(project, names = null) {
  const out = { name: '', rooms: null, agents: new Map(), panels: {}, seats: null, limits: {}, others: [], wrong: [] };
  const no = (why) => out.wrong.push(why);
  const file = path.join(project, '.office', 'business.json');
  let raw;
  try {
    const s = fs.lstatSync(file);
    if (!s.isFile() || s.size > 64 << 10) { no('business.json is a link, a folder or too large, so none of it is used.'); return out; }
    raw = fs.readFileSync(file, 'utf8');
  } catch (e) { if (e.code !== 'ENOENT') no('business.json could not be read, so none of it is used.'); return out; }
  let j;
  try { j = JSON.parse(raw.replace(/^\uFEFF/, '')); } catch { j = null; }
  if (!object(j)) { no('business.json is not plain JSON with { } around it, so none of it is used.'); return out; }
  for (const k of Object.keys(j)) if (!KEYS.includes(k)) no(`${q(k)} is not something business.json can set.`);

  if (j.name !== undefined) { out.name = text(j.name, 60); if (!out.name) no('The office name has to be some words in quotes.'); }

  if (j.rooms !== undefined) {
    if (!Array.isArray(j.rooms)) no('"rooms" has to be a list.');
    else {
      const kept = [];
      j.rooms.forEach((r, i) => {
        const name = text(r?.name, 24);
        if (!name) return no(`Room ${i + 1} has no name, so it is left out.`);
        if (kept.some((k) => k.name.toLowerCase() === name.toLowerCase())) return no(`Two rooms are called ${q(name)}; the second is left out.`);
        if (kept.length >= 500) return no(`There can be at most 500 rooms; ${q(name)} is left out.`);
        let words = [];
        if (r.words !== undefined) {
          if (Array.isArray(r.words)) words = r.words.map((w) => text(w, 30).toLowerCase()).filter(Boolean);
          if (!Array.isArray(r.words) || words.length !== r.words.length) no(`The words of room ${q(name)} have to be a list of words in quotes.`);
        }
        // the first nine take the standard rooms' places and looks; the others take the looks their name suggests
        const id = Object.keys(ROOMS)[kept.length] || 'r' + (kept.length + 1);
        kept.push({ id, name, words, ...(ROOMS[id] ? {} : { kind: suggestRoom(name) }) });
      });
      if (kept.length) out.rooms = kept;
    }
  }
  const rooms = out.rooms || Object.entries(ROOMS).map(([id, r]) => ({ id, name: r.name }));

  // agents on a platform with no file here: the person's own words about them
  if (j.others !== undefined) {
    if (!Array.isArray(j.others)) no('"others" has to be a list.');
    else j.others.forEach((o, i) => {
      const name = text(o?.name, 60).replace(/#/g, ' ').trim(), what = text(o?.what, 200), where = text(o?.where, 60);
      if (out.others.length >= 40) { if (i === 40) no('"others" can hold at most 40; the rest are left out.'); return; }
      if (!name) return no(`Entry ${i + 1} in "others" has no name, so it is left out.`);
      if (!what) return no(`${q(name)} in "others" needs "what": what it does, in quotes.`);
      if (!where) return no(`${q(name)} in "others" needs "where": where it runs, in quotes.`);
      let room = null;
      if (o.room !== undefined) {
        room = rooms.find((r) => r.name.toLowerCase() === text(o.room, 24).toLowerCase())?.id || null;
        if (!room) no(`There is no room called ${q(text(o.room, 24))}, so ${q(name)} is seated by what it does.`);
      }
      out.others.push({ name, what, where, room });
    });
  }

  if (j.agents !== undefined) {
    if (!object(j.agents)) no('"agents" has to pair an agent\'s name with a room\'s name.');
    else for (const [agent, room] of Object.entries(j.agents)) {
      const to = rooms.find((r) => r.name.toLowerCase() === text(room, 24).toLowerCase());
      if (names && !names.includes(agent) && !out.others.some((o) => o.name === agent)) no(`No agent is called ${q(agent)}.`);
      else if (!to) no(`There is no room called ${q(room)}, so ${q(agent)} is seated as usual.`);
      else out.agents.set(agent, to.id);
    }
  }
  if (j.panels !== undefined) {
    if (!object(j.panels)) no('"panels" has to pair a panel\'s name with true or false.');
    else for (const [k, v] of Object.entries(j.panels)) {
      if (!PANELS.includes(k)) no(`There is no panel called ${q(k)}. The panels are ${PANELS.join(', ')}.`);
      else if (typeof v !== 'boolean') no(`The panel ${q(k)} has to be true or false.`);
      else out.panels[k] = v;
    }
  }
  if (j.seats !== undefined) {
    if (Number.isInteger(j.seats) && j.seats >= 1 && j.seats <= 200) out.seats = j.seats;
    else no('"seats" has to be a whole number from 1 to 200.');
  }
  if (j.limits !== undefined) {
    if (!object(j.limits)) no('"limits" has to pair a limit\'s name with a whole number.');
    else for (const [k, v] of Object.entries(j.limits)) {
      const range = Object.hasOwn(LIMITS, k) && LIMITS[k];
      if (!range) no(`There is no limit called ${q(k)}. The limits are ${Object.keys(LIMITS).join(', ')}.`);
      else if (!Number.isInteger(v) || v < range[0] || v > range[1]) no(`"${k}" has to be a whole number from ${range[0]} to ${range[1]}.`);
      else out.limits[k] = v;
    }
    // quiet comes before silent, and silent before given up
    const l = out.limits, minutes = () => [l.quietMinutes ?? STANDARD.quiet / 60e3, l.silentMinutes ?? STANDARD.stuck / 60e3, (l.givenUpHours ?? STANDARD.give / 3600e3) * 60];
    let [quiet, silent, gone] = minutes();
    if (quiet >= silent) { no(`Quiet (${quiet} min) has to be less than silent (${silent} min), so the standard numbers are used for both.`); delete l.quietMinutes; delete l.silentMinutes; [quiet, silent, gone] = minutes(); }
    if (silent >= gone) { no(`Silent (${silent} min) has to be less than given up (${gone / 60} h), so the standard numbers are used for both.`); delete l.silentMinutes; delete l.givenUpHours; }
  }
  return out;
}
