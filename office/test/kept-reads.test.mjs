// Nothing is kept of a read that failed, and what could not be read is said as "Can't tell". Real file rights: root
// passes over them, so these are skipped there. Run as root without the override to see them (setpriv).
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { snapshot } from '../src/model.mjs';
import { states } from '../src/work/states.mjs';
import { pastOf } from '../src/past.mjs';
import { older } from '../src/readers/claude-code.mjs';
import { makeProject, run, mainLog, session, put } from './make.mjs';

const probe = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rights-')), 'f');
fs.writeFileSync(probe, 'x', { mode: 0 });
let rights = process.platform === 'win32';
try { fs.readFileSync(probe); rights = true; } catch {}
const real = { skip: rights && 'file rights do not hold here' };

const office = () => { const p = makeProject(1); session(p, { status: 'idle' }); mainLog(p, { last: ['assistant', 'end_turn'] }); return p; };
const shot = (p) => snapshot({ project: p.project, home: p.home });
const close = (t, f, mode = 0o700) => { fs.chmodSync(f, 0); const open = () => fs.chmodSync(f, mode); t.after(open); return open; };
const cant = (s) => { assert.doesNotMatch(s.said, /Nothing waits for you|No agents working/); assert.match(s.said, /Can't tell/); };
const NONE = /^Nothing waits for you\. No agents working\.$/;

function codexAsks(p) {
  const d = new Date(), two = (n) => String(n).padStart(2, '0');
  const f = path.join(p.home, '.codex', 'sessions', String(d.getFullYear()), two(d.getMonth() + 1), two(d.getDate()), 'rollout-a.jsonl');
  put(f, [{ type: 'session_meta', payload: { id: 'c1', cwd: p.project, source: 'cli' } }, { type: 'event_msg', payload: { type: 'task_started' } },
    { type: 'response_item', payload: { type: 'function_call', name: 'request_user_input', call_id: 'q' } }].map((l) => JSON.stringify(l)).join('\n') + '\n');
  return f;
}
test('a Codex file that cannot be read stays "can\'t tell", and is read once it can be', real, (t) => {
  const p = office(), open = close(t, codexAsks(p), 0o600);
  cant(shot(p)); cant(shot(p));
  open();
  assert.match(shot(p).said, /1 thing waits/);
});

test('a helper\'s old record that could not be read is read once it can be', real, (t) => {
  const p = office(); run(p, 'helper-1', { title: 'write', ageSec: 2 * 86400, finished: false });
  const f = fs.readdirSync(p.home, { recursive: true }).map((n) => path.join(p.home, n)).find((n) => n.includes('subagents') && n.endsWith('.jsonl'));
  const was = fs.statSync(f); fs.appendFileSync(f, JSON.stringify({ type: 'assistant', message: { role: 'assistant', stop_reason: 'end_turn', content: [] } }) + '\n'); fs.utimesSync(f, was.atime, was.mtime);
  const now = Date.now(), c = () => ({ project: p.project, home: p.home, now, from: now - 7 * 86400e3, folders: new Map() });
  const open = close(t, f, 0o600);
  assert.equal(older(c())[0].ended, false);
  assert.equal(pastOf({ project: p.project, home: p.home, wait: true }).look().unread, true);
  open();
  assert.equal(older(c())[0].ended, true);
});

test('other branches\' lines that git cannot read are never "none"', real, (t) => {
  const p = office(), git = (...a) => execFileSync('git', ['-C', p.project, '-c', 'user.name=a', '-c', 'user.email=a@a.invalid', ...a], { stdio: 'pipe' });
  git('init', '-q'); put(path.join(p.project, 'STATE'), `BLOCKED | menu | ${new Date().toISOString().slice(0, 19)}Z | waits\n`); git('add', 'STATE'); git('commit', '-qm', 's');
  const now = Date.now(), open = close(t, path.join(p.project, '.git'));
  cant(shot(p)); cant(shot(p));
  open();
  assert.equal(states({ project: p.project, now: now + 120e3 }).lines.length, 1);
});

const CLOUD = (p) => path.join(p.project, '.office', 'cloud.jsonl');
const line = () => JSON.stringify({ event: 'start', at: new Date().toISOString(), name: 'Nora', job: 'menu' });
const stale = (f) => { const at = new Date(Date.now() - 600e3); fs.utimesSync(f, at, at); };
const BAD = {
  'a damaged line': (f) => put(f, `{"event":"wai\n${line()}\n`),
  'a line cut short and left': (f) => { put(f, line().slice(0, 30)); stale(f); },
  'no bytes': (f) => put(f, ''),
  'a folder': (f) => fs.mkdirSync(f, { recursive: true }),
  ...(process.platform === 'win32' ? {} : { 'a link': (f) => { put(f + '.x', ''); fs.symlinkSync(f + '.x', f); }, 'a pipe': (f) => { fs.mkdirSync(path.dirname(f), { recursive: true }); execFileSync('mkfifo', [f]); } }),
};
test('a damaged cloud file, or something else in its place, is "can\'t tell"', async (t) => {
  for (const [what, make] of Object.entries(BAD)) await t.test(what, () => { const p = office(); make(CLOUD(p)); cant(shot(p)); });
});
test('a last line still being written is no damage', () => {
  const p = office(); put(CLOUD(p), `${line()}\n${line().slice(0, 30)}`);
  assert.doesNotMatch(shot(p).said, /Can't tell/);
});
test('a project with nothing in it says plainly that nothing waits', () => {
  const p = makeProject(1);
  assert.match(shot(p).said, /^Nothing waits for you/);
});
test('read whole, an office says nothing waits', () => assert.match(shot(office()).said, NONE));
