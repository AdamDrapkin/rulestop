// The person's own records: <project>/.office/records/, one plain JSON file for each part. A part has a name, a kind and
// entries. A figure is only ever one that was entered, or a count of entries. A file that cannot be used is said so on its
// card and left as it was.
import fs from 'node:fs'; import path from 'node:path'; import { randomBytes } from 'node:crypto';
import { officeDir, write, remove } from './store.mjs';
import { mask, BLANK } from './mask.mjs';

export const KINDS = { figure: 'A figure', list: 'A list', states: 'A list with open and done', dates: 'Dates coming up' };
const MAX = { file: 256 << 10, parts: 40, entries: 500, name: 40, text: 200 };
const NUMBER = /^([$€£]?-?\d[\d,]{0,14}(?:\.\d{1,4})?%?)(?:\s+|$)/;
export class No extends Error {} // a refusal whose words may be shown to the person
const no = (why) => { throw new No(why); };
const clean = (v, max) => (typeof v === 'string' ? v.replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g, ' ').trim().slice(0, max) : '');
const object = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
const dated = (v) => { if (typeof v !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(v)) return false; const t = new Date(v + 'T00:00:00Z'); return !isNaN(t) && t.toISOString().startsWith(v); };

export const folder = (project) => path.join(project, '.office', 'records');
// false: not there yet. A link anywhere on the way is refused.
function there(project) {
  for (const dir of [path.join(project, '.office'), folder(project)]) {
    let s; try { s = fs.lstatSync(dir); } catch { return false; }
    if (!s.isDirectory()) no('The records folder is a link or a file, so nothing is read or written there.');
  }
  return true;
}
function make(project) {
  officeDir(project); there(project);
  fs.mkdirSync(folder(project), { recursive: true });
}
const fileOf = (project, id) => {
  if (typeof id !== 'string' || !/^[\p{L}\p{N}][\p{L}\p{N}-]{0,59}$/u.test(id)) no('There is no card by that name.');
  return path.join(folder(project), id + '.json');
};

