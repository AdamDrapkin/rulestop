// Checks what the person added from the kit: says "pass", or each thing wrong in a sentence. It writes nothing.
//   node bin/kit-check.mjs <project> <voices|music|reader|trade> [reader file]
// The reader check runs the person's own reader on their own records and prints counts and state words only.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { fileURLToPath, pathToFileURL } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { sounds, folder, MOST_TEXT } from '../src/sound.mjs';
import { findAgents } from '../src/finder.mjs';
import { business } from '../src/business.mjs';

const KEYS = [/\bsk[-_][A-Za-z0-9_-]{16,}/, /\b[0-9a-f]{32,}\b/i, /\bAKIA[0-9A-Z]{16}\b/, /\bgh[pousr]_[A-Za-z0-9]{20,}/, /\bxox[abprs]-[A-Za-z0-9-]{10,}/, /\bAIza[0-9A-Za-z_-]{30,}/, /\bBearer\s+[A-Za-z0-9._-]{20,}/, /BEGIN [A-Z ]*PRIVATE KEY/];
const STATES = ['working', 'stuck', 'finished', 'idle', 'unknown'];
const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } };
const hasKey = (file, name, wrong) => { if (KEYS.some((k) => k.test(read(file)))) wrong.push(`Something in ${name} looks like a key or a password; take it out.`); };
const names = (project, home) => findAgents(project, home).agents.map((a) => a.name);

function voices(project, home, wrong) {
  const file = path.join(project, '.office/voices/lines.json');
  const got = sounds(project);
  if (!got.voices) return wrong.push(...got.voiceWrong ? got.wrong.slice(0, got.voiceWrong) : ['There is no lines.json in .office/voices.']);
  wrong.push(...got.wrong.slice(0, got.voiceWrong));
  const known = new Set([...names(project, home), 'main']);
  for (const [agent, line] of got.lines) {
    if (!known.has(agent) && !agent.startsWith('codex ')) wrong.push(`No agent is called "${agent.slice(0, 40)}".`);
    if (agent !== 'main' && line.needsYou) wrong.push(`The "needsYou" line of "${agent.slice(0, 40)}" is never spoken: only "main" can need you.`);
    if (agent === 'main' && line.finished) wrong.push('"main" has no finished: your main session is never "finished", so that line is never spoken.');
  }
  hasKey(file, 'lines.json', wrong);
}
function music(project, home, wrong) {
  const got = sounds(project), dir = folder(project, 'music');
  wrong.push(...got.wrong.slice(got.voiceWrong));
  if (!got.music) { if (!wrong.length) wrong.push('There is no music file in .office/music (one mp3, wav or ogg).'); return; }
  if (!read(path.join(dir, 'from.txt')).includes(got.music)) wrong.push(`Say in .office/music/from.txt where ${got.music} came from and what allows you to use it.`);
  if (dir) hasKey(path.join(dir, 'from.txt'), 'from.txt', wrong);
}
function trade(project, home, wrong) {
  const file = path.join(project, '.office/business.json');
  if (!fs.existsSync(file)) return wrong.push('There is no business.json in .office.');
  wrong.push(...business(project, names(project, home)).wrong);
  hasKey(file, 'business.json', wrong);
}
// Runs the reader with its own printing shut off. Nothing it returns is printed except counts and known state words.
async function reader(project, home, wrong, shows, file) {
  if (!fs.existsSync(file)) return wrong.push(`There is no reader at ${file}.`);
  const out = process.stdout.write, err = process.stderr.write, log = {};
  const quiet = () => { process.stdout.write = process.stderr.write = () => true; for (const k of ['log', 'info', 'warn', 'error', 'debug', 'dir', 'table', 'trace']) { log[k] = console[k]; console[k] = () => {}; } };
  const loud = () => { process.stdout.write = out; process.stderr.write = err; Object.assign(console, log); };
  let first, second;
  try {
    quiet();
    const mod = await import(pathToFileURL(path.resolve(file)).href);
    const r = Object.values(mod).find((v) => v && typeof v.read === 'function' && typeof v.available === 'function');
    if (!r || typeof r.id !== 'string' || typeof r.label !== 'string') { wrong.push('The file has to export one object with "id", "label", "available" and "read".'); return; }
    const ctx = () => ({ project: fs.realpathSync(project), home, now: Date.now() }), c = ctx();
    if (r.available(c) !== true) { wrong.push('The reader finds no records for this project.'); return; }
    first = r.read(c); second = r.read(c);
  } catch (e) {
    wrong.push(`The reader stopped with an error (${e instanceof SyntaxError ? 'a line could not be parsed' : e instanceof TypeError ? 'a value was missing or of the wrong kind' : 'its message is not shown, as it could hold your text'}). Run it on a made-up record to see why.`);
    return;
  } finally { loud(); }
  if (!first || typeof first.then === 'function' || typeof first.main !== 'object' || !first.main || !Array.isArray(first.runs)) return wrong.push('"read" has to answer at once with { main, runs, seen }.');
  if (!STATES.includes(first.main.state)) wrong.push(`The main session's state has to be one of ${STATES.join(', ')}.`);
  if ((first.main.asks || []).some((a) => typeof a !== 'string' || a.length > 40 || /\s/.test(a))) wrong.push('A question has to be one short word such as "waiting", never the text of the question.');
  if (first.main.step !== undefined && !/^[A-Za-z_-]{0,40}$/.test(first.main.step)) wrong.push('"step" has to be a tool\'s name, one word.');
  if (!(first.seen instanceof Map)) wrong.push('"seen" has to be a Map of agent name to time.');
  first.runs.forEach((x, i) => {
    const bad = [];
    if (typeof x?.id !== 'string' || !x.id) bad.push('an id in words');
    if (typeof x?.agent !== 'string' || !x.agent) bad.push('an agent name');
    if (!STATES.includes(x?.state)) bad.push('a known state');
    if (!Number.isFinite(x?.at)) bad.push('a time "at"');
    if (x?.title !== undefined && (typeof x.title !== 'string' || x.title.length > 90 || x.title.includes('\n'))) bad.push('a title of one short line, or none');
    if (bad.length && i < 5) wrong.push(`In run ${i + 1}, this is missing or wrong: ${bad.join(', ')}.`);
  });
  if (wrong.length) return;
  const plain = (a) => JSON.stringify([a.main, a.runs, [...a.seen]]);
  if (plain(first) !== plain(second)) wrong.push('Two readings in a row gave two answers; the reader has to give the same one while nothing changes.');
  const n = (k, word) => `${k} ${word}${k === 1 ? '' : 's'}`;
  const by = STATES.map((s) => [first.runs.filter((x) => x.state === s).length, s]).filter(([k]) => k).sort((a, b) => a[1].localeCompare(b[1]));
  shows.push('Hold these beside what your tool itself shows for this project. They must be the same.',
    `main session: ${first.main.state}, ${n((first.main.asks || []).length, 'question')} waiting`,
    `${n(first.runs.length, 'run')}${by.length ? ': ' + by.map(([k, s]) => `${k} ${s}`).join(', ') : ''}`,
    `${n(first.runs.filter((x) => x.ended).length, 'job')} ended, ${n(new Set(first.runs.map((x) => x.agent)).size, 'agent name')}`);
}

