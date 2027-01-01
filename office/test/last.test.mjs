import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { makeProject, mainLog } from './make.mjs';
import { snapshot } from '../src/model.mjs';
process.env.OFFICE_PORT = '46310';
const { start, stop, find } = await import('../src/running.mjs');

test('everyone on the floor can be reached by Tab, numbered in order within a room, and opens with Enter', () => {
  const p = makeProject(12, () => 'Reviews code'); mainLog(p);
  const d = snapshot({ project: p.project, home: p.home });
  for (const r of d.facts.rooms) {
    const plate = d.floor.svg.split(`data-plate="${r.id}"`)[1].split('data-plate="')[0];
    const who = [...plate.matchAll(/<g class="who" data-who="([^"]+)" tabindex="0" role="button" aria-label="([^"]+)">/g)];
    assert.deepEqual(who.map((m) => m[1]), r.members); assert.ok(who.every((m) => d.desks[m[1]] && m[2].length > 3));
  }
  assert.match(fs.readFileSync(new URL('../src/page-script.js', import.meta.url), 'utf8'), /g\[data-who\]/);
});
test('two opens at the same instant give one office', async () => {
  const p = makeProject(1);
  try {
    const got = await Promise.all([start(p.project), start(p.project), start(p.project)]);
    assert.equal(new Set(got.map((g) => g.port)).size, 1); assert.equal(got.filter((g) => !g.already).length, 1);
    assert.equal((await find(p.project)).length, 1); assert.ok(!fs.existsSync(path.join(p.project, '.office/starting.lock')));
  } finally { await stop(p.project); }
});
test('a lock left behind does not stop the office opening', async () => {
  const p = makeProject(1), f = path.join(p.project, '.office/starting.lock');
  fs.mkdirSync(path.dirname(f)); fs.writeFileSync(f, ''); const old = new Date(Date.now() - 120e3); fs.utimesSync(f, old, old);
  try { assert.equal((await start(p.project)).already, false); } finally { await stop(p.project); }
});
