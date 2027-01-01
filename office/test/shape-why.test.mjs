// A changed group or step carries its reason: it is kept, shown before the yes and on the page, and can be taken back.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { readShape } from '../src/shape.mjs';
import { dress } from '../src/shape-page.mjs';

const bin = fileURLToPath(new URL('../bin/shape.mjs', import.meta.url));
const project = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'why-')); fs.writeFileSync(path.join(d, 'built.md'), '- one\n'); return d; };
const run = (args, input = '') => spawnSync(process.execPath, [bin, ...args], { input, encoding: 'utf8' });
const layout = (why, more) => ({ groups: [{ name: 'Guests', why }], steps: [{ name: 'Built', file: 'built.md', why: more }] });
const first = layout('they are <asked> first', 'you asked to see it');

test('try shows each reason and writes nothing; write keeps it; undo takes it back', () => {
  const dir = project();
  const t = run([dir, 'try'], JSON.stringify(first));
  assert.equal(t.status, 0, t.stdout); assert.match(t.stdout, /why: they are <asked> first/); assert.match(t.stdout, /why: you asked to see it/);
  assert.equal(run([dir, 'write', '--yes'], JSON.stringify(first)).status, 0);
  assert.deepEqual(readShape(dir), { shape: first, wrong: [] });
  const w = run([dir, 'write', '--yes'], JSON.stringify(layout('the venue asks for the list', 'you asked to see it')));
  assert.match(w.stdout, /Changed group: .*why: they are <asked> first -> .*why: the venue asks for the list/);
  assert.equal(run([dir, 'undo', '--yes']).status, 0);
  assert.deepEqual(readShape(dir).shape, first);
});
test('the page shows each reason, as words only', () => {
  const dir = project();
  const page = dress({ slab: '<div class="panels-in"><button type="button" class="see more" data-card="limits">', strip: '' }, { project: dir, shape: first, work: {} });
  assert.match(page.slab, /Why: they are &lt;asked&gt; first/); assert.match(page.strip, /Why: you asked to see it/);
});
test('a reason is some words, at most 140', () => {
  for (const why of ['x'.repeat(141), 7, '']) {
    const r = run([project(), 'try'], JSON.stringify({ groups: [{ name: 'G', why }] }));
    assert.equal(r.status, 1); assert.match(r.stdout, /"why" of group "G"/);
  }
});
test('the skill asks for a reason and the page about layouts says so', () => {
  for (const f of ['../skill/office/SKILL.md', '../../docs/office-layout.md']) assert.match(fs.readFileSync(new URL(f, import.meta.url), 'utf8'), /`why`/, f);
});
