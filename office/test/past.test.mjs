// Past jobs are read a few at a time, kept as times only, and their folders looked at only when there is reason. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { makeProject, put, past, run, mainLog, SECRET } from './make.mjs';
import { snapshot } from '../src/model.mjs';
import { pastOf } from '../src/past.mjs';

const file = (p) => path.join(p.project, '.office/past.json');
const until = async (f) => { for (let i = 0; i < 2000 && !f(); i++) await new Promise((ok) => setTimeout(ok, 5)); assert.ok(f(), 'never finished'); };
// what is opened or looked at under the old jobs' folder while `work` runs
function watch(method, work) {
  const real = fs[method], seen = [];
  fs[method] = (f, ...a) => { if (String(f).includes(`${path.sep}old${path.sep}subagents${path.sep}`)) seen.push(String(f)); return real(f, ...a); };
  try { work(); } finally { fs[method] = real; }
  return seen;
}
const records = (list) => list.filter((f) => f.endsWith('.jsonl'));

test('the office is shown before past jobs are read: standard numbers, and "Your limits" says so', async () => {
  const p = makeProject(2); mainLog(p);
  for (let i = 0; i < 40; i++) past(p, 'helper-1', i, { pauseMin: 30, daysAgo: 2 + (i % 5) });
  const src = pastOf({ project: p.project, home: p.home, budget: 0 });
  const look = () => snapshot({ project: p.project, home: p.home, past: src });
  const first = look();
  assert.match(first.cards.limits, /still being worked out/);
  assert.doesNotMatch(first.cards.limits, /worked out from \d+ finished/);
  await until(() => !look().cards.limits.includes('still being worked out'));
  assert.match(look().cards.limits, /worked out from 40 finished jobs/);
  src.stop();
});
test('past jobs are read newest first, and a large record in more than one step', async () => {
  const p = makeProject(1);
  past(p, 'helper-1', 1, { daysAgo: 9, pauseMin: 1 }); past(p, 'helper-1', 2, { daysAgo: 1, pauseMin: 2 }); past(p, 'helper-1', 3, { daysAgo: 5, pauseMin: 3 });
  const src = pastOf({ project: p.project, home: p.home, wait: true });
  assert.deepEqual(src.look([], Date.now()).history.map((j) => j.pause / 60e3), [2, 3, 1]);
  const { learn } = await import('../src/limits.mjs');
  const big = path.join(p.root, 'big.jsonl'), row = JSON.stringify({ timestamp: new Date().toISOString(), pad: 'x'.repeat(1000) }) + '\n';
  put(big, row.repeat(2000) + JSON.stringify({ timestamp: new Date().toISOString(), pad: 'y'.repeat(300e3) }) + '\n');
  let steps = 0; const g = learn(big); let r = g.next(); while (!r.done) { steps++; r = g.next(); }
  assert.ok(steps > 10); assert.equal(r.value.spans.length, 1);
});
test('a finished job is not read again at the next start; a changed one is; only times are kept', () => {
  const p = makeProject(1);
  for (let i = 0; i < 6; i++) past(p, 'helper-1', i, { pauseMin: 30 });
  const start = () => pastOf({ project: p.project, home: p.home, wait: true }).look([], Date.now()).history;
  const first = start();
  const kept = fs.readFileSync(file(p), 'utf8');
  for (const word of [SECRET, 'helper-1', 'an old job', 'subagents', p.home]) assert.ok(!kept.includes(word), word);
  let again;
  assert.deepEqual(records(watch('openSync', () => { again = start(); })), []);
  assert.deepEqual(records(watch('readFileSync', () => start())), []);
  assert.deepEqual(again, first);
  past(p, 'helper-1', 3, { pauseMin: 50 });
  const read = records(watch('openSync', () => { again = start(); }));
  assert.equal(read.length, 1); assert.ok(again.some((j) => j.pause === 50 * 60e3));
});
test('a damaged file of kept times is ignored', () => {
  const p = makeProject(1);
  for (let i = 0; i < 6; i++) past(p, 'helper-1', i, { pauseMin: 30 });
  const start = () => pastOf({ project: p.project, home: p.home, wait: true }).look([], Date.now()).history;
  const first = start(), good = fs.readFileSync(file(p), 'utf8');
  const key = Object.keys(JSON.parse(good).jobs)[0];
  for (const bad of ['{"jobs":', 'null', '[1]', '{"v":1,"jobs":7}', good.replace(/\[\[\d+,\d+\]\]/, '"x"'), JSON.stringify({ v: 1, jobs: { [key]: null } })]) {
    put(file(p), bad);
    assert.deepEqual(start(), first, bad);
  }
  assert.ok(!fs.existsSync(file(p) + '.broken'));
});
test('old records are looked at again only when their folder changed or after a minute', () => {
  const p = makeProject(2); mainLog(p); run(p, 'helper-2');
  for (let i = 0; i < 6; i++) past(p, 'helper-1', i);
  // each pass is done within the one look that starts it: on a busy machine the standard few milliseconds end first, and
  // the pass then waits for a timer this test never yields to
  const src = pastOf({ project: p.project, home: p.home, budget: Infinity }), now = Date.now();
  const look = (at) => snapshot({ project: p.project, home: p.home, now: at, past: src });
  look(now);
  const stats = (at) => watch('statSync', () => look(at)).filter((f) => !f.endsWith('subagents')).length;
  assert.equal(stats(now + 1000), 0);
  assert.ok(stats(now + 61e3) >= 12);
  assert.equal(stats(now + 62e3), 0);
  past(p, 'helper-1', 7);
  assert.ok(stats(now + 63e3) >= 14);
  src.stop();
});
test('the first answer opens no note of an old job; the past pass does that in between', () => {
  const p = makeProject(2); mainLog(p);
  for (let i = 0; i < 20; i++) past(p, 'helper-1', i);
  const src = pastOf({ project: p.project, home: p.home, budget: 0 });
  assert.deepEqual(watch('readFileSync', () => snapshot({ project: p.project, home: p.home, past: src })), []);
  src.stop();
});
