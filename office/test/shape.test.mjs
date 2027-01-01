import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { readShape } from '../src/shape.mjs';

const bin = fileURLToPath(new URL('../bin/shape.mjs', import.meta.url));
const project = (files = {}) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'shape-'));
  for (const [f, text] of Object.entries(files)) { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.writeFileSync(path.join(dir, f), text); }
  return dir;
};
const run = (args, input = '') => spawnSync(process.execPath, [bin, ...args], { input, encoding: 'utf8' });
const layout = (dir) => path.join(dir, '.office', 'layout.json');
const good = {
  name: 'Pocket App', rooms: ['Build', 'Shop'], panels: { done: false },
  groups: [{ name: 'Users', words: ['app'] }, { name: 'Someday', later: true }],
  jobs: [{ text: 'Fix the sign-in', group: 'Users' }, { text: 'Loose end' }],
  steps: [{ name: 'Built', file: 'built.md', mark: 'ok' }, { name: 'Live', fill: 'the store listing' }],
};

test('a good file reads back whole, and no file is null without a complaint', () => {
  const dir = project({ '.office/layout.json': JSON.stringify(good), 'built.md': '- ok\n' });
  assert.deepEqual(readShape(dir), { shape: good, wrong: [] });
  assert.deepEqual(readShape(project()), { shape: null, wrong: [] });
});
test('a broken, huge or linked file is ignored with one sentence', () => {
  for (const text of ['{nope', '[1]', JSON.stringify({ name: 'x'.repeat(70000) })]) {
    const r = readShape(project({ '.office/layout.json': text }));
    assert.equal(r.shape, null); assert.equal(r.wrong.length, 1);
  }
  const dir = project({ 'other.json': '{"name":"x"}', '.office/keep': '' });
  fs.symlinkSync(path.join(dir, 'other.json'), layout(dir));
  assert.equal(readShape(dir).shape, null); assert.equal(readShape(dir).wrong.length, 1);
});
test('only valid parts are kept, and each wrong one is named', () => {
  const r = readShape(project({ '.office/layout.json': JSON.stringify({
    name: 'A\u001b[31mB\u009b\u202e', colour: 'red', panels: { needs: false, done: false, nope: true },
    rooms: ['One', 'one'], groups: [{ name: 'Other' }], jobs: [{ group: 'x' }],
  }) }));
  assert.equal(r.shape.name, 'A [31mB');
  assert.deepEqual(r.shape.panels, { done: false });
  assert.deepEqual(r.shape.rooms, ['One']);
  assert.ok(!('groups' in r.shape) && !('jobs' in r.shape) && !('colour' in r.shape));
  assert.ok(r.wrong.some((w) => /Needs you/.test(w)));
});
test('a step file stays inside the project, plain and of a listed kind', () => {
  const out = project({ 'secret.md': 'x' });
  const dir = project({ 'ok.csv': 'a\n1\n', '.env': 'K=1', 'a.txt': '', 'code.js': '', '.git/x.md': '' });
  fs.symlinkSync(path.join(out, 'secret.md'), path.join(dir, 'link.md'));
  fs.symlinkSync(path.join(dir, '.git', 'x.md'), path.join(dir, 'inside.md'));
  fs.symlinkSync(out, path.join(dir, 'away'));
  for (const file of ['../secret.md', path.join(dir, 'a.txt'), '.env', '.git/x.md', 'code.js', 'link.md', 'inside.md', 'away/secret.md', 'away/not-yet.md', 'a\u0000.md']) {
    const r = run([dir, 'write', '--yes'], JSON.stringify({ steps: [{ name: 'S', file }] }));
    assert.equal(r.status, 1, file); assert.ok(!fs.existsSync(layout(dir)), file);
  }
  assert.equal(run([dir, 'write', '--yes'], JSON.stringify({ steps: [{ name: 'S', file: 'ok.csv' }] })).status, 0);
});
test('try shows before and after and writes nothing; write needs a yes', () => {
  const dir = project({ 'built.md': '' });
  const t = run([dir, 'try'], JSON.stringify(good));
  assert.equal(t.status, 0); assert.match(t.stdout, /Before/); assert.match(t.stdout, /After/); assert.match(t.stdout, /Pocket App/); assert.match(t.stdout, /Done/i);
  const w = run([dir, 'write'], JSON.stringify(good));
  assert.equal(w.status, 1); assert.match(w.stdout, /Nothing was written/);
  assert.ok(!fs.existsSync(path.join(dir, '.office')));
  fs.writeFileSync(path.join(dir, 'new.json'), JSON.stringify(good));
  assert.equal(run([dir, 'write', '--file', path.join(dir, 'new.json')], 'yes\n').status, 1); // a piped yes is not a typed one
  assert.equal(run([dir, 'write', '--yes'], JSON.stringify(good)).status, 0);
  assert.deepEqual(readShape(dir).shape, good);
  assert.match(run([dir]).stdout, /Pocket App[\s\S]*"name"/);
});
test('one wrong value refuses the whole write and is named', () => {
  const dir = project();
  for (const [bad, said] of [[{ name: 'ok', colour: 1 }, /colour/], [{ name: 'ok', panels: { needs: false } }, /Needs you/], [{ rooms: 'x' }, /rooms/], [{ name: 'n'.repeat(61) }, /60/]]) {
    const r = run([dir, 'write', '--yes'], JSON.stringify(bad));
    assert.equal(r.status, 1); assert.match(r.stdout, said);
  }
  assert.equal(run([dir, 'write', '--yes'], 'not json').status, 1);
  assert.ok(!fs.existsSync(layout(dir)));
});
test('undo takes writes back, down to no file at all; history holds 20', () => {
  const dir = project();
  run([dir, 'write', '--yes'], '{"name":"one"}'); run([dir, 'write', '--yes'], '{"name":"two"}');
  const look = run([dir, 'undo']);
  assert.equal(look.status, 1); assert.match(look.stdout, /one/); assert.equal(readShape(dir).shape.name, 'two');
  assert.equal(run([dir, 'undo', '--yes']).status, 0); assert.equal(readShape(dir).shape.name, 'one');
  assert.equal(run([dir, 'undo', '--yes']).status, 0); assert.ok(!fs.existsSync(layout(dir)));
  assert.match(run([dir, 'undo', '--yes']).stdout, /nothing to take back/i);
  for (let i = 0; i < 22; i++) run([dir, 'write', '--yes'], `{"name":"n${i}"}`);
  assert.equal(JSON.parse(fs.readFileSync(path.join(dir, '.office', 'layout-history.json'), 'utf8')).length, 20);
});
test('an unknown word changes nothing and exits 2; a broken file is said', () => {
  const dir = project({ '.office/layout.json': '{nope' });
  assert.equal(run([dir, 'erase']).status, 2);
  assert.equal(run([dir, 'write', '--force'], '{}').status, 2);
  assert.equal(fs.readFileSync(layout(dir), 'utf8'), '{nope');
  assert.match(run([dir]).stdout, /ignored|none of it/);
});
test('the skill wrapper runs the same command', () => {
  const w = fileURLToPath(new URL('../skill/office/shape.mjs', import.meta.url));
  const r = spawnSync(process.execPath, [w, project()], { input: '', encoding: 'utf8' });
  assert.equal(r.status, 0); assert.match(r.stdout, /usual layout/);
});