// The person's reader runs apart, so that one that never answers (a loop, a wait with no end) can be stopped.
function apart(project, home, file, ms) {
  return new Promise((done) => {
    const w = new Worker(fileURLToPath(import.meta.url), { workerData: { reader: { project, home, file } }, stdout: true, stderr: true });
    w.stdout.resume(); w.stderr.resume(); // what it prints is dropped
    let got = null;
    const end = (wrong) => { clearTimeout(t); w.terminate(); done(got || { wrong: [wrong], shows: [] }); };
    const t = setTimeout(() => end(`The reader did not answer within ${ms / 1000} seconds, so it was stopped. Run it on a made-up record to see where it waits.`), ms);
    w.on('message', (m) => { got = m; end(); });
    w.on('error', () => end('The reader stopped with an error (its message is not shown, as it could hold your text). Run it on a made-up record to see why.'));
    w.on('exit', () => end('The reader stopped without answering. Run it on a made-up record to see why.'));
  });
}

export async function check(project, what, { home = os.homedir(), file, ms = 10000 } = {}) {
  const wrong = [], shows = [];
  const kinds = { voices, music, trade, reader };
  if (!Object.hasOwn(kinds, what)) wrong.push('Say which to check: voices, music, reader or trade.');
  else if (!fs.existsSync(project)) wrong.push('There is no project folder of that name.');
  else {
    const real = fs.realpathSync(project), mine = file || fileURLToPath(new URL('../src/readers/mine.mjs', import.meta.url));
    if (what === 'reader') return apart(real, home, mine, ms);
    await kinds[what](real, home, wrong, shows);
  }
  return { wrong, shows };
}

if (!isMainThread && workerData?.reader) {
  const { project, home, file } = workerData.reader, wrong = [], shows = [];
  await reader(project, home, wrong, shows, file);
  parentPort.postMessage({ wrong, shows });
} else if (isMainThread && process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [project = '', what = '', file] = process.argv.slice(2);
  const { wrong, shows } = await check(project, what, { file });
  for (const s of shows) console.log(s);
  console.log(wrong.length ? wrong.join('\n') : 'pass');
  process.exit(wrong.length ? 1 : 0);
}
