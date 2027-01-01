// What the office counts equals what the made company's records hold, at every size.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { make, wake } from '../examples/company.mjs';
import { snapshot } from '../src/model.mjs';
import { workNow } from '../src/work/now.mjs';
import { pastOf } from '../src/past.mjs';

delete process.env.CLAUDE_CONFIG_DIR; // the made company has its own home; the shell's setting must not point elsewhere

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'oo-counts-'));
test.after(() => fs.rmSync(root, { recursive: true, force: true }));
let n = 0;
function seen(agents, kinds) {
  const p = make({ agents, kinds, kind: 'software', seed: 2, out: path.join(root, String(++n)) }); wake(p);
  const s = snapshot({ project: p.project, home: p.home }), c = p.company;
  const jobs = (end) => c.jobs.filter((j) => j.end === end).length, tickets = (...st) => c.tickets.filter((t) => st.includes(t.state)).length;
  const section = (title) => Number(new RegExp(`<h2>${title}</h2><span class="big">(\\d+)`).exec(s.slab)?.[1] || 0);
  return {
    s, c,
    office: { working: s.lists.running.filter((x) => x.card !== 'p::main').length, silent: s.lists.stuck.length, finished: s.lists.done.length, planned: section('Planned') },
    records: { working: jobs('working'), silent: jobs('silent'), finished: c.jobs.filter((j) => j.end === 'finished' && !j.days).length, planned: tickets('planned') },
  };
}

for (const agents of [1, 10, 41, 100, 150]) test(`${agents} agents: working, silent, planned and finished equal the records, and each opens a card`, () => {
  const { s, office, records } = seen(agents);
  assert.deepEqual(office, records);
  for (const x of [...s.lists.running, ...s.lists.stuck]) assert.ok(s.cards[x.card], x.who);
});

test('a ticket stuck for a reason that begins with "Nobody" shows the reason', () => {
  const p = make({ agents: 5, kind: 'software', out: path.join(root, 'nobody') });
  fs.writeFileSync(path.join(p.project, 'tickets/999-cellar.md'), 'Status: stuck\nOwner: x\nReason: Nobody has the key to the cellar\n\n## Goal\nOpen the cellar\n');
  assert.match(snapshot({ project: p.project, home: p.home }).slab, /Nobody has the key to the cellar/);
});

for (const [agents, kinds] of [[1, 1], [10, 1], [41, 7], [150, 3], [150, 150]]) test(`${agents} agents of ${kinds} kinds: one agent file for each kind, and the counts hold`, () => {
  const { s, c, office, records } = seen(agents, kinds);
  assert.equal(c.team.length, kinds); assert.equal(s.facts.found, kinds); assert.equal(c.agents, agents);
  const names = new Set(c.team.map((a) => a.name));
  assert.ok(c.jobs.every((j) => names.has(j.agent)));
  assert.deepEqual(office, records);
});

test('--kinds has to be from 1 to 150 and no more than the agents', () => {
  for (const kinds of [0, 151, 11]) assert.throws(() => make({ agents: 10, kinds, kind: 'software', out: path.join(root, 'no') }), /--kinds/);
});
