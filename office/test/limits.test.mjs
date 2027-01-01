// Limits that follow the person's own agents. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { makeProject, put, run, session, mainLog, past, DOES } from './make.mjs';
import { workOut, STANDARD, times } from '../src/limits.mjs';
import { snapshot } from '../src/model.mjs';

const MIN = 60e3, NOW = Date.parse('2026-03-20T12:00:00Z'), DAY = 864e5;
const job = (agent, pauseMin, i = 0, ended = true) => ({ agent, ended, pause: pauseMin * MIN, spans: [[NOW - (i + 1) * 3600e3, NOW - (i + 1) * 3600e3 + MIN]] });
const jobs = (agent, n, pauseMin) => Array.from({ length: n }, (_, i) => job(agent, pauseMin, i));
test('quiet after the usual longest pause, silent after twice it, never under today\'s, never over the ceiling', () => {
  const w = workOut({ history: [...jobs('slow', 5, 30), ...jobs('quick', 9, 1), ...jobs('huge', 6, 110)] });
  assert.deepEqual([w.of('slow').quiet, w.of('slow').stuck], [30 * MIN, 60 * MIN]);
  assert.deepEqual([w.of('quick').quiet, w.of('quick').stuck], [5 * MIN, 20 * MIN]);
  assert.deepEqual([w.of('huge').quiet, w.of('huge').stuck], [60 * MIN, 120 * MIN]);
  assert.equal(w.of('nobody').stuck, STANDARD.stuck);
});
test('under five finished jobs today\'s numbers stand; unfinished jobs do not count', () => {
  const w = workOut({ history: [...jobs('a', 4, 30), job('a', 30, 9, false)] });
  assert.equal(w.of('a').stuck, STANDARD.stuck); assert.equal(w.agents.length, 0); assert.equal(w.few, 1);
});
test('a record\'s pause and spans come from its times; a gap over two hours is not a pause', () => {
  const p = makeProject(0), f = path.join(p.root, 'r.jsonl');
  put(f, [0, 10, 40, 400, 401].map((m) => JSON.stringify({ timestamp: new Date(NOW + m * MIN).toISOString() })).join('\n') + '\nnot json\n');
  const t = times(f);
  assert.equal(t.pause, 30 * MIN); assert.deepEqual(t.spans, [[NOW, NOW + 40 * MIN], [NOW + 400 * MIN, NOW + 401 * MIN]]);
});
test('an agent usually quiet for long is not called silent early, and a dead one is still noticed', () => {
  const p = makeProject(2); session(p);
  for (let i = 0; i < 5; i++) past(p, 'helper-1', i, { pauseMin: 30 });
  run(p, 'helper-1', { ageSec: 1500 }); run(p, 'helper-2', { ageSec: 1500 });
  const state = () => Object.fromEntries(snapshot({ project: p.project, home: p.home }).facts.people.map((x) => [x.key, x.state]));
  assert.equal(state()['helper-1'], 'working'); assert.equal(state()['helper-2'], 'stuck');
  run(p, 'helper-1', { ageSec: 3700 }); assert.equal(state()['helper-1'], 'stuck');
});

// days of work: on each of `days` days, `at` jobs run at the same moment
const busy = (days, at) => Array.from({ length: days }, (_, d) => Array.from({ length: at }, (_, i) => ({ agent: 'x' + i, ended: true, pause: 0, spans: [[NOW - d * DAY, NOW - d * DAY + 10 * MIN]] }))).flat();
test('seats follow a busy day, between twelve and what the floor holds, and only move by a quarter', () => {
  const s = (o) => workOut(o).seats;
  assert.deepEqual(s({ history: busy(4, 30) }), { n: 12, from: 'standard', days: 4 });
  assert.deepEqual(s({ history: busy(6, 24) }), { n: 24, from: 'records', days: 6 });
  assert.equal(s({ history: busy(6, 2) }).n, 12);
  assert.equal(s({ history: busy(6, 90) }).n, 40);
  assert.equal(s({ history: busy(6, 14) }).n, 12);
  assert.equal(s({ history: busy(6, 24), seatsBefore: 30 }).n, 30);
  assert.equal(s({ history: busy(6, 24), seatsBefore: 32 }).n, 24);
  assert.equal(s({ history: busy(6, 24), set: { seats: 7 } }).n, 7);
});
test('worked-out seats cap a crowded office, those at work first; "seat everyone" and "seats" win', () => {
  const p = makeProject(0); mainLog(p); session(p);
  for (let i = 1; i <= 30; i++) put(path.join(p.home, '.claude/agents', `helper-${i}.md`), `---\nname: helper-${i}\ndescription: ${DOES[(i - 1) % 2]}\n---\n`);
  for (let d = 1; d <= 5; d++) for (let i = 1; i <= 16; i++) past(p, `helper-${i}`, d, { daysAgo: d });
  run(p, 'helper-30');
  const look = () => snapshot({ project: p.project, home: p.home });
  const d = look();
  assert.equal(d.facts.seated, 16); assert.ok(d.facts.people.some((x) => x.key === 'helper-30')); assert.match(d.slab, /busy day/);
  put(path.join(p.project, '.office/settings.json'), JSON.stringify({ seatAll: true })); assert.equal(look().facts.seated, 30);
  put(path.join(p.project, '.office/business.json'), JSON.stringify({ seats: 3 })); assert.equal(look().facts.seated, 3);
});
test('a worked-out number never lists a project\'s own agent while there are 40 or fewer', () => {
  for (const [n, seated] of [[20, 20], [40, 40], [41, 16]]) {
    const p = makeProject(n); mainLog(p); session(p);
    for (let d = 1; d <= 5; d++) for (let i = 1; i <= 16; i++) past(p, `helper-${i}`, d, { daysAgo: d });
    const look = () => snapshot({ project: p.project, home: p.home });
    assert.equal(look().facts.seated, seated, `${n} of its own`);
    if (n !== 20) continue;
    assert.equal(look().facts.listed.length, 0); assert.doesNotMatch(look().slab, /Listed, not seated/);
    put(path.join(p.project, '.office/business.json'), JSON.stringify({ seats: 3 })); assert.equal(look().facts.seated, 3);
  }
});
