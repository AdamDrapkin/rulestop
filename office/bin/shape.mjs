#!/usr/bin/env node
// The one checked way to change the office's layout. It writes .office/layout.json and its history, nothing else.
//   node shape.mjs <project>                      shows the layout
//   node shape.mjs <project> try < layout.json    shows before and after, writes nothing
//   node shape.mjs <project> write --yes < ...    writes it; without --yes, only a typed "yes" (with --file) will do
//   node shape.mjs <project> undo [--yes]         takes the last write back
import fs from 'node:fs'; import path from 'node:path'; import readline from 'node:readline/promises';
import { readShape, parse, own, PARTS, MAX } from '../src/shape.mjs';
import { officeDir, write, remove } from '../src/store.mjs';
import { countOf } from '../src/shape-page.mjs';
import { business } from '../src/business.mjs';
import { ROOMS } from '../src/rooms.mjs';

const say = (...lines) => console.log(lines.join('\n'));
const stop = (why, code = 1) => { say(why); process.exit(code); };
const usage = () => stop('Use: shape.mjs <project> [try | write [--yes] | undo [--yes]] and --file <path> for try and write. Nothing was changed.', 2);

const [folder = '.', word, ...rest] = process.argv.slice(2);
if (folder === '--help' || folder === '-h') stop('Use: shape.mjs <project> [try | write [--yes] | undo [--yes]] and --file <path> for try and write. See docs/office-layout.md.', 0);
let yes = false, from = null;
for (let i = 0; i < rest.length; i++) {
  if (rest[i] === '--yes' && (word === 'write' || word === 'undo')) yes = true;
  else if (rest[i] === '--file' && (word === 'write' || word === 'try') && rest[i + 1]) from = rest[++i];
  else usage();
}
if (![undefined, 'try', 'write', 'undo'].includes(word)) usage();
let project;
try { project = fs.realpathSync(path.resolve(folder)); if (!fs.statSync(project).isDirectory()) throw 0; } catch { stop('There is no such project folder.'); }

// the rooms there are when the layout names none: a list of rooms replaces all of these
const usual = () => (business(project, []).rooms || Object.values(ROOMS)).map((r) => r.name);
const HIDDEN = (s) => PARTS.filter((p) => s?.panels?.[p] === false);
const job = (j) => `${j.text} (${j.group || 'Other'})`;
const because = (x) => (x.why ? `; why: ${x.why}` : '');
const group = (g) => `${g.name}${g.later ? ', can wait' : ''}${g.words?.length ? `, told by: ${g.words.join(', ')}` : ''}${because(g)}`;
const now_ = (s) => { const c = countOf(project, s); return c.n === undefined ? `(no figure: ${c.why})` : `(now ${c.n})`; };
const step = (s) => `${s.name}: ${s.file ? `counted from ${s.file}${s.mark ? `, lines with "${s.mark}"` : ''} ${now_(s)}` : `no source yet${s.fill ? `; would be filled by ${s.fill}` : ''}`}${because(s)}`;
function show(s) {
  if (!s) return ['  The usual layout.', `  Rooms: as usual (${usual().join(', ')})`];
  const lines = (title, all) => (all?.length ? [`  ${title}:`, ...all.map((x) => `    ${x}`)] : []);
  return [`  Name: ${s.name || 'as usual'}`, `  Rooms: ${s.rooms?.join(', ') || `as usual (${usual().join(', ')})`}`, `  Hidden parts: ${HIDDEN(s).join(', ') || 'none'}`,
    ...lines('Groups', s.groups?.map(group)), ...lines('Jobs', s.jobs?.map(job)), ...lines('Steps', s.steps?.map(step))];
}
function changes(a, b) {
  const out = [];
  if (a?.name !== b?.name) out.push(`Name: ${a?.name || 'as usual'} -> ${b?.name || 'as usual'}`);
  const each = (what, key, id, line, none = []) => {
    const was = (a?.[key]?.length ? a[key] : none), is = (b?.[key]?.length ? b[key] : none);
    for (const x of is) { const old = was.find((y) => id(y) === id(x)); if (!old) out.push(`Added ${what}: ${line(x)}`); else if (line(old) !== line(x)) out.push(`Changed ${what}: ${line(old)} -> ${line(x)}`); }
    for (const x of was) if (!is.some((y) => id(y) === id(x))) out.push(`Removed ${what}: ${line(x)}`);
    const kept = (l, other) => l.map(id).filter((k) => other.some((y) => id(y) === k)).join('\n');
    if (kept(was, is) !== kept(is, was)) out.push(`New order of the ${key}: ${is.map(id).join(', ')}`);
  };
  each('room', 'rooms', (r) => r, (r) => r, usual());
  for (const p of HIDDEN(b)) if (!HIDDEN(a).includes(p)) out.push(`Hidden part: ${p}`);
  for (const p of HIDDEN(a)) if (!HIDDEN(b).includes(p)) out.push(`Shown again: ${p}`);
  each('group', 'groups', (g) => g.name, group);
  each('job', 'jobs', (j) => j.text, job);
  each('step', 'steps', (s) => s.name, step);
  return out.length ? out.map((l) => `  ${l}`) : ['  Nothing you would see.'];
}
const compare = (a, b) => say('Before:', ...show(a), 'After:', ...show(b), 'What changes:', ...changes(a, b));

