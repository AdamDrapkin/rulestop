// Paper airplanes: one for every order in the records, to the right person, in the sender's colour.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import path from 'node:path';
import '../src/planes.js';
import { snapshot } from '../src/model.mjs';
import { ROOMS } from '../src/rooms.mjs';
import { makeProject, put, SECRET } from './make.mjs';

const P = globalThis.OfficePlanes;
const iso = (ms) => new Date(ms).toISOString();
const call = (file, at, id, name, input) => fs.appendFileSync(file, JSON.stringify({ type: 'assistant', timestamp: iso(at), message: { role: 'assistant', content: [{ type: 'tool_use', id, name, input }] } }) + '\n');
const refused = (file, id) => fs.appendFileSync(file, JSON.stringify({ type: 'user', message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: id, is_error: true, content: 'no' }] } }) + '\n');
const sub = (p) => path.join(p.records, 'sess1', 'subagents');
const logOf = (p, run) => (run ? path.join(sub(p), `agent-${run}.jsonl`) : path.join(p.records, 'sess1.jsonl'));
// a helper's two files; its note names the call that started it
function helper(p, run, agent, toolUseId) {
  put(path.join(sub(p), `agent-${run}.meta.json`), JSON.stringify({ agentType: agent, description: 'a job', toolUseId }));
  if (!fs.existsSync(logOf(p, run))) put(logOf(p, run), '');
}
const read = (p, now) => P.orders({ fs, path, dir: p.records, now });

test('an order is a helper started or one word sent down; a report upward or a refused call is none', () => {
  const p = makeProject(3); put(logOf(p), ''); const now = Date.now();
  call(logOf(p), now, 't1', 'Task', { subagent_type: 'helper-1', prompt: SECRET }); helper(p, 'a1', 'helper-1', 't1');
  call(logOf(p), now, 't2', 'SendMessage', { to: 'a1', message: SECRET });
  call(logOf(p), now, 't3', 'Agent', { subagent_type: 'helper-2' }); refused(logOf(p), 't3');
  call(logOf(p, 'a1'), now, 't4', 'Agent', { subagent_type: 'helper-3', name: 'scout', prompt: SECRET }); helper(p, 'a3', 'helper-3', 't4');
  call(logOf(p, 'a1'), now, 't5', 'SendMessage', { to: 'scout', message: SECRET });
  call(logOf(p, 'a3'), now, 't6', 'SendMessage', { to: 'main', message: SECRET });
  call(logOf(p, 'a3'), now, 't7', 'SendMessage', { to: 'a1', message: SECRET });
  const got = read(p, now);
  assert.deepEqual(got.map((o) => [o.id, o.from?.agent || ':main', o.to.agent]).sort(), [['t1', ':main', 'helper-1'], ['t2', ':main', 'helper-1'], ['t4', 'helper-1', 'helper-3'], ['t5', 'helper-1', 'helper-3']]);
  assert.ok(!JSON.stringify(got).includes(SECRET), 'no message text');
  assert.deepEqual(read(p, now + 11 * 60e3), [], 'old orders are not handed on');
});

