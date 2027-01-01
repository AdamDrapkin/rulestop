import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path';
import { claudeCode } from '../src/readers/claude-code.mjs';
import { readState } from '../src/readers/index.mjs';
import { makeProject, run, mainLog, session, asked, put, SECRET } from './make.mjs';
const read = (p, readers = [claudeCode]) => readState({ project: p.project, home: p.home, now: Date.now() }, readers);
const of = (s, a) => s.runs.find((r) => r.agent === a);
test('no records: nothing available, nobody is working', () => {
  const s = read(makeProject(3));
  assert.equal(s.available, false); assert.equal(s.main.state, 'unknown'); assert.equal(s.runs.length, 0);
});
test('working, finished, idle, not known', () => {
  const p = makeProject(0); mainLog(p);
  run(p, 'w'); run(p, 'f', { finished: true, last: ['assistant', 'end_turn'] }); run(p, 'quiet', { ageSec: 900 });
  run(p, 'old', { finished: true, ageSec: 9999 }); run(p, 'ancient', { ageSec: 3 * 86400 });
  const s = read(p);
  assert.deepEqual(['w', 'f', 'quiet', 'old'].map((a) => of(s, a).state), ['working', 'finished', 'unknown', 'idle']);
  assert.equal(of(s, 'ancient'), undefined); assert.ok(s.seen.has('ancient'));
  assert.equal(of(s, 'w').title, 'checking the sign-up page');
  assert.equal(s.main.state, 'idle');
  assert.ok(!JSON.stringify([s.main, s.runs]).includes(SECRET));
});
test('with the session open: quiet for minutes is said, 20 minutes is stuck, hours is not known', () => {
  const p = makeProject(0); session(p);
  run(p, 'q', { ageSec: 420 }); run(p, 's', { ageSec: 1500 }); run(p, 'gone', { ageSec: 7 * 3600 });
  run(p, 'other', { sess: 'sess2', ageSec: 1500 });
  const s = read(p);
  assert.deepEqual(['q', 's', 'gone', 'other'].map((a) => of(s, a).state), ['working', 'stuck', 'unknown', 'unknown']);
  assert.equal(of(s, 'q').quietMin, 7);
});
test('main: from the fresh log, and unknown when the log is quiet mid-turn', () => {
  const p = makeProject(0); mainLog(p, { last: ['user', null] }); assert.equal(read(p).main.state, 'working');
  mainLog(p, { last: ['user', null], ageSec: 900 }); assert.equal(read(p).main.state, 'unknown');
});
test('a session list entry counts only while its process is alive', () => {
  const p = makeProject(0); mainLog(p); session(p);
  assert.equal(read(p).main.state, 'working');
  session(p, { pid: 2 ** 22 + 12345 });
  assert.equal(read(p).main.state, 'idle');
});
test('a question or a plan waiting is seen by its tool name only', () => {
  const p = makeProject(0); session(p, { status: 'busy' }); asked(p);
  assert.deepEqual(read(p).main.asks, ['AskUserQuestion']);
  asked(p, 'ExitPlanMode'); assert.deepEqual(read(p).main.asks, ['ExitPlanMode']);
  asked(p, 'Bash'); assert.deepEqual(read(p).main.asks, []);
  assert.ok(!JSON.stringify(read(p).main).includes(SECRET));
});
test('ticket numbers leave the title; broken records never mean working', () => {
  const p = makeProject(0); run(p, 'a', { title: 'ABC-12 fix #44 the form (D-9)' }); run(p, 'b');
  put(path.join(p.records, 'sess1/subagents/agent-b.jsonl'), 'not json\n');
  put(path.join(p.records, 'sess1/subagents/agent-c.meta.json'), '{broken');
  const s = read(p);
  assert.equal(of(s, 'a').title, 'fix the form'); assert.equal(of(s, 'b').state, 'unknown'); assert.equal(of(s, 'c'), undefined);
});
test('another tool plugs in; a failing or odd reader gives no live news', () => {
  const p = makeProject(0);
  const bad = { id: 'x', available: () => true, read: () => { throw new Error(SECRET); } };
  assert.equal(read(p, [bad]).available, false);
  const odd = { id: 'y', available: () => true, read: () => ({ main: { state: 'busy!' }, runs: [{ id: 1, agent: 'a', state: 'thinking', title: 't' }], seen: new Map() }) };
  const s = read(p, [odd]); assert.equal(s.main.state, 'unknown'); assert.equal(s.runs[0].state, 'unknown');
});
