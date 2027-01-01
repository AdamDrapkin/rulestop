// An agent whose room nobody has said is asked about once, never put somewhere in silence.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { welcome } from '../src/onboarding.mjs';
import { change, settings } from '../src/store.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, put, mainLog } from './make.mjs';

const agent = (p, name, does) => put(path.join(p.project, '.claude/agents', `${name}.md`), `---\nname: ${name}\ndescription: ${does}\n---\nx\n`);
const done = (p, seen = []) => change(p.project, { onboard: { step: 'done', read: true }, roomsSeen: seen });
const page = (p) => snapshot({ project: p.project, home: p.home }).slab;
const cli = (p, ...args) => execFileSync(process.execPath, [fileURLToPath(new URL('../bin/newcomers.mjs', import.meta.url)), p.project, ...args], { env: { ...process.env, HOME: p.home }, encoding: 'utf8' });
const room = (p, who) => snapshot({ project: p.project, home: p.home }).facts.people.find((x) => x.key === who)?.room;

test('a new agent is named with its room and why; one the file says nothing about is called a guess', () => {
  const p = makeProject(0); mainLog(p); done(p, []);
  agent(p, 'quill', 'Writes the docs'); agent(p, 'zed', 'Does things');
  const s = page(p);
  assert.match(s, /New here/);
  assert.match(s, /quill[^<]*Writing/); assert.match(s, /zed[^<]*Nothing in its file says which room/);
});

test('before the welcome is finished nothing is asked', () => {
  const p = makeProject(1); mainLog(p);
  assert.doesNotMatch(page(p), /New here/);
});

test('keep or a room answers it for good, and the room is honoured', () => {
  const p = makeProject(0); mainLog(p); done(p);
  agent(p, 'quill', 'Writes the docs'); agent(p, 'zed', 'Does things');
  assert.match(cli(p), /quill/);
  cli(p, 'quill', 'keep'); cli(p, 'zed', 'Money');
  assert.doesNotMatch(page(p), /New here/);
  assert.equal(room(p, 'quill'), 'writing'); assert.equal(room(p, 'zed'), 'money');
  assert.doesNotMatch(cli(p), /quill|zed/);
});

test('a room that does not exist and a name nobody has change nothing', () => {
  const p = makeProject(0); mainLog(p); done(p); agent(p, 'zed', 'Does things');
  const before = JSON.stringify(settings(p.project));
  assert.throws(() => cli(p, 'zed', 'Kitchen')); assert.throws(() => cli(p, 'nobody', 'keep'));
  assert.equal(JSON.stringify(settings(p.project)), before);
});

test('with rooms of their own, the answer is one of those', () => {
  const p = makeProject(0); mainLog(p); done(p); agent(p, 'zed', 'Does things');
  put(path.join(p.project, '.office/layout.json'), JSON.stringify({ rooms: ['Workshop', 'Van', 'Office'] }));
  assert.match(page(p), /zed[^<]*Office/);
  cli(p, 'zed', 'Van');
  const s = snapshot({ project: p.project, home: p.home });
  assert.equal(s.floor.svg.includes('Van'), true);
  assert.doesNotMatch(s.slab, /New here/);
});

test('one of our own role files, unchanged, is not asked about', () => {
  const p = makeProject(0); mainLog(p); done(p);
  put(path.join(p.project, '.claude/agents/checker.md'), fs.readFileSync(new URL('../../roles/checker.md', import.meta.url), 'utf8'));
  assert.doesNotMatch(page(p), /New here/);
});

test('opening the office from the welcome counts as the answer for those shown', async () => {
  const p = makeProject(2); mainLog(p); sayYes(p.project); change(p.project, { onboard: { step: 'team', read: true } });
  const w = welcome({ project: p.project, home: p.home, look: () => snapshot({ project: p.project, home: p.home }), past: () => {} });
  w.act({ a: 'open' });
  w.act({ a: 'done' });
  assert.deepEqual([...settings(p.project).roomsSeen].sort(), ['helper-1', 'helper-2']);
  assert.doesNotMatch(page(p), /New here/);
});
