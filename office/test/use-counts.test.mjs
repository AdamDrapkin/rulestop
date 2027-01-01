// The counts an owner reads, against the records a made company has on disk.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { make, wake } from '../examples/company.mjs';
import { gather } from '../src/work/index.mjs';
import { readState } from '../src/readers/index.mjs';

test('a claimed ticket an agent works on stands under Tickets in progress, once', () => {
  const made = make({ agents: 26, kind: 'software', seed: 7, out: fs.mkdtempSync(path.join(os.tmpdir(), 'use-counts-')) });
  wake(made);
  const c = made.company;
  // the state as the page reads it: the made company's sessions are awake
  const state = readState({ project: made.project, home: made.home, now: Date.now() });
  const work = gather({ project: made.project, home: made.home, state });
  const atWork = new Set(c.jobs.filter((j) => j.end === 'working').map((j) => `${j.agent}|${j.title}`));
  const tickets = c.tickets.filter((t) => t.state === 'running' && atWork.has(`${t.owner}|${t.title}`));
  assert.ok(tickets.length > 3, 'the company has claimed tickets at work');
  const shown = work.doing.lines.filter((x) => x.ticket);
  const titles = shown.map((x) => x.text), running = new Set(c.tickets.filter((t) => t.state === 'running').map((t) => t.title));
  for (const t of tickets) assert.equal(titles.filter((x) => x === t.title).length, 1, t.title);
  // one that has said nothing for a while is still in progress, and is a ticket all the same
  assert.equal(new Set(titles).size, titles.length);
  assert.ok(titles.every((x) => running.has(x)));
});
