// The number of agents at work comes from one count, on the page and on the dashboard.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { snapshot } from '../src/model.mjs';
import { note } from '../src/cloudfile.mjs';
import { makeProject, put, run, mainLog, asked } from './make.mjs';

test('a lead at work, a lead waiting, two helpers, one quiet, and a cloud session: every place says the same', async (t) => {
  const p = makeProject(2);
  const chat = (id, startedAt, status) => put(path.join(p.home, '.claude/sessions', id + '.json'), JSON.stringify({ cwd: p.project, pid: process.pid, status, sessionId: id, startedAt }));
  mainLog(p, { ageSec: 200, last: ['assistant', 'tool_use'] });
  chat('sess1', 1000, 'busy'); chat('bbbb', 2000, 'waiting'); asked(p, 'AskUserQuestion', 'bbbb');
  run(p, 'helper-1'); run(p, 'helper-2', { ageSec: 200 });
  note(p.project, 'start', { name: 'Cloud Ann', job: 'mend the door', role: 'builder', lead: 'x' });
  const s = snapshot(p), n = s.lists.running.length;
  assert.equal(n, 4);
  assert.match(s.said, /4 agents working\./);
  assert.match(s.slab, /Running now<\/h2><span class="big">4 working/);
  assert.equal([...s.floor.svg.matchAll(/data-plate="\w+" data-agents="\d+" data-working="(\d+)"/g)].reduce((a, m) => a + +m[1], 0), n);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => new Promise((done) => { srv.closeAllConnections(); srv.close(done); }));
  const work = await (await fetch(`http://127.0.0.1:${srv.address().port}/work.json`, { headers: { 'x-office-key': computerKey(p.project) } })).json();
  assert.equal(work.atWork, n, 'the dashboard is told the same number');
  const view = fs.readFileSync(new URL('../src/records-view.js', import.meta.url), 'utf8');
  assert.match(view, /W\.atWork/, 'and its Running card shows it');
  assert.match(view, /pieces of work in progress/, 'and does not pass off pieces of work as agents');
});
