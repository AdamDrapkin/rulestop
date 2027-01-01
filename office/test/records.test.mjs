// The person's own records: parts on disk, never a figure nobody entered, and a bad file never stops the office.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { list, addPart, addEntry } from '../src/records.mjs';
import { makeProject, put } from './make.mjs';

const dirOf = (p) => path.join(p.project, '.office', 'records');

test('a part has a name, a kind and entries, kept as a plain file; nothing is made up', () => {
  const p = makeProject(0);
  assert.deepEqual(list(p.project), { parts: [], wrong: [] });
  assert.ok(!fs.existsSync(path.join(p.project, '.office')), 'reading made a folder');
  addPart(p.project, 'Money owed', 'figure'); addPart(p.project, 'Jobs', 'states');
  let [a, b] = list(p.project).parts;
  assert.deepEqual([a.name, a.kind, a.entries, a.figure], ['Money owed', 'figure', [], null]);
  assert.deepEqual([b.name, b.figure], ['Jobs', null]);
  addEntry(p.project, a.id, { text: '$1,250 from two jobs' });
  addEntry(p.project, b.id, { text: 'Miller sink' });
  [a, b] = list(p.project).parts;
  assert.equal(a.figure, '$1,250'); assert.equal(a.entries[0].note, undefined); assert.equal(a.entries[0].text, 'from two jobs');
  assert.equal(b.figure, '1', 'open entries are counted');
  assert.match(fs.readFileSync(path.join(dirOf(p), a.id + '.json'), 'utf8'), /"name": "Money owed"/);
  assert.throws(() => addEntry(p.project, a.id, { text: 'lots' }), /number/);
  assert.throws(() => addPart(p.project, 'jobs', 'list'), /already/);
  assert.throws(() => addPart(p.project, 'Odd', 'chart'));
  assert.throws(() => addEntry(p.project, b.id, { text: '  ' }));
  assert.throws(() => addEntry(p.project, b.id, { text: 'x', state: 'maybe' }));
  assert.throws(() => addEntry(p.project, '../settings', { text: 'x' }));
});

test('dates come up in order, and a date that is none is refused', () => {
  const p = makeProject(0);
  const id = addPart(p.project, 'Coming up', 'dates').id;
  addEntry(p.project, id, { text: 'later', date: '2027-03-02' }); addEntry(p.project, id, { text: 'sooner', date: '2027-01-05' });
  assert.deepEqual(list(p.project).parts[0].entries.map((e) => e.text), ['sooner', 'later']);
  for (const date of ['2027-02-30', 'Friday', '']) assert.throws(() => addEntry(p.project, id, { text: 'x', date }), /date/);
});

test('broken, huge, empty and foreign files are said on their cards and left as they were', () => {
  const p = makeProject(0);
  addPart(p.project, 'Good', 'list');
  const d = dirOf(p), big = 'x'.repeat(300 << 10);
  put(path.join(d, 'broken.json'), '{"name":'); put(path.join(d, 'empty.json'), ''); put(path.join(d, 'huge.json'), big);
  put(path.join(d, 'shape.json'), '[1,2]'); put(path.join(d, 'notes.txt'), 'hello');
  put(path.join(d, 'half.json'), JSON.stringify({ name: 'Half', kind: 'figure', entries: [{ id: 'a', value: 'many' }, 7, { id: 'b', value: '4' }] }));
  if (process.platform !== 'win32') { put(path.join(p.root, 'out.json'), '{"name":"Out","kind":"list","entries":[]}'); fs.symlinkSync(path.join(p.root, 'out.json'), path.join(d, 'link.json')); }
  fs.mkdirSync(path.join(d, 'folder.json'));
  const got = list(p.project), by = Object.fromEntries(got.parts.map((x) => [x.id, x]));
  assert.equal(by.good.wrong, undefined);
  for (const n of ['broken', 'empty', 'huge', 'shape', 'folder', ...(by.link ? ['link'] : [])]) { assert.ok(by[n].wrong, n); assert.equal(by[n].figure, null, n); assert.throws(() => addEntry(p.project, n, { text: 'x' }), undefined, n); }
  assert.equal(by.half.figure, '4'); assert.match(by.half.wrong, /left out/);
  assert.match(got.wrong.join(' '), /notes\.txt/);
  assert.equal(fs.readFileSync(path.join(d, 'huge.json'), 'utf8'), big);
});

test('a records folder that is a link is neither read nor written', { skip: process.platform === 'win32' }, () => {
  const p = makeProject(0), away = path.join(p.root, 'away');
  fs.mkdirSync(away); fs.mkdirSync(path.join(p.project, '.office')); fs.symlinkSync(away, dirOf(p));
  assert.equal(list(p.project).parts.length, 0); assert.match(list(p.project).wrong[0], /link/);
  assert.throws(() => addPart(p.project, 'x', 'list')); assert.deepEqual(fs.readdirSync(away), []);
});
