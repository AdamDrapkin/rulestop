// The person's own layout of the office, one small file: <project>/.office/layout.json. (layout.mjs is something else: where
// the offices stand.) The agent writes it through bin/shape.mjs only, never program code. Everything in it is checked here.
//
// The file (every key optional; a key not listed here is refused):
//   "name"   the office's name, up to 60 characters
//   "rooms"  up to 9 room names, up to 24 characters each, all different
//   "panels" { "running"|"silent"|"listed"|"done"|"stopped"|"work": true|false }   "needs" may not be set to false
//   "groups" up to 6: { "name": up to 30, "words": [up to 12 words that tell a job belongs here], "later": true for what can wait,
//            "why": the reason for the group, up to 140 }
//            (a group may not be called "Other", and two groups may not share a name; the same holds for rooms)
//   "jobs"   up to 100: { "text": one line for the person, up to 140, "group": a group's name (else it shows under "Other") }
//   "steps"  the bottom bar, up to 5, first to last: { "name": up to 24, "file": a .md .txt .csv .json file in the project,
//            "mark": only entries holding these words are counted, "fill": what would fill a step that has no file,
//            "why": the reason for the step, up to 140 }


// readShape(project) -> { shape: the checked shape or null when there is no file or it is broken, wrong: [plain sentences] }
import fs from 'node:fs'; import path from 'node:path';

export const MAX = 64 << 10;
export const PARTS = ['running', 'silent', 'listed', 'done', 'stopped', 'work'];
const KEYS = ['name', 'rooms', 'panels', 'groups', 'jobs', 'steps'];
const object = (v) => v && typeof v === 'object' && !Array.isArray(v);
// control characters and the ones that turn text around never reach a page or a terminal
export const clean = (s) => s.replace(/[\p{Cc}\u2028\u2029\u202a-\u202e\u2066-\u2069]+/gu, ' ').trim();
const q = (v) => `"${clean(String(v)).slice(0, 40)}"`;

// null when the step's file may be counted, else why not
function badFile(project, file) {
  const kinds = /\.(md|txt|csv|json)$/i;
  if (typeof file !== 'string' || !file || file.length > 200 || clean(file) !== file) return 'is not a plain file path';
  if (path.isAbsolute(file) || file.includes('\\')) return 'has to be a path inside the project, such as notes/list.md';
  const parts = file.split('/');
  if (parts.some((p) => !p || p.startsWith('.'))) return 'has a part that starts with "." or is empty';
  if (!kinds.test(file)) return 'has to be a .md, .txt, .csv or .json file';
  try {
    const root = fs.realpathSync(project);
    let at = root;
    for (const [i, part] of parts.entries()) {
      at = path.join(at, part);
      try { fs.lstatSync(at); } catch (e) { if (e.code === 'ENOENT') return null; throw e; } // not made yet
      at = fs.realpathSync(at); // throws for a link that leads nowhere
      const inside = path.relative(root, at);
      if (path.isAbsolute(inside) || inside.split(path.sep).some((p) => p.startsWith('.'))) return 'leads through a link out of the project or into a hidden folder';
      if (i === parts.length - 1 && !(kinds.test(at) && fs.statSync(at).isFile())) return 'is not a .md, .txt, .csv or .json file';
    }
    return null;
  } catch { return 'cannot be followed to a file in the project'; }
}

