// What could not be read is never said as "nothing", "none" or "quiet". Each source in turn is made unreadable by failing
// the file calls for it (file rights do not hold back a test run as root), on an office that would otherwise say "nothing".
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { gather, spendRows } from '../src/work/index.mjs';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { panelParts } from '../src/panel.mjs';
import { readState } from '../src/readers/index.mjs';
import { makeProject, run, mainLog, session, asked, put } from './make.mjs';

const TICKET = 'Status: claimed\nOwner: helper-1\nBlocked by: none\n\n## Goal\nWrite the menu\n';
function office() {
  const p = makeProject(1);
  session(p, { status: 'idle' }); mainLog(p, { last: ['assistant', 'end_turn'] });
  run(p, 'helper-1', { title: 'write the menu', ageSec: 4000, finished: true });
  return p;
}
function deny(t, hit) {
  const made = ['readdirSync', 'openSync', 'readFileSync'].map((name) => {
    const real = fs[name];
    return t.mock.method(fs, name, (f, ...more) => {
      if (typeof f === 'string' && hit(f)) throw Object.assign(new Error('EACCES'), { code: 'EACCES' });
      return real(f, ...more);
    });
  });
  return () => made.forEach((m) => m.mock.restore());
}
const shot = (p) => snapshot({ project: p.project, home: p.home });
const NEVER = /Nothing waits for you|No agents working/;
const unsaid = (s) => {
  assert.doesNotMatch(s.said, NEVER);
  assert.match(s.said, /Can't tell/);
  assert.doesNotMatch(s.slab, /class="big">(Quiet|None)<|Nothing waits for you|No agent is working|Nobody has gone quiet|finished today: none/);
};

// name -> what is there, and which paths may not be read
const SOURCES = {
  'the sessions folder': [(p) => asked(p), (f) => f.endsWith(path.join('.claude', 'sessions'))],
  'one session file': [(p) => asked(p), (f) => f.endsWith('sess1.json')],
  'the session file of a running process': [(p) => session(p, { id: String(process.pid), status: 'waiting' }), (f) => f.endsWith(`${process.pid}.json`)],
  'the lead\'s own record': [(p) => asked(p), (f) => f.endsWith('sess1.jsonl')],
  'the folder of Claude Code\'s records': [() => {}, (f) => f.includes(path.join('.claude', 'projects'))],
  'the cloud file': [(p) => put(path.join(p.project, '.office', 'cloud.jsonl'), '{}\n'), (f) => f.endsWith('cloud.jsonl')],
  'Codex\'s records': [(p) => put(path.join(p.home, '.codex', 'sessions', '2026', 'a.jsonl'), '{}\n'), (f) => f.includes('.codex')],
  'the record other tools write': [(p) => put(path.join(p.project, '.rulestop', 'state', 'session-record.jsonl'), '{}\n'), (f) => f.endsWith('session-record.jsonl')],
  'a ticket': [(p) => put(path.join(p.project, '.scratch', 'x', 'issues', '01-a.md'), TICKET), (f) => f.endsWith('01-a.md')],
  'the folder of tickets': [(p) => put(path.join(p.project, '.scratch', 'x', 'issues', '01-a.md'), TICKET), (f) => f.endsWith('issues')],
  'the written questions': [(p) => put(path.join(p.project, 'QUESTIONS.md'), '- Which colour?\n'), (f) => f.endsWith('QUESTIONS.md')],
};
test('a source that cannot be read is never said as nothing', async (t) => {
  for (const [what, [make, hit]] of Object.entries(SOURCES)) await t.test(what, (t) => {
    const p = office(); make(p); t.after(deny(t, hit));
    unsaid(shot(p));
  });
});

test('read whole, the same office says nothing waits', () => {
  const s = shot(office());
  assert.match(s.said, /^Nothing waits for you\. No agents working\.$/);
});

test('a session file of a process that has ended does not count', (t) => {
  const p = office(); session(p, { id: '999999999', pid: 999999999 }); t.after(deny(t, (f) => f.endsWith('999999999.json')));
  assert.match(shot(p).said, /Nothing waits for you/);
});

test('a cloud file too large to show is not read either', () => {
  const p = office(); put(path.join(p.project, '.office', 'cloud.jsonl'), ' '.repeat((4 << 20) + 1));
  unsaid(shot(p));
});

test('the lists and their empty words say it too', (t) => {
  const p = makeProject(1); session(p, { status: 'idle' }); put(path.join(p.project, 'QUESTIONS.md'), '- Which colour?\n'); // no job run, so Finished is empty too
  t.after(deny(t, (f) => f.endsWith('QUESTIONS.md')));
  const state = readState({ project: p.project, home: p.home, now: Date.now() }), work = gather({ project: p.project, home: p.home, state });
  for (const k of ['needs', 'planned', 'doing', 'stuck', 'finished', 'decisions', 'rules']) assert.match(work[k].empty || '', /^Can.t tell/, k);
  assert.match(spendRows(p.project, p.home, { tools: [], unread: true }).empty, /^Can.t tell/);
});

test('the dashboard\'s own lists, where only the office\'s look was not whole', async (t) => {
  const p = office(); put(path.join(p.project, '.office', 'cloud.jsonl'), '{}\n');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  t.after(deny(t, (f) => f.endsWith('cloud.jsonl')));
  const w = await (await fetch(`http://127.0.0.1:${srv.address().port}/work.json`, { headers: { 'x-office-key': computerKey(p.project) } })).json();
  assert.equal(w.unread, true); assert.match(w.needs.empty, /^Can.t tell/); assert.match(w.stuck.empty, /^Can.t tell/);
  assert.equal(w.atWork, undefined);
});

test('the side panel says can\'t tell for every empty list of tickets', () => {
  const none = { lines: [], total: 0, undated: 0 };
  const out = panelParts({ work: { tickets: 1, today: '', needs: {}, doing: none, planned: none, stuck: none, finished: none }, used: null, show: () => true, needsCount: 0, blind: true, esc: (s) => String(s), ago: () => '', sec: (a, big, body) => `<h2>${a}</h2><span class="big">${big}</span>${body}`, li: () => '', lineCard: () => '' })(5);
  const all = Object.values(out).join('');
  assert.doesNotMatch(all, />None<|Nothing waits|No ticket|finished today: none|Nothing planned|Nothing is stuck/);
  assert.equal((all.match(/class="big">Can't tell</g) || []).length, 6);
});

test('a pipe where today\'s rules log goes does not hang the office', { skip: process.platform === 'win32' }, () => {
  const p = office(), d = new Date(), two = (n) => String(n).padStart(2, '0');
  const log = path.join(p.project, '.rulestop', 'log'); fs.mkdirSync(log, { recursive: true });
  execFileSync('mkfifo', [path.join(log, `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}.jsonl`)]);
  const src = (f) => JSON.stringify(new URL('../src/' + f, import.meta.url).href);
  const got = spawnSync(process.execPath, ['--input-type=module', '-e', `import { snapshot } from ${src('model.mjs')}; console.log(snapshot({ project: ${JSON.stringify(p.project)}, home: ${JSON.stringify(p.home)} }).slab.includes('stopped by a rule'));`], { encoding: 'utf8', timeout: 8000 });
  assert.equal(got.signal, null, 'it came back'); assert.equal(got.status, 0, got.stderr); assert.match(got.stdout, /false/);
});