// one entry as the file holds it, or null when it cannot be used
function entry(e, kind) {
  if (!object(e) || typeof e.id !== 'string' || !/^[\w-]{1,40}$/.test(e.id)) return null;
  const out = { id: e.id, text: clean(e.text, MAX.text) };
  if (e.by === 'agent') out.by = 'agent';
  if (kind === 'figure') { const v = clean(e.value, 30), m = v.match(NUMBER); if (!m || m[1] !== v) return null; out.value = v; if (dated(e.on)) out.on = e.on; return out; }
  if (!out.text) return null;
  if (kind === 'dates') { if (!dated(e.date)) return null; out.date = e.date; }
  if (kind === 'states') out.state = e.state === 'done' ? 'done' : 'open';
  return out;
}
// an entry as it is sent to the page
function shown(e, kind) {
  const x = entry(e && typeof e === 'object' ? { ...e, text: mask(e.text), value: mask(e.value) } : e, kind);
  return x || (entry(e, kind) && { ...entry(e, kind), text: BLANK });
}
function load(file) {
  let s; try { s = fs.lstatSync(file); } catch { return { wrong: 'This card is no longer there.' }; }
  if (!s.isFile()) return { wrong: 'This is a link or a folder, not a plain file, so it is not opened.' };
  if (s.size > MAX.file) return { wrong: 'This file is too large to open.' };
  let raw; try { raw = fs.readFileSync(file, 'utf8'); } catch { return { wrong: 'This file could not be read.' }; }
  if (!raw.trim()) return { wrong: 'This file is empty.' };
  let j; try { j = JSON.parse(raw.replace(/^\uFEFF/, '')); } catch { return { wrong: 'This file is broken: it is not plain JSON.' }; }
  if (!object(j) || !clean(j.name, MAX.name) || !Object.hasOwn(KINDS, j.kind) || !Array.isArray(j.entries)) return { wrong: 'This file is not one of the office\'s cards.' };
  return { raw, data: j };
}
const COLUMN = /^(item|items|name|title|task|job|thing|product|sku|description|details|note|notes|what|client|customer|supplier|vendor|who|owner|count|qty|quantity|number|no\.?|stock|amount|price|cost|total|date|day|due|when|status|state|type|category|priority|phone|email|address)$/i;
// a list the person already has: a .csv or .md file inside the project, read and never written
function theirs(project, from) {
  const bad = (why) => no(`${clean(from, 80)}: ${why}`);
  if (typeof from !== 'string' || !/\.(csv|md)$/i.test(from)) bad('only a .csv or .md file can be shown.');
  let root, file, s;
  try { root = fs.realpathSync(project); file = fs.realpathSync(path.resolve(root, from)); s = fs.statSync(file); } catch { bad('there is no such file in this folder.'); }
  if (!file.startsWith(root + path.sep) || !/\.(csv|md)$/i.test(file)) bad('only a file inside this project can be shown.');
  if (!s.isFile() || s.size > MAX.file) bad('the file is too large to show.');
  const lines = fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/);
  const cells = (l) => [...l.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map((m) => (m[1] !== undefined ? m[1].replace(/""/g, '"') : m[2]).trim()).filter(Boolean);
  const csv = /\.csv$/i.test(file);
  let table = csv ? lines.filter((l) => l.trim()).map(cells) : [], columns = '';
  // a first row is taken for column names only when every cell is one, and then it is still shown, above the lines
  if (table.length && table[0].length && table[0].every((c) => COLUMN.test(c))) { columns = clean(mask(table[0].join(' · ')), MAX.text); table = table.slice(1); }
  const rows = csv
    ? table.map((c) => ({ text: c.join(' · ') }))
    : lines.map((l) => l.match(/^\s*(?:[-*+]|\d+\.)\s+(?:\[([ xX])\]\s+)?(.+)$/)).filter(Boolean).map((m) => ({ text: m[2], ...(m[1] && m[1] !== ' ' ? { state: 'done' } : {}) }));
  return { columns, entries: rows.map((r, i) => ({ ...r, id: 'f' + i, text: clean(mask(r.text), MAX.text) })).filter((r) => r.text).slice(0, MAX.entries) };
}
const sorted = (kind, list) => (kind === 'dates' ? [...list].sort((a, b) => a.date.localeCompare(b.date)) : list);
const figureOf = (kind, list) => (kind === 'figure' ? list.at(-1)?.value ?? null : list.length ? String(list.filter((e) => e.state !== 'done').length) : null);

function part(project, id, file) {
  const got = load(file);
  if (got.wrong) return { id, name: id, kind: 'list', entries: [], figure: null, wrong: got.wrong, at: 0 };
  const j = got.data;
  if (j.from !== undefined) {
    const at_ = typeof j.at === 'object' ? 0 : Number(j.at) || 0; // an object here has no number
    const out = { id, name: mask(clean(j.name, MAX.name)), kind: 'list', from: mask(clean(j.from, 200)), entries: [], figure: null, at: at_ };
    try { const got_ = theirs(project, j.from); out.entries = got_.entries; if (got_.columns) out.columns = got_.columns; out.figure = figureOf('list', out.entries); }
    catch (e) { out.wrong = e instanceof No ? e.message : 'The list file could not be read.'; }
    return out;
  }
  const all = j.entries.slice(0, MAX.entries).map((e) => shown(e, j.kind)).filter(Boolean);
  const out = { id, name: mask(clean(j.name, MAX.name)), kind: j.kind, entries: sorted(j.kind, all), figure: figureOf(j.kind, all), at: typeof j.at === 'object' ? 0 : Number(j.at) || 0 };
  if (all.length < j.entries.length) out.wrong = `${j.entries.length - all.length} of the entries in this file could not be used and are left out.`;
  return out;
}
export function list(project) {
  const out = { parts: [], wrong: [] };
  let names;
  try { if (!there(project)) return out; names = fs.readdirSync(folder(project)).sort(); }
  catch (e) { out.wrong.push(e instanceof No ? e.message : 'The records folder could not be read.'); return out; }
  for (const name of names) {
    if (name.startsWith('.') || name.endsWith('.tmp') || name === AWAY) continue;
    const id = name.slice(0, -5);
    if (!name.endsWith('.json') || !/^[\p{L}\p{N}][\p{L}\p{N}-]{0,59}$/u.test(id)) { out.wrong.push(`${clean(name, 60)} in the records folder is not a card, so it is not opened.`); continue; }
    if (out.parts.length >= MAX.parts) { out.wrong.push(`Only ${MAX.parts} cards are shown.`); break; }
    out.parts.push(part(project, id, path.join(folder(project), name)));
  }
  out.parts.sort((a, b) => a.at - b.at || a.id.localeCompare(b.id));
  return out;
}

