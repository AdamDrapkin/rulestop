// Two main chats of one project: each is a lead with its own desk, name and hello. One chat: as ever.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { makeProject, put, run, session, mainLog, asked } from './make.mjs';

const MAIN = ':main', SECOND = `${MAIN}#2`;
const chat = (p, id, startedAt, more = {}) => put(path.join(p.home, '.claude/sessions', id + '.json'),
  JSON.stringify({ cwd: p.project, pid: process.pid, status: 'busy', sessionId: id, startedAt, ...more }));
const hellos = (s) => s.events.filter((e) => e.type === 'hello');
const card = (s, key) => s.cards['p:' + key] || '';
const make = () => makeProject(1, () => 'Coordinates the team');

test('one chat open: the names and the alerts stay as they were', () => {
  const p = make(); session(p); mainLog(p);
  const s = snapshot(p);
  assert.match(card(s, MAIN), /<h3>Your main assistant<\/h3>/);
  assert.doesNotMatch(JSON.stringify(s), /Main lead/);
  assert.deepEqual(hellos(s), []);
});

test('two chats open: Main lead 1 is the older one, Main lead 2 says hello once', () => {
  const p = make(); mainLog(p);
  // the younger chat has the name that sorts first: age decides, not the name of the file
  chat(p, 'sess1', 1000); chat(p, 'aaaa', 2000, { status: 'idle' });
  const s = snapshot(p);
  assert.match(card(s, MAIN), /<h3>Main lead 1<\/h3>/);
  assert.match(card(s, SECOND), /<h3>Main lead 2<\/h3>/);
  assert.equal(s.facts.people.find((x) => x.key === MAIN).state, 'working');
  assert.equal(s.facts.people.find((x) => x.key === SECOND).state, 'idle');
  assert.deepEqual(hellos(s).map((e) => [e.text, e.card]), [['Main lead 2 says hello and is excited to get started.', 'p:' + SECOND]]);
  assert.equal(hellos(snapshot(p))[0].id, hellos(s)[0].id, 'the same chat keeps the same line');
  assert.doesNotMatch(JSON.stringify(s), /aaaa|Your main assistant/);
});

test('a chat with no status is not shown as working on a guess', () => {
  const p = make(); mainLog(p); chat(p, 'sess1', 1000); chat(p, 'aaaa', 2000, { status: undefined });
  assert.equal(snapshot(p).facts.people.find((x) => x.key === SECOND).state, 'unknown');
});

test('a name the person gave stands beside the lead; one the tool made up does not', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000, { name: 'Release talk', nameSource: 'user' }); chat(p, 'aaaa', 2000, { name: 'shop-3f', nameSource: 'derived' });
  const s = snapshot(p);
  assert.match(card(s, MAIN), /<h3>Main lead 1, Release talk<\/h3>/);
  assert.match(card(s, SECOND), /<h3>Main lead 2<\/h3>/);
  assert.doesNotMatch(JSON.stringify(s), /shop-3f/);
});

test('a question from the second chat is the second lead\'s', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000); chat(p, 'aaaa', 2000, { status: 'waiting' }); asked(p, 'AskUserQuestion', 'aaaa');
  const s = snapshot(p);
  assert.deepEqual(s.events.filter((e) => e.type === 'need' && e.id.startsWith('need:main')).map((e) => [e.card, e.who]), [['p:' + SECOND, 'Main lead 2']]);
  assert.match(card(s, SECOND), /<dt>Why<\/dt>/);
  assert.doesNotMatch(card(s, MAIN), /<dt>Why<\/dt>/);
});

test('a helper is shown as belonging to the lead whose records hold it', () => {
  const p = make(); mainLog(p); chat(p, 'sess1', 1000); chat(p, 'aaaa', 2000);
  run(p, 'helper-1', { sess: 'aaaa' });
  const s = snapshot(p);
  const helper = s.facts.people.find((x) => ![MAIN, SECOND].includes(x.key));
  assert.match(card(s, helper.key), /<dt>Helper of<\/dt><dd>Main lead 2<\/dd>/);
  chat(p, 'aaaa', 2000, { pid: 0 });
  assert.doesNotMatch(card(snapshot(p), helper.key), /Helper of/, 'with one chat open nothing is added');
});

// a chat as Claude Code writes it: the file is the window's, the session inside may change
const record = (p, file, sessionId, startedAt, status = 'busy') => put(path.join(p.home, '.claude/sessions', file + '.json'),
  JSON.stringify({ cwd: p.project, pid: process.pid, status, sessionId, startedAt }));
