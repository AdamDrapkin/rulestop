// The floor seats by role. Every agent here is made up.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';

const BUILDERS = ['site', 'forms', 'menus', 'emails', 'maps', 'photos', 'prices'];
const OTHERS = ['planner', 'checker', 'writer', 'money', 'research', 'design', 'auditor'];
function office(works) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'team-')), project = path.join(home, 'p'), dir = path.join(project, '.claude', 'agents');
  fs.mkdirSync(dir, { recursive: true });
  for (const a of [...BUILDERS, ...OTHERS]) fs.writeFileSync(path.join(dir, a + '.md'), `---\nname: ${a}\ndescription: Builds the ${a}\n---\nText.\n`);
  const rows = [...BUILDERS, ...OTHERS].map((a) => `| ${a} | Builds the ${a} | | all | | ${works && BUILDERS.includes(a) ? 'builder' : ''} | planner |`);
  fs.writeFileSync(path.join(project, 'TEAM.md'), '| Name | What it does | Model | Tools | Reads first | Works as | Reports to |\n|---|---|---|---|---|---|---|\n' + rows.join('\n') + '\n');
  fs.mkdirSync(path.join(project, '.office'));
  fs.writeFileSync(path.join(project, '.office', 'business.json'), '{"seats": 40}');
  const s = snapshot({ project, home, everyoneIn: true });
  fs.rmSync(home, { recursive: true, force: true });
  return s;
}
const of = (s, who) => s.facts.rooms.filter((r) => r.members.some((m) => who.includes(m)));

test('seven builders are one office, or seven', () => {
  const one = office(true), seven = office(false);
  assert.equal(of(one, BUILDERS).length, 1);
  assert.equal(of(seven, BUILDERS).length, 7);
  assert.equal(one.facts.rooms.length, 9); // the builders, seven others and the main session
  assert.equal(seven.facts.rooms.length, 15);
  for (const s of [one, seven]) for (const r of s.facts.rooms) assert.ok(s.floor.svg.includes(`data-plate="${r.id}"`), r.id);
});

test('the card says the specialty and whom it reports to', () => {
  const card = office(true).cards['p:forms'];
  assert.match(card, /<dt>Specialty<\/dt><dd>forms<\/dd>/);
  assert.match(card, /<dt>Reports to<\/dt><dd>planner<\/dd>/);
  assert.match(card, /<dt>Room<\/dt><dd>Builder<\/dd>/);
});
