// Made-up Codex records in the shape of codex rust-v0.179.0. No real data, no model.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { codex } from '../src/readers/codex.mjs';
import { claudeCode } from '../src/readers/claude-code.mjs';
import { readState, READERS } from '../src/readers/index.mjs';
import { snapshot } from '../src/model.mjs';
import { makeProject, run, mainLog, put, SECRET } from './make.mjs';

const read = (p, readers = [codex]) => readState({ project: p.project, home: p.home, now: Date.now() }, readers);
const line = (type, payload) => JSON.stringify({ timestamp: new Date().toISOString(), type, payload }) + '\n';
const ev = (type, more = {}) => line('event_msg', { type, turn_id: 't1', ...more });
const started = ev('task_started'), done = ev('task_complete', { last_agent_message: SECRET });
const call = (name, id = 'c1') => line('response_item', { type: 'function_call', name, call_id: id, arguments: SECRET });
const output = (id = 'c1') => line('response_item', { type: 'function_call_output', call_id: id, output: SECRET });
let n = 0;
function rec(p, body, { meta = {}, ageSec = 0, id = `id-${++n}`, day = '2026/01/02' } = {}) {
  const file = path.join(p.home, '.codex/sessions', day, `rollout-2026-01-02T03-04-05-${id}.jsonl`);
  put(file, line('session_meta', { id, cwd: p.project, source: 'cli', base_instructions: { text: SECRET + 'x'.repeat(100000) }, ...meta }) + body);
  const t = new Date(Date.now() - ageSec * 1000); fs.utimesSync(file, t, t);
  return file;
}
const spawn = (role) => ({ source: { subagent: { thread_spawn: { parent_thread_id: 'main', depth: 1, agent_role: role } } } });

test('no Codex records, or only other projects: nothing available', () => {
  const p = makeProject(0);
  assert.equal(read(p).available, false);
  rec(p, started, { meta: { cwd: '/somewhere/else' } });
  assert.equal(read(p).available, false);
});
test('main: working while fresh, idle after the answer or a stop, unknown when quiet mid-turn', () => {
  for (const [body, ageSec, want] of [[started + call('exec_command'), 0, 'working'], [started + done, 0, 'idle'], [started + ev('turn_aborted', { reason: 'interrupted' }), 0, 'idle'], [started + call('exec_command'), 900, 'unknown']]) {
    const p = makeProject(0); rec(p, body, { ageSec });
    const s = read(p);
    assert.equal(s.main.state, want); assert.equal(s.available, true); assert.equal(s.runs.length, 0);
    assert.ok(!JSON.stringify([s.main, s.runs]).includes(SECRET));
  }
});
test('the step is told by the tool name, in the words the page knows', () => {
  const p = makeProject(0); rec(p, started + call('apply_patch'));
  assert.equal(read(p).main.step, 'Edit');
});
test('needs you: only a question with no answer on record, in an open turn, under an hour old', () => {
  const asks = (body, ageSec = 0) => { const p = makeProject(0); rec(p, body, { ageSec }); return read(p).main.asks; };
  assert.deepEqual(asks(started + call('request_user_input'), 600), ['codex-question']);
  assert.deepEqual(asks(started + call('request_user_input') + output()), []);
  assert.deepEqual(asks(started + call('request_user_input') + ev('turn_aborted')), []);
  assert.deepEqual(asks(started + call('request_user_input_async')), []);
  assert.deepEqual(asks(started + call('request_user_input'), 2 * 3600), []);
});
test('helpers: finished only with a written answer and no error; no title, never text', () => {
  const p = makeProject(0);
  rec(p, started, { meta: spawn('w') });
  rec(p, started + done, { meta: spawn('f') });
  rec(p, started + done, { meta: spawn('old'), ageSec: 9999 });
  rec(p, started + ev('task_complete', { last_agent_message: null }), { meta: spawn('mute') });
  rec(p, started + ev('task_complete', { last_agent_message: SECRET, error: { message: SECRET } }), { meta: spawn('err') });
  rec(p, started, { meta: spawn('quiet'), ageSec: 1500 });
  rec(p, started, { meta: spawn(undefined) });
  rec(p, started, { meta: { source: { internal: 'guardian' } } });
  rec(p, started, { meta: { source: { subagent: 'review' } } });
  const s = read(p), of = (a) => s.runs.find((r) => r.agent === a);
  assert.deepEqual(['w', 'f', 'old', 'mute', 'err', 'quiet'].map((a) => of('codex ' + a).state), ['working', 'finished', 'idle', 'unknown', 'unknown', 'unknown']);
  assert.equal(of('codex helper').state, 'working'); assert.equal(s.runs.length, 7);
  assert.equal(of('codex f').ended, true); assert.equal(of('codex mute').ended, false);
  assert.ok(s.runs.every((r) => r.title === '' && r.quietMin === 0));
  assert.ok(!JSON.stringify([s.main, s.runs, [...s.seen]]).includes(SECRET));
});
test('broken, cut, huge and old-format files change nothing; only the end is read', () => {
  const p = makeProject(0);
  rec(p, started);
  const dir = path.join(p.home, '.codex/sessions/2026/01/02');
  put(path.join(dir, 'rollout-a.jsonl'), '{"type":"session_meta","payload":{"cwd":');
  put(path.join(dir, 'rollout-b.jsonl'), 'x'.repeat(6 << 20));
  put(path.join(dir, 'rollout-c.jsonl'), JSON.stringify({ id: 'o', timestamp: 'x', instructions: null }) + '\n');
  put(path.join(dir, 'rollout-d.jsonl'), 'null\n');
  fs.mkdirSync(path.join(dir, 'rollout-e.jsonl'));
  assert.equal(read(p).main.state, 'working');
  const q = makeProject(0); rec(q, started + ('{"junk":"' + 'y'.repeat(200000) + '"}\n') + call('exec_command') + '{"cut');
  assert.equal(read(q).main.state, 'working');
});
test('the page names a tool only when two are in use', () => {
  const p = makeProject(0); mainLog(p); run(p, 'helper-a');
  const bare = () => { const { built, clock, ...s } = snapshot({ project: p.project, home: p.home }); return JSON.stringify(s).replace(/"at":\d+|data-built=\\"\d+\\"/g, ''); };
  const before = bare();
  rec(p, started, { meta: { cwd: '/somewhere/else' } });
  assert.equal(bare(), before); assert.ok(!before.includes('Codex') && !before.includes('Works in'));
  assert.deepEqual(READERS.slice(0, 2), [claudeCode, codex]);
  rec(p, started + call('request_user_input'));
  const s = snapshot({ project: p.project, home: p.home }), main = s.cards[s.desks[':main']];
  assert.match(main, /Works in<\/dt><dd>Codex</); assert.match(s.cards[s.desks['helper-a']], /Works in<\/dt><dd>Claude Code</);
  assert.equal(s.needs, 1); assert.match(s.slab, /Answer it in Codex\./);
});
test('Codex alone: no tool is named on a card, and the page does not call it Claude Code', () => {
  const p = makeProject(1); rec(p, started + call('request_user_input'));
  const s = snapshot({ project: p.project, home: p.home });
  assert.ok(!s.cards[s.desks[':main']].includes('Works in') && !s.cards[s.desks[':main']].includes('Claude Code'));
  assert.match(s.slab, /Answer it in Codex\./);
});