// every change goes through here; what it gives back is enough to take it back once
function save(file, before, data) {
  const text = data === null ? null : JSON.stringify(data, null, 1);
  if (text !== null && Buffer.byteLength(text) > MAX.file) no('This card is full.');
  text === null ? remove(file) : write(file, text);
  return { file, before, after: text };
}
export function takeBack(change) {
  if (change.moved) {
    if (!fs.existsSync(change.moved) || fs.existsSync(change.file)) no('This card has changed since, so it is left as it is.');
    return fs.renameSync(change.moved, change.file);
  }
  let now = null; try { now = fs.readFileSync(change.file, 'utf8'); } catch {}
  if (now !== change.after) no('This card has changed since, so it is left as it is.');
  change.before === null ? remove(change.file) : write(change.file, change.before);
}

let last = 0;
export function addPart(project, name, kind, from) {
  name = clean(name, MAX.name);
  if (!name) no('A card needs a name.');
  if (!Object.hasOwn(KINDS, kind)) no('There is no kind of card by that name.');
  if (from !== undefined) { theirs(project, from); kind = 'list'; }
  make(project);
  const { parts } = list(project);
  if (parts.some((p) => p.name.toLowerCase() === name.toLowerCase())) no(`There is already a card called ${name}.`);
  if (parts.length >= MAX.parts) no(`There can be at most ${MAX.parts} cards.`);
  let id = name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'card';
  while (fs.existsSync(fileOf(project, id))) id = id.slice(0, 40) + '-' + randomBytes(3).toString('hex');
  last = Math.max(Date.now(), last + 1); // cards stay in the order they were made
  return { id, ...save(fileOf(project, id), null, { name, kind, at: last, ...(from !== undefined ? { from } : {}), entries: [] }) };
}
// the cards a person ticked: each made once, empty; one that cannot be made is passed over
export function addCards(project, cards) {
  for (const c of Array.isArray(cards) ? cards.slice(0, 20) : []) try { addPart(project, c?.name, c?.kind, c?.from); } catch (e) { if (!(e instanceof No) || c?.from !== undefined) throw e; } // a file that cannot be shown is said
}
function open(project, id) {
  const file = fileOf(project, id);
  if (!there(project)) no('There is no card by that name.');
  const got = load(file);
  if (got.wrong) no(got.wrong);
  return { file, ...got };
}
// what the person or their agent wrote, checked for the card's kind. `old` is the entry being changed.
function filled(kind, b, old = {}) {
  const out = { ...old };
  if (b.text !== undefined) {
    const text = clean(b.text, MAX.text);
    if (kind === 'figure') {
      const m = text.match(NUMBER);
      if (!m) no('Start the line with the number, such as 1250 or $1,250.');
      out.value = m[1]; out.text = text.slice(m[0].length);
    } else if (!text) no('Write a line first.');
    else out.text = text;
  } else if (old.id === undefined) no('Write a line first.');
  if (kind === 'dates') { out.date = b.date ?? old.date; if (!dated(out.date)) no('Give the date as a day, such as 2027-01-31.'); }
  if (kind === 'states') { out.state = b.state ?? old.state ?? 'open'; if (!['open', 'done'].includes(out.state)) no('It is open or done.'); }
  return out;
}
// the day here, as YYYY-MM-DD: a figure keeps it, so that the next one can say since when it moved
const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
export function addEntry(project, id, b, by) {
  const { file, raw, data } = open(project, id);
  if (data.from !== undefined) no('This card shows a file of yours, read only. Change the file itself.');
  if (data.entries.length >= MAX.entries) no('This card is full.');
  const made = { id: randomBytes(6).toString('hex'), ...filled(data.kind, object(b) ? b : {}), ...(by === 'agent' ? { by } : {}), ...(data.kind === 'figure' ? { on: today() } : {}) };
  return { entry: made.id, ...save(file, raw, { ...data, entries: [...data.entries, made] }) };
}
function at(data, entryId) {
  const i = data.entries.findIndex((e) => object(e) && e.id === entryId);
  if (i < 0) no('That line is no longer on the card.');
  return i;
}
// The page sends back what it was shown. A line sent back untouched keeps what the file holds; a mask is never written.
function kept(kind, b, old) {
  const whole = String(kind === 'figure' ? `${old.value} ${old.text || ''}` : old.text ?? '');
  if (b.text === undefined || mask(whole) === whole) return b;
  if (clean(b.text, MAX.text) === clean(mask(whole), MAX.text)) return { ...b, text: undefined };
  if (String(b.text).includes(BLANK)) no(`This line holds a key or password that is not shown. Write the line without ${BLANK}, or change it in the card's file.`);
  return b;
}
export function changeEntry(project, id, entryId, b) {
  const { file, raw, data } = open(project, id), i = at(data, entryId), entries = [...data.entries];
  entries[i] = filled(data.kind, kept(data.kind, b, entries[i]), entries[i]);
  return save(file, raw, { ...data, entries });
}
// Nothing a person entered is deleted by a press: a line taken out stays in its card's file under "removed",
// and a removed card's file is moved to records/removed/. Both can be put back.
const AWAY = 'removed';
const outOf = (data) => (Array.isArray(data.removed) ? data.removed.filter(object) : []);
export function takeOut(project, id, entryId) {
  const { file, raw, data } = open(project, id), i = at(data, entryId);
  return save(file, raw, { ...data, entries: data.entries.filter((_, n) => n !== i), removed: [...outOf(data), data.entries[i]] });
}
export function putBack(project, id, entryId) {
  const { file, raw, data } = open(project, id), out = outOf(data), i = at({ entries: out }, entryId);
  if (data.entries.length >= MAX.entries) no('This card is full.');
  return save(file, raw, { ...data, entries: [...data.entries, out[i]], removed: out.filter((_, n) => n !== i) });
}
function awayFolder(project) {
  const dir = path.join(folder(project), AWAY);
  let s; try { s = fs.lstatSync(dir); } catch { fs.mkdirSync(dir); return dir; }
  if (!s.isDirectory()) no('The folder for removed cards is a link or a file, so nothing is moved there.');
  return dir;
}
const freeName = (dir, id) => { let out = id; while (fs.existsSync(path.join(dir, out + '.json'))) out = id.slice(0, 40) + '-' + randomBytes(3).toString('hex'); return path.join(dir, out + '.json'); };
function move(from, to) {
  let s; try { s = fs.lstatSync(from); } catch { no('There is no card by that name.'); }
  if (!s.isFile()) no('This is a link or a folder, not a plain file, so it is left where it is.');
  fs.renameSync(from, to);
  return { file: from, moved: to };
}
export function dropPart(project, id) {
  const file = fileOf(project, id);
  if (!there(project)) no('There is no card by that name.');
  return move(file, freeName(awayFolder(project), id));
}
export function restorePart(project, id) {
  fileOf(project, id);
  if (!there(project)) no('There is no card by that name.');
  return move(path.join(awayFolder(project), id + '.json'), freeName(folder(project), id));
}
// what can be put back: cards that were removed, and lines taken out of the cards that are there
export function removed(project) {
  const out = { cards: [], lines: [] };
  try {
    if (!there(project)) return out;
    const dir = path.join(folder(project), AWAY);
    if (fs.existsSync(dir) && fs.lstatSync(dir).isDirectory()) for (const name of fs.readdirSync(dir).filter((n) => n.endsWith('.json')).sort()) {
      const got = load(path.join(dir, name));
      out.cards.push({ id: name.slice(0, -5), name: got.data ? mask(clean(got.data.name, MAX.name)) : name, lines: got.data ? got.data.entries.length : 0 });
    }
    for (const p of list(project).parts) {
      const got = load(path.join(folder(project), p.id + '.json'));
      for (const e of got.data ? outOf(got.data) : []) { const x = shown(e, got.data.kind); if (x) out.lines.push({ part: p.id, card: p.name, id: x.id, text: x.value ? `${x.value} ${x.text}`.trim() : x.text }); }
    }
  } catch {}
  return out;
}
