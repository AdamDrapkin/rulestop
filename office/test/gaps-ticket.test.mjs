// A ticket marked in progress with nobody on it, untouched past the stuck time, does not stand in progress: it stands under Stuck.
import test from 'node:test'; import assert from 'node:assert/strict';
import { gather } from '../src/work/index.mjs';
import { snapshot } from '../src/model.mjs';
import { note } from './companies.mjs';
import { makeProject } from './make.mjs';

const ticket = (status, title, owner = '') => `Status: ${status}\nOwner: ${owner}\nBlocked by: none\n\n## Goal\n${title}\n`;
const texts = (l) => l.lines.map((x) => x.text);
const look = (p, st) => gather({ project: p.project, home: p.home, state: st, old: false });

test('in progress, nobody on it, untouched for days: it stands under Stuck, says so and since when', () => {
  const p = makeProject(0);
  note(p, 'tickets/01-a.md', ticket('in progress', 'Count the compost'), 10);
  note(p, 'tickets/02-b.md', ticket('claimed', 'Sweep the shop'), 10);
  const w = look(p);
  assert.deepEqual(texts(w.doing), []);
  assert.deepEqual(texts(w.stuck).sort(), ['Count the compost', 'Sweep the shop']);
  for (const x of w.stuck.lines) { assert.deepEqual(x.why, ['Nobody is on it']); assert.match(x.told, /^Since /); assert.equal(x.failed, false); }
});

test('a fresh one and one a helper is at work on stay in progress; one with somebody named and no run behind it says so', () => {
  const p = makeProject(0);
  note(p, 'tickets/01-a.md', ticket('claimed', 'Count the compost'));
  note(p, 'tickets/02-b.md', ticket('claimed', 'Sweep the shop', 'ann'), 10);
  note(p, 'tickets/03-c.md', ticket('claimed', 'Order the boxes'), 10);
  const now = Date.now(), runs = [{ id: 'h1', agent: 'builder', title: 'order the boxes', state: 'working', at: now, born: now, tool: 'Claude Code', quietMin: 0, refused: 0 }];
  const w = look(p, { main: { state: 'idle', asks: [] }, runs, available: true });
  for (const t of ['Count the compost', 'Order the boxes']) assert.ok(texts(w.doing).includes(t), t);
  assert.deepEqual(texts(w.stuck), ['Sweep the shop']);
  assert.match(w.stuck.lines[0].why[0], /^Claimed by ann, but no run of it is recorded/);
  assert.ok(!texts(w.doing).includes('Sweep the shop'));
});

test('the made page shows it under Stuck or failed, and not in progress', () => {
  const p = makeProject(0);
  note(p, 'tickets/01-a.md', ticket('in progress', 'Count the compost'), 10);
  const page = snapshot(p).slab, part = (name) => page.split('<section').find((s) => s.includes(`data-p="${name}"`)) || '';
  assert.match(part('w-stuck'), /Stuck or failed.*Count the compost\. Nobody is on it\. Since /s);
  assert.doesNotMatch(part('w-doing'), /Count the compost/);
});