// yes: the flag, or typed at a terminal (only asked when the layout did not come through that same input)
async function agreed(mayAsk) {
  if (yes) return true;
  if (!mayAsk || !process.stdin.isTTY) return false;
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  const answer = await rl.question('Type yes to write it: ');
  rl.close();
  return answer.trim().toLowerCase() === 'yes';
}
const history = () => { try { const h = JSON.parse(own(project, 'layout-history.json', 8 << 20)); return Array.isArray(h) ? h : []; } catch { return []; } };
const current = () => { try { return own(project, 'layout.json'); } catch { return null; } };
function save(text, past) {
  try {
    const dir = officeDir(project), file = path.join(dir, 'layout.json');
    write(path.join(dir, 'layout-history.json'), JSON.stringify(past.slice(-20)));
    if (text === null) remove(file); else write(file, text);
  } catch { stop('The .office folder cannot be written to (or is a link). The layout was not changed.'); }
}

async function proposed() {
  let raw = '';
  if (from) {
    try { const s = fs.statSync(from); if (!s.isFile() || s.size > MAX) throw 0; raw = fs.readFileSync(from, 'utf8'); }
    catch { stop('That file cannot be read, or is larger than 64 KiB. Nothing was written.'); }
  } else {
    if (process.stdin.isTTY) stop('Send the whole layout as JSON on standard input, or use --file <path>. Nothing was written.');
    process.stdin.setEncoding('utf8');
    for await (const d of process.stdin) { raw += d; if (raw.length > MAX) stop('That is larger than 64 KiB. Nothing was written.'); }
  }
  const { shape, wrong } = parse(project, raw);
  if (wrong.length) stop(['Nothing was written. Fix these first:', ...wrong.map((w) => `  ${w.replace(/(?:, so it is left out|, so job \d+ shows under "Other"|; the rest are left out)(?=\.)/, '')}`)].join('\n'));
  if (Buffer.byteLength(JSON.stringify(shape, null, 1)) > MAX) stop('That is larger than 64 KiB. Nothing was written.');
  return shape;
}

const now = readShape(project);
if (word === undefined) {
  if (now.wrong.length) say(now.shape ? 'Some of layout.json is ignored:' : 'layout.json is ignored, so the usual layout is used:', ...now.wrong.map((w) => `  ${w}`));
  if (now.shape) say(...show(now.shape), '', JSON.stringify(now.shape, null, 1));
  else if (!now.wrong.length) say('The usual layout is used: there is no layout.json.');
} else if (word === 'undo') {
  const past = history();
  if (!past.length) stop('There is nothing to take back.');
  const { was } = past.pop();
  const text = typeof was === 'string' ? was : null;
  compare(now.shape, text === null ? null : parse(project, text).shape);
  if (!(await agreed(true))) stop('Nothing was written. To take it back: undo --yes');
  save(text, past);
  say('Taken back.');
} else {
  const next = await proposed();
  compare(now.shape, next);
  if (word === 'write') {
    if (!(await agreed(Boolean(from)))) stop('Nothing was written. After a yes from the person: write --yes');
    save(JSON.stringify(next, null, 1), [...history(), { was: current() }]);
    say('Written. To take it back: undo');
  }
}
