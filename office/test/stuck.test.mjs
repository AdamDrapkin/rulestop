// Whoever is stuck, blocked, failed or left waiting stands under "Stuck or failed", and ordinary work does not.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { gather } from '../src/work/index.mjs';
import { snapshot } from '../src/model.mjs';
import { note } from './companies.mjs';
import { makeProject, put, run, mainLog, session } from './make.mjs';

const MIN = 60e3, IDLE = 20 * MIN;
const ticket = (status, owner, title, more = '') => `Status: ${status}\nOwner: ${owner}\nBlocked by: none\n${more}\n## Goal\n${title}\n`;
const helper = (agent, title, state, at) => ({ id: `${agent}-${title}`, agent, title, state: state === 'failed' || state === 'stopped' || state === 'unknown' ? 'unknown' : state === 'finished' ? 'finished' : state, at, born: at - 30 * MIN, ended: state === 'finished', stop: state === 'failed' ? 'error' : state === 'stopped' ? 'stopped' : '', tool: 'Claude Code', quietMin: state === 'stuck' ? 25 : 0, refused: 0 });
const state = (runs, main = 'working') => ({ main: { state: main, asks: [] }, runs, available: true });
const look = (p, st, now) => gather({ project: p.project, home: p.home, now, state: st, old: false, idle: IDLE }).stuck.lines;
const only = (lines, text) => lines.filter((l) => l.text === text);

test('a job whose helper is gone stands under Stuck after the set time, with since when, and leaves when mended', () => {
  const p = makeProject(0), now = Date.now() + 90 * MIN;
  note(p, 'tickets/01-a.md', ticket('claimed', 'ann', 'Count the compost'));
  assert.deepEqual(look(p, state([helper('ann', 'count the compost', 'unknown', now - 5 * MIN)]), now), [], 'five minutes is not yet');
  const [x] = look(p, state([helper('ann', 'count the compost', 'unknown', now - 25 * MIN)]), now);
  assert.equal(x.who, 'ann'); assert.match(x.why[0], /^Its helper is gone/); assert.match(x.told, /^Since /);
  assert.deepEqual(look(p, state([helper('ann', 'count the compost', 'working', now)]), now), [], 'someone is on it again');
});
test('a helper that says it is blocked, until the job is finished or taken up again', () => {
  const p = makeProject(0), now = Date.now(), at = (m) => new Date(now - m * MIN).toISOString();
  const lines = (rows) => put(path.join(p.project, '.rulestop/state/helpers.jsonl'), rows.map((r) => JSON.stringify({ session: 's', id: 'h1', kind: 'builder', task: '', result: '', ...r })).join('\n') + '\n');
  lines([{ event: 'start', at: at(9) }, { event: 'task', at: at(9), task: 'Order the boxes' }, { event: 'stop', at: at(3), result: 'BLOCKED: no supplier is named' }]);
  const [x] = only(look(p, state([]), now), 'Order the boxes');
  assert.equal(x.who, 'builder'); assert.equal(x.why[0], 'Says it is blocked: no supplier is named'); assert.ok(x.tell);
  note(p, 'tickets/02-b.md', ticket('resolved', 'builder', 'Order the boxes'));
  assert.deepEqual(look(p, state([]), now), []);
});
test('work that waits for the person stands under Needs you and not under Stuck', () => {
  const p = makeProject(0), now = Date.now();
  note(p, 'tickets/03-c.md', ticket('blocked', 'ann', 'Pick the colour', 'Waiting for: person\n'));
  const w = gather({ project: p.project, home: p.home, now, state: state([]), old: false, idle: IDLE });
  assert.deepEqual(w.stuck.lines, []); assert.equal(w.needs.lines.length, 1);
});
test('a lead with work waiting and nobody on it, only after it has stayed so for the set time', () => {
  const p = makeProject(0), start = Date.now();
  note(p, 'tickets/04-d.md', ticket('open', '', 'Sweep the shop'));
  for (let m = 0; m < 20; m += 2) assert.deepEqual(look(p, state([], 'idle'), start + m * MIN), [], `minute ${m}`);
  const [x] = look(p, state([], 'idle'), start + 20 * MIN);
  assert.equal(x.who, 'Your main assistant'); assert.match(x.text, /^1 ticket is ready and nobody is on it$/);
  assert.deepEqual(look(p, state([], 'working'), start + 21 * MIN), []);
  assert.deepEqual(look(p, state([], 'idle'), start + 22 * MIN), [], 'the time begins again');
});
test('a day with fifteen at work: two hours of ordinary work give no false one, and four faults show within two looks', (t) => {
  const p = makeProject(0), start = Date.now(), who = Array.from({ length: 15 }, (_, i) => `agent${i + 1}`);
  const job = (i) => `Job number ${i + 1} for the shop`, file = (i) => `tickets/${String(i + 1).padStart(2, '0')}-job.md`;
  who.forEach((w, i) => note(p, file(i), ticket('claimed', w, job(i))));
  note(p, 'tickets/20-next.md', ticket('open', '', 'Something for later'));
  const faults = [[1, 'failed'], [2, 'silent'], [3, 'gone'], [4, 'blocked']];
  // a look each two minutes. A job ends at its own time and its ticket is closed three minutes later
  const runs = (now, broken) => who.map((w, i) => {
    const bad = broken && faults.find((f) => f[0] === i)?.[1], at = start + 120 * MIN;
    if (bad === 'failed') return helper(w, job(i), 'failed', at);
    if (bad === 'silent') return helper(w, job(i), 'stuck', at - IDLE);
    if (bad === 'gone') return helper(w, job(i), 'unknown', at - IDLE);
    const ends = start + (40 + i * 5) * MIN;
    return !bad && i > 4 && now >= ends ? helper(w, job(i), 'finished', ends) : helper(w, job(i), 'working', now - 30e3);
  });
  let looks = 0, wrong = 0;
  for (let m = 0; m < 120; m += 2, looks++) {
    const now = start + m * MIN;
    who.forEach((w, i) => { if (i > 4 && now >= start + (43 + i * 5) * MIN) note(p, file(i), ticket('resolved', w, job(i))); });
    wrong += look(p, state(runs(now, false), m % 6 ? 'idle' : 'working'), now).length;
  }
  assert.equal(wrong, 0, 'false ones');
  note(p, file(4), ticket('blocked', 'agent5', job(4), 'Reason: the key is missing\n'));
  const now = start + 122 * MIN, seen = look(p, state(runs(now, true)), now);
  assert.deepEqual(new Set(seen.map((x) => x.who)), new Set(['agent2', 'agent3', 'agent4', 'agent5']), JSON.stringify(seen));
  assert.equal(seen.length, 4);
  t.diagnostic(`looks of ordinary work: ${looks}, false ones: ${wrong}; faults: ${faults.length}, shown at the first look: ${seen.length}`);
});
test('the figure on the floor shows who is stuck, and the bell hears it', () => {
  const p = makeProject(2);
  note(p, 'tickets/01-a.md', ticket('failed', 'helper-1', 'Count the compost', 'Reason: no scales\n'));
  mainLog(p); session(p, { status: 'idle' });
  const s = snapshot({ project: p.project, home: p.home });
  assert.match(s.cards['p:helper-1'], /Stuck/); assert.match(s.cards['p:helper-1'], /no scales/);
  assert.match(s.floor.svg + s.floor.tags, /data-screen="silent"/); assert.match(s.floor.tags, /helper-1: stuck/);
  assert.ok(s.events.some((e) => e.type === 'stuck' && e.who === 'helper-1'));
  assert.match(s.slab, /Since /);
});