// every wrong value is named in one sentence and left out
export function check(project, j) {
  const wrong = [], shape = {};
  const no = (why) => { wrong.push(why); };
  if (!object(j)) return { shape: null, wrong: ['The layout is not plain JSON with { } around it, so none of it is used.'] };
  const only = (o, keys, where) => { for (const k of Object.keys(o)) if (!keys.includes(k)) no(`${q(k)} is not something ${where} can set.`); };
  only(j, KEYS, 'the layout');
  const text = (v, max, what) => {
    const s = typeof v === 'string' ? clean(v) : '';
    if (!s) no(`${what} has to be some words in quotes.`);
    else if (s.length > max) no(`${what} ${q(s)} is longer than ${max} characters.`);
    else return s;
  };
  const list = (key, max, item) => {
    if (j[key] === undefined) return;
    if (!Array.isArray(j[key])) return no(`"${key}" has to be a list.`);
    if (j[key].length > max) no(`"${key}" can hold at most ${max}; the rest are left out.`);
    const kept = [];
    j[key].slice(0, max).forEach((v, i) => { const x = item(v, i + 1, kept); if (x !== undefined) kept.push(x); });
    if (kept.length || !j[key].length) shape[key] = kept;
  };
  const same = (a, b) => a.toLowerCase() === b.toLowerCase();

  if (j.name !== undefined) { const n = text(j.name, 60, 'The office name'); if (n) shape.name = n; }
  list('rooms', 9, (v, i, kept) => {
    const n = text(v, 24, `Room ${i}`);
    if (n && kept.some((k) => same(k, n))) return no(`Two rooms are called ${q(n)}.`);
    return n;
  });
  if (j.panels !== undefined) {
    if (!object(j.panels)) no('"panels" has to pair a panel\'s name with true or false.');
    else {
      shape.panels = {};
      for (const [k, v] of Object.entries(j.panels)) {
        if (k === 'needs') { if (v !== true) no('"Needs you" cannot be switched off.'); else shape.panels.needs = true; }
        else if (!PARTS.includes(k)) no(`There is no panel called ${q(k)}. The panels are ${PARTS.join(', ')}.`);
        else if (typeof v !== 'boolean') no(`The panel "${k}" has to be true or false.`);
        else shape.panels[k] = v;
      }
    }
  }
  list('groups', 6, (v, i, kept) => {
    if (!object(v)) return no(`Group ${i} has to be written with { }.`);
    only(v, ['name', 'words', 'later', 'why'], 'a group');
    const name = text(v.name, 30, `The name of group ${i}`);
    if (!name) return;
    if (same(name, 'Other') || kept.some((k) => same(k.name, name))) return no(`A group cannot be called ${q(name)}: "Other" and names already used are taken.`);
    const g = { name };
    if (v.words !== undefined) {
      if (!Array.isArray(v.words) || v.words.length > 12) no(`The words of group ${q(name)} have to be a list of at most 12.`);
      else g.words = v.words.map((w) => text(w, 30, `A word of group ${q(name)}`)).filter(Boolean);
    }
    if (v.later !== undefined) { if (typeof v.later === 'boolean') g.later = v.later; else no(`"later" of group ${q(name)} has to be true or false.`); }
    if (v.why !== undefined) { const t = text(v.why, 140, `"why" of group ${q(name)}`); if (t) g.why = t; }
    return g;
  });
  list('jobs', 100, (v, i) => {
    if (!object(v)) return no(`Job ${i} has to be written with { }.`);
    only(v, ['text', 'group'], 'a job');
    if (v.text === undefined) return no(`Job ${i} needs "text": the line for the person.`);
    const line = text(v.text, 140, `The line of job ${i}`);
    if (!line) return;
    if (v.group === undefined) return { text: line };
    const g = typeof v.group === 'string' && shape.groups?.find((x) => same(x.name, clean(v.group)));
    if (!g) no(`There is no group called ${q(v.group)}, so job ${i} shows under "Other".`);
    return g ? { text: line, group: g.name } : { text: line };
  });
  list('steps', 5, (v, i) => {
    if (!object(v)) return no(`Step ${i} has to be written with { }.`);
    only(v, ['name', 'file', 'mark', 'fill', 'why'], 'a step');
    const name = text(v.name, 24, `The name of step ${i}`);
    if (!name) return;
    const s = { name };
    if (v.file !== undefined) { const why = badFile(project, v.file); if (why) no(`The file of step ${q(name)} ${why}.`); else s.file = v.file; }
    for (const [k, max] of [['mark', 60], ['fill', 140], ['why', 140]]) if (v[k] !== undefined) { const t = text(v[k], max, `"${k}" of step ${q(name)}`); if (t) s[k] = t; }
    return s;
  });
  return { shape, wrong };
}

export function parse(project, raw) {
  let j; try { j = JSON.parse(raw.replace(/^\uFEFF/, '')); } catch { j = null; }
  return check(project, j);
}

// a file of the .office folder as text; null when there is none; throws for a link, a folder or one too large
export function own(project, name, max = MAX) {
  const dir = path.join(project, '.office'), file = path.join(dir, name);
  let s;
  try {
    if (fs.lstatSync(dir).isSymbolicLink()) throw new Error('a link');
    s = fs.lstatSync(file);
  } catch (e) { if (e.code === 'ENOENT') return null; throw e; }
  if (!s.isFile() || s.size > max) throw new Error('a link, a folder or too large');
  return fs.readFileSync(file, 'utf8');
}

export function readShape(project) {
  let raw;
  try { raw = own(project, 'layout.json'); }
  catch { return { shape: null, wrong: ['layout.json is a link, too large or cannot be read, so none of it is used.'] }; }
  return raw === null ? { shape: null, wrong: [] } : parse(project, raw);
}