const close = (p, file) => put(path.join(p.home, '.claude/sessions', file + '.json'), '{}');
const asksOf = (s) => s.events.filter((e) => e.type === 'need' && e.id.startsWith('need:main'));
const stateOf = (s, key) => s.facts.people.find((x) => x.key === key)?.state;
function codexRecord(p, ageSec) {
  const file = path.join(p.home, '.codex/sessions/2026/01/02/rollout-2026-01-02T03-04-05-c1.jsonl');
  put(file, [['session_meta', { id: 'c1', cwd: p.project, source: 'cli' }], ['event_msg', { type: 'task_started' }], ['event_msg', { type: 'task_complete', last_agent_message: 'x' }]]
    .map(([type, payload]) => JSON.stringify({ type, payload }) + '\n').join(''));
  const t = new Date(Date.now() - ageSec * 1000); fs.utimesSync(file, t, t);
}

test('an old Codex record and a busy second chat do not make the idle first lead work', () => {
  const p = make(); mainLog(p); codexRecord(p, 7200);
  chat(p, 'sess1', 1000, { status: 'idle' }); chat(p, 'aaaa', 2000);
  const s = snapshot(p);
  assert.equal(stateOf(s, MAIN), 'idle');
  assert.equal(stateOf(s, SECOND), 'working');
  assert.deepEqual(s.lists.running.map((r) => r.card), ['p:' + SECOND]);
});

test('two records of one chat are one chat: one question, its own lead\'s', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000);
  record(p, 'w1', 'aaaa', 2000, 'waiting'); record(p, 'w2', 'aaaa', 3000, 'waiting');
  const s = snapshot(p);
  assert.deepEqual(asksOf(s).map((e) => e.who), ['Main lead 2']);
  assert.doesNotMatch(card(s, MAIN), /<dt>Why<\/dt>|Needs you/);
});

test('one chat in two records asks once', () => {
  const p = make(); mainLog(p);
  record(p, 'w1', 'sess1', 1000, 'waiting'); record(p, 'w2', 'sess1', 1000, 'waiting');
  assert.deepEqual(asksOf(snapshot(p)).map((e) => e.id), ['need:main:waiting']);
});

test('a question keeps its id when an older chat closes', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000); chat(p, 'aaaa', 2000, { status: 'waiting' }); chat(p, 'bbbb', 3000);
  const before = asksOf(snapshot(p)).map((e) => e.id);
  close(p, 'sess1');
  assert.deepEqual(asksOf(snapshot(p)).map((e) => e.id), before);
  close(p, 'bbbb');
  assert.deepEqual(asksOf(snapshot(p)).map((e) => e.id), before, 'also when it is the only one left');
});

test('the closed chat\'s id is not taken over by the chat behind it', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000, { status: 'waiting' }); chat(p, 'aaaa', 2000, { status: 'waiting' });
  const [first, second] = asksOf(snapshot(p)).map((e) => e.id);
  assert.equal(first, 'need:main:waiting');
  assert.notEqual(second, first);
  close(p, 'sess1');
  assert.deepEqual(asksOf(snapshot(p)).map((e) => e.id), [second]);
});

test('/clear in an open window brings no second hello', () => {
  const p = make(); mainLog(p);
  chat(p, 'sess1', 1000); record(p, 'w2', 'aaaa', 2000);
  const [hello] = hellos(snapshot(p));
  record(p, 'w2', 'cccc', 2000);
  assert.deepEqual(hellos(snapshot(p)).map((e) => e.id), [hello.id]);
});

// taken from an earlier build: what one open chat shows must not move
for (const [status, state, ids, running] of [['busy', 'working', [], 1], ['idle', 'idle', [], 0], ['waiting', 'idle', ['need:main:waiting'], 0]]) test(`one chat open, ${status}: as before`, () => {
  const p = make(); mainLog(p); chat(p, 'sess1', 1000, { status });
  const s = snapshot(p);
  assert.match(card(s, MAIN), /<h3>Your main assistant<\/h3>/);
  assert.equal(stateOf(s, MAIN), state);
  assert.deepEqual(s.events.map((e) => e.id), ids);
  assert.equal(s.lists.running.length, running);
  assert.equal(fs.existsSync(path.join(p.project, '.office/leads.json')), false);
});

test('a chat that comes back never shares a question id with another', () => {
  const p = make(); mainLog(p);
  const ids = () => asksOf(snapshot(p)).map((e) => e.id);
  chat(p, 'sess1', 1000, { status: 'waiting' }); chat(p, 'aaaa', 2000); ids();
  close(p, 'sess1'); close(p, 'aaaa');
  chat(p, 'bbbb', 3000, { status: 'waiting' }); chat(p, 'cccc', 4000); ids();
  chat(p, 'sess1', 1000, { status: 'waiting' });
  assert.equal(new Set(ids()).size, 2);
});
