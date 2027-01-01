// What six made-up businesses met while setting up their offices through the welcome.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { welcome } from '../src/onboarding.mjs';
import { snapshot } from '../src/model.mjs';
import { brandOf } from '../src/brand.mjs';
import { law, plumber, onlineShop, enormous } from './kinds-offices.mjs';

const open = (p) => { const w = welcome({ project: p.project, home: p.home, look: () => snapshot({ project: p.project, home: p.home }), past: () => {} }); w.act({ a: 'next' }); return w; };
const yes = (p) => { const w = open(p); w.act({ a: 'yes' }); return w; };
const team = (p) => { const w = yes(p); w.act({ a: 'work' }); w.act({ a: 'see', cards: [] }); return w; };

test('the name box can be filled from the project folder, so nobody types it', () => {
  const p = plumber(); yes(p);
  assert.equal(brandOf(p.project).folder, 'Rosa Plumbing');
  assert.equal(brandOf(p.project).name, ''); // offered, not saved: the bar still says Office
});

test('the team step seats agents in the rooms the business file names', () => {
  const p = law(), v = team(p).view();
  assert.deepEqual(v.rooms.map((r) => r.name), ['Partners', 'Intake', 'Research', 'Drafting', 'Review', 'Accounts', 'Records']);
  const room = (name) => v.rooms.find((r) => r.id === v.agents.find((a) => a.name === name).room).name;
  assert.equal(room('drafter'), 'Drafting'); assert.equal(room('intake'), 'Intake'); assert.equal(room('bursar'), 'Accounts');
});

test('a room past the ninth can be chosen on the team step, and the office follows', () => {
  const p = enormous(20), w = team(p), v = w.view(), tenth = v.rooms[9];
  w.act({ a: 'move', agent: v.agents[0].id, room: tenth.id });
  assert.equal(w.view().agents[0].room, tenth.id);
  assert.match(w.view().note.text, new RegExp(`now sits in ${tenth.name}\\.`));
});

test('a room shared by very many is told in a short line', () => {
  const script = fs.readFileSync(new URL('../src/welcome-script.js', import.meta.url), 'utf8');
  const short = new Function(`return ${script.match(/function short\(.*\}\n/)[0]}`)();
  assert.equal(short(['a', 'b', 'c']), 'a, b, c');
  assert.equal(short(Array.from({ length: 40 }, (_, i) => 'n' + i)), 'n0, n1, n2, n3, n4, n5, n6, n7 and 32 more');
});

test('a strip with nothing in it says what will fill it', () => {
  const p = onlineShop();
  const html = JSON.stringify(snapshot({ project: p.project, home: p.home }));
  assert.match(html, /agent jobs finished yet today/);
  assert.match(html, /An agent’s job shows here once it ends\./);
});
