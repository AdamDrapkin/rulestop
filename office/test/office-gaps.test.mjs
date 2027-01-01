// Small gaps in the office for others, each on a made-up project.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { gather } from '../src/work/index.mjs';
import { snapshot } from '../src/model.mjs';
import { panelParts } from '../src/panel.mjs';
import { note } from './companies.mjs';
import { makeProject, run, mainLog, session, fail, put } from './make.mjs';

const HOUR = 3600e3;
const ticket = (status, owner, title, more = '') => `Status: ${status}\nOwner: ${owner}\nBlocked by: none\n${more}\n## Goal\n${title}\n`;
const shot = (p, extra = {}) => snapshot({ project: p.project, home: p.home, ...extra });
const mains = (s) => s.facts.people.filter((x) => x.key.startsWith(':main'));

test('a second session of the same project shows that it is there', () => {
  const p = makeProject(0);
  mainLog(p, { last: ['assistant', 'tool_use'] });
  session(p, { id: 'sess1', status: 'busy' });
  assert.equal(mains(shot(p)).length, 1);
  session(p, { id: 'sess2', status: 'busy', pid: process.ppid });
  const s = shot(p);
  assert.equal(mains(s).length, 2, 'a second figure at the lead\'s place');
  assert.match(s.said, /2 sessions of your main assistant are open/);
  assert.match(JSON.stringify(s.cards), /<h3>Main lead 2<\/h3>/);
  // one that only waits is there too, and not said to be at work
  session(p, { id: 'sess2', status: 'idle', pid: process.ppid });
  const w = shot(p);
  assert.equal(mains(w).length, 2);
  assert.equal(mains(w)[1].state, 'idle');
});

test('a helper with no agent file that failed stays seen, and the top line does not say nothing waits', () => {
  const p = makeProject(1);
  session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  run(p, 'menu-writer', { title: 'write the menu', ageSec: 30 });
  fail(p, 'menu-writer');
  const s = shot(p);
  assert.ok(s.facts.people.some((x) => x.key === 'menu-writer'), 'still on the floor');
  assert.match(JSON.stringify(s.cards), /Stopped by an error/);
  assert.doesNotMatch(s.said, /Nothing waits for you/);
  assert.match(s.said, /1 job failed/);
});

test('a finished ticket with no day is listed, not only counted', () => {
  const p = makeProject(0), now = Date.now(), when = new Date(now - 2 * HOUR);
  // several changed in the same moment: their time says nothing about the day
  for (let i = 1; i <= 6; i++) { const f = note(p, `tickets/0${i}-t.md`, ticket('resolved', 'ann', `Job ${i}`)) || path.join(p.project, `tickets/0${i}-t.md`); fs.utimesSync(f, when, when); }
  const w = gather({ project: p.project, home: p.home, now, old: false });
  assert.equal(w.finished.undated, 6);
  assert.equal(w.finished.undatedLines.length, 6);
  assert.equal(w.finished.undatedLines[0].who, 'ann');
  const esc = (s) => String(s);
  const out = panelParts({ work: w, show: () => true, needsCount: 0, esc, ago: () => '', now, sec: (t, b, body) => t + b + body, li: (m, l, x) => x.what, lineCard: () => 'c' })(12);
  assert.match(out.finished, /Job 3/, 'the side list names them');
});

const claimed = (p, owner, hours, now) => { note(p, 'tickets/01-a.md', ticket('claimed', owner, 'Count the compost')); const t = new Date(now - hours * HOUR); fs.utimesSync(path.join(p.project, 'tickets/01-a.md'), t, t); };
const lists = (p, now, state) => gather({ project: p.project, home: p.home, now, state, old: false, idle: 20 * 60e3 });
const idle = { main: { state: 'idle', asks: [], tools: [] }, runs: [], available: true };

test('a ticket claimed by name, untouched for hours with no run behind it, says so and is not in progress', () => {
  const p = makeProject(0), now = Date.now();
  claimed(p, 'ann', 4, now);
  const w = lists(p, now, idle);
  assert.deepEqual(w.doing.lines, []);
  assert.equal(w.stuck.lines.length, 1);
  assert.match(w.stuck.lines[0].why[0], /^Claimed by ann, but no run of it is recorded and the ticket was last changed 4 h ago$/);
});
test('it is left in progress when something is behind it', () => {
  const now = Date.now(), working = (agent, title, state = 'working') => ({ id: 'r', agent, title, state, at: now, born: now - HOUR, ended: state === 'finished', tool: 'Claude Code' });
  const look = (owner, hours, state) => { const p = makeProject(0); claimed(p, owner, hours, now); return lists(p, now, state); };
  assert.equal(look('ann', 1, idle).doing.total, 1, 'one hour is not hours');
  assert.equal(look('ann', 4, { ...idle, runs: [working('ann', 'count the compost')] }).doing.total >= 1, true, 'a run of it is at work');
  assert.equal(look('ann', 4, { ...idle, runs: [working('ann', 'another thing')] }).stuck.total, 0, 'its owner is at work');
  assert.equal(look('main assistant', 4, { ...idle, main: { state: 'working', asks: [], tools: [] } }).stuck.total, 0, 'the main assistant is at work on it');
});