test('try shows each figure as it would be, and says when a step\'s file is not there', () => {
  const dir = project({ 'guests.md': '- Ann paid\n- Bo unpaid\n' });
  const r = run([dir, 'try'], JSON.stringify({ steps: [{ name: 'Paid', file: 'guests.md', mark: 'paid' }, { name: 'Gone', file: 'nope.csv' }] }));
  assert.equal(r.status, 0, r.stdout);
  assert.match(r.stdout, /Paid: counted from guests\.md, lines with "paid" \(now 1\)/);
  assert.match(r.stdout, /Gone: counted from nope\.csv \(no figure: nope\.csv is not there\)/);
});
test('a refusal does not say anything is left out, and names the missing key', () => {
  const dir = project();
  const r = run([dir, 'write', '--yes'], JSON.stringify({ groups: Array.from({ length: 7 }, (_, i) => ({ name: 'g' + i })), jobs: [{ txt: 'x' }, { text: 'y', group: 'no' }] }));
  assert.equal(r.status, 1);
  assert.match(r.stdout, /Nothing was written/);
  assert.doesNotMatch(r.stdout, /left out|shows under/);
  assert.match(r.stdout, /Job 1 needs "text"/);
});
test('--help says how it is used', () => {
  const r = run(['--help']);
  assert.equal(r.status, 0); assert.match(r.stdout, /try/);
});
