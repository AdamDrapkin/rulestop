// Changing rooms by asking: what the person is shown before the yes is what will happen, and every agent can be found.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { makeProject } from './make.mjs';

const bin = (n) => fileURLToPath(new URL(`../bin/${n}.mjs`, import.meta.url));
const run = (p, n, args, input = '') => spawnSync(process.execPath, [bin(n), p.project, ...args], { input, encoding: 'utf8', env: { ...process.env, HOME: p.home } }).stdout;
const writer = () => makeProject(2, () => 'Writes our mails to customers');

test('a list with one room says that every other room goes', () => {
  const said = run(writer(), 'shape', ['try'], '{"rooms":["Mail desk"]}');
  assert.match(said, /Added room: Mail desk/);
  assert.match(said, /Removed room: Writing/);
  assert.match(said, /Removed room: Building/);
});

test('one name changed in the whole list is all that is said', () => {
  const said = run(writer(), 'shape', ['try'], JSON.stringify({ rooms: ['Lead', 'Planning', 'Kitchen', 'Checking', 'Writing', 'Research', 'Design', 'Money', 'Auditing'] }));
  assert.match(said, /Added room: Kitchen/);
  assert.match(said, /Removed room: Building/);
  assert.doesNotMatch(said, /Removed room: Writing/);
});

test('the layout shown names the rooms there are', () => {
  assert.match(run(writer(), 'shape', ['try'], '{}'), /Rooms: as usual \(Lead, Planning, Building, /);
});

test('who lists every agent with its room, also one already answered for', () => {
  const p = writer();
  run(p, 'newcomers', ['all', 'keep']);
  run(p, 'newcomers', ['helper-2', 'Money']);
  const said = run(p, 'newcomers', ['who']);
  assert.match(said, /^helper-1: Writing; its file says: “Writes our mails to customers”/m);
  assert.match(said, /^helper-2: Money; /m);
});

test('the skill says how to rename a room, move an agent, and what it cannot do', () => {
  const s = fs.readFileSync(new URL('../skill/office/SKILL.md', import.meta.url), 'utf8');
  assert.match(s, /newcomers\.mjs" "<project>" who/);
  assert.match(s, /`rooms` replaces the whole list/);
  assert.match(s, /rename a room/i);
  assert.match(s, /cannot ring a phone/);
  assert.match(s, /already nine rooms/);
});

const NINE = ['Lead', 'Planning', 'Building', 'Checking', 'Letters', 'Research', 'Design', 'Money', 'Auditing'];
test('renaming one room leaves everyone where they were, under the new name', () => {
  const p = makeProject(2, (i) => (i === 1 ? 'Writes our mails to customers' : 'Builds the features'));
  run(p, 'shape', ['write', '--yes'], JSON.stringify({ rooms: NINE }));
  const said = run(p, 'newcomers', ['who']);
  assert.match(said, /^helper-1: Letters; /m);
  assert.match(said, /^helper-2: Building; /m);
});
test('the floor puts them in the renamed room too', async () => {
  const p = makeProject(1, () => 'Writes our mails to customers');
  run(p, 'shape', ['write', '--yes'], JSON.stringify({ rooms: NINE }));
  const { business } = await import('../src/business.mjs');
  const { layoutOf, merge } = await import('../src/shape-page.mjs');
  const { ownRoom } = await import('../src/rooms.mjs');
  const rooms = merge(business(p.project, ['helper-1']), layoutOf(p.project).shape).rooms;
  assert.equal(rooms.find((r) => r.id === ownRoom('Writes our mails to customers', rooms)).name, 'Letters');
});