test('a plane has its sender\'s colour: blue the main lead, yellow leads under it, else the team colour', () => {
  const p = makeProject(3, (i) => ['Coordinates the team', 'Builds the features', 'Reviews code and tests it'][i - 1]); put(logOf(p), ''); const now = Date.now();
  call(logOf(p), now, 't1', 'Task', {}); helper(p, 'a1', 'helper-1', 't1');
  call(logOf(p), now, 't2', 'Task', {}); helper(p, 'a2', 'helper-2', 't2');
  call(logOf(p), now, 't3', 'Task', {}); helper(p, 'a3', 'helper-3', 't3');
  call(logOf(p, 'a1'), now, 't4', 'SendMessage', { to: 'a2' });
  call(logOf(p, 'a2'), now, 't5', 'SendMessage', { to: 'a3' });
  const colour = Object.fromEntries(snapshot({ project: p.project, home: p.home }).orders.map((o) => [o.id, o.colour]));
  assert.deepEqual(colour, { t1: P.BLUE, t2: P.BLUE, t3: P.BLUE, t4: P.YELLOW, t5: ROOMS.building.color });
  // a helper that has helpers of its own is a lead, wherever it sits
  call(logOf(p, 'a2'), now, 't6', 'Task', {}); helper(p, 'a4', 'helper-3', 't6');
  assert.equal(snapshot({ project: p.project, home: p.home }).orders.find((o) => o.id === 't5').colour, P.YELLOW);
  for (const c of [P.BLUE, P.YELLOW, ROOMS.building.color]) { const s = P.shape(c); assert.ok(s.includes(`fill="${c}"`) && s.includes(`fill="${P.shade(c)}"`) && /stroke="#fff/i.test(s), 'two tones and a light edge'); }
});

test('as many planes as orders in a made-up hour, each to the right person', () => {
  const p = makeProject(4); put(logOf(p), ''); const start = Date.now() - 3600e3, want = [], flown = [], plan = P.planner();
  assert.deepEqual(plan.take([], {}), []);
  for (let i = 1; i <= 4; i++) helper(p, 'a' + i, 'helper-' + i, 's' + i);
  for (let step = 0, n = 0; step < 360; step++) {
    const now = start + step * 10e3;
    if (step % 7 === 0) { const to = 1 + (n % 4), id = n < 4 ? 's' + (n + 1) : 'm' + n;
      call(logOf(p), now, id, n < 4 ? 'Task' : 'SendMessage', n < 4 ? {} : { to: 'a' + to }); want.push([id, 'helper-' + to]); n++; }
    for (const f of plan.take(read(p, now), {})) flown.push([f.id, f.to.agent]);
  }
  assert.ok(want.length > 50);
  assert.deepEqual(flown, want);
});

test('never on first load, never twice, nothing with less motion; past eight a number on the last', () => {
  const o = (i) => ({ id: 'o' + i, age: 1, to: { agent: 'h' }, colour: P.BLUE });
  let plan = P.planner();
  assert.deepEqual(plan.take([o(1)], {}), [], 'first load');
  assert.equal(plan.take([o(1), o(2)], {}).length, 1);
  assert.deepEqual(plan.take([o(1), o(2)], {}), [], 'never twice');
  assert.deepEqual(plan.take([o(3)], { still: true }), []);
  assert.deepEqual(plan.take([o(3)], {}), [], 'what was not flown is not flown later');
  assert.deepEqual(plan.take([{ ...o(4), age: 300 }], {}), [], 'long past');
  const many = plan.take(Array.from({ length: 12 }, (_, i) => o(10 + i)), {});
  assert.equal(many.length, 8);
  assert.equal(many[7].more, 4);
  assert.ok(many.every((f, i) => !i || f.delay > many[i - 1].delay), 'one after another');
});

test('the way is a light arc, the nose along it; the plane only turns and moves', () => {
  for (const b of [[300, 0], [-300, 0], [0, 300], [0, -300], [200, 200], [-200, -200]]) {
    const a = [0, 0], mid = P.at(a, b, 0.5);
    assert.deepEqual(P.at(a, b, 0).slice(0, 2), a); assert.deepEqual(P.at(a, b, 1).slice(0, 2), b);
    assert.ok(mid[1] < b[1] / 2, 'lifted');
    for (const t of [0.1, 0.5, 0.9]) { const [x, y, deg] = P.at(a, b, t), n = P.at(a, b, t + 0.001);
      assert.ok(Math.abs(Math.atan2(n[1] - y, n[0] - x) * 180 / Math.PI - deg) < 1); }
  }
  assert.match(P.place(10, 20, 45, 2), /^translate\([^)]*\) rotate\([^)]*\) scale\(2\)$/);
  assert.equal(P.FLY, 1500);
});
