import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { makeProject, put, run, mainLog, session, DOES } from './make.mjs';
import { snapshot } from '../src/model.mjs';

const SET = fileURLToPath(new URL('../bin/set.mjs', import.meta.url));
const look = (p) => snapshot({ project: p.project, home: p.home });
const file = (p, v) => put(path.join(p.project, '.office/business.json'), typeof v === 'string' ? v : JSON.stringify(v));
const office = (n = 9) => { const p = makeProject(n, (i) => DOES[(i - 1) % 9]); mainLog(p); return p; };
const where = (d) => Object.fromEntries(d.facts.people.map((x) => [x.key, x.room]));
const same = (d) => [d.name, d.slab, d.strip, d.floor.svg.length, d.facts];

test('no file, or an empty one: as before', () => {
  const p = office(), none = look(p);
  assert.deepEqual(none.facts.rooms.map((r) => r.id), ['lead', 'planning', 'building', 'checking', 'writing', 'helping', 'design', 'money', 'audit']);
  assert.equal(none.name, 'proj'); assert.ok(!none.slab.includes('business'));
  file(p, {}); assert.deepEqual(same(look(p)), same(none));
});
test('name, rooms by words, an agent by name; the rest go to the last room', () => {
  const p = office();
  file(p, { name: 'Acme <Pipes>', rooms: [{ name: 'Office & desk' }, { name: 'Billing', words: ['invoice', 'budget'] }, { name: 'Quality', words: ['review', 'audit'] }, { name: 'Other' }], agents: { 'helper-2': 'billing' } });
  const d = look(p), w = where(d);
  assert.equal(d.name, 'Acme <Pipes>');
  assert.equal(w[':main'], 'lead'); assert.equal(w['helper-7'], 'planning'); assert.equal(w['helper-2'], 'planning'); assert.equal(w['helper-1'], 'building'); assert.equal(w['helper-8'], 'building'); assert.equal(w['helper-3'], 'checking');
  assert.match(d.floor.tags, /Office &amp; desk/); assert.ok(!d.floor.svg.includes('>Lead')); assert.match(d.cards['p:helper-2'], /Billing/);
});
test('a tenth room is a room like the others', () => {
  const p = office();
  file(p, { rooms: Array.from({ length: 12 }, (_, i) => ({ name: 'Room ' + (i + 1), words: ['zzz' + i] })), agents: Object.fromEntries(Array.from({ length: 8 }, (_, i) => ['helper-' + (i + 1), 'Room ' + (i + 5)])) });
  const d = look(p);
  assert.ok(!d.slab.includes('at most'), d.slab.slice(0, 300));
  assert.match(d.floor.tags, /Room 12 \d/); assert.ok(d.floor.svg.includes('data-plate="r12"'));
});
test('panels can be hidden and the most seated set; a working agent keeps its seat', () => {
  const p = office(); session(p); run(p, 'helper-9', { id: 'r1' });
  file(p, { panels: { running: false, silent: false, done: false }, seats: 2 });
  const d = look(p);
  assert.ok(!d.slab.includes('Running now') && !d.slab.includes('Silent') && !d.strip.includes('jobs'));
  assert.equal(d.facts.seated, 2); assert.ok(d.facts.people.some((x) => x.key === 'helper-9'));
  assert.match(d.slab, /at most 2/); assert.ok(!d.slab.includes('data-seat="all"'));
});
test('each wrong value is named in one plain sentence and the rest still works', () => {
  const p = office();
  file(p, { name: 'Good Name', colour: 1, rooms: [{ name: '' }, { name: 'Fine', words: 'no' }, { name: 'Fine' }], agents: { nobody: 'Fine', 'helper-1': 'Attic' }, panels: { running: 'no', weather: false }, seats: -1 });
  const d = look(p), t = d.slab.replace(/&quot;/g, '"');
  assert.equal(d.name, 'Good Name'); assert.ok(d.facts.people.length > 1); assert.match(t, /Running now/);
  for (const re of [/"colour"/, /room 1 has no name/i, /words of room &quot;Fine&quot;|words of room "Fine"/, /two rooms are called/i, /no agent is called "nobody"|no agent is called &quot;nobody&quot;/i, /no room called/i, /running/, /weather/, /seats/]) assert.match(t, re);
  for (const bad of ['{', '[1]', '"x"']) { file(p, bad); const e = look(p); assert.match(e.slab, /business\.json/); assert.equal(e.name, 'proj'); assert.ok(e.facts.people.length > 1); }
});
test('a business file that is a link is not followed', () => {
  const p = office(), other = path.join(p.root, 'other.json'); put(other, '{"name":"Elsewhere"}');
  fs.mkdirSync(path.join(p.project, '.office')); fs.symlinkSync(other, path.join(p.project, '.office/business.json'));
  assert.equal(look(p).name, 'proj');
});
test('set.mjs keeps working and does not write what the business file already says', () => {
  const p = office(), say = (...a) => spawnSync(process.execPath, [SET, p.project, ...a], { encoding: 'utf8', env: { ...process.env, HOME: p.home } });
  assert.equal(say('name', 'Mine').status, 0); assert.equal(look(p).name, 'Mine');
  file(p, { name: 'Theirs', rooms: [{ name: 'Desk' }, { name: 'Yard' }], agents: { 'helper-1': 'Desk' } });
  assert.equal(look(p).name, 'Theirs');
  for (const a of [['name', 'X'], ['room', 'helper-1', 'Yard']]) { const r = say(...a); assert.equal(r.status, 1); assert.match(r.stderr, /business\.json/); }
  assert.equal(say('room', 'helper-2', 'Desk').status, 0); assert.equal(where(look(p))['helper-2'], 'lead');
  assert.equal(say('seat', 'all').status, 0);
});
