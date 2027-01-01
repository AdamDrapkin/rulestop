// The person's agent adds a line: one documented command, the same checks, marked as added by it.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { addPart, list } from '../src/records.mjs';
import { makeProject } from './make.mjs';

const script = fileURLToPath(new URL('../skill/office/add.mjs', import.meta.url));
test('the agent adds through the same checks, and the line says it was the agent', () => {
  const p = makeProject(0); addPart(p.project, 'Jobs', 'states'); addPart(p.project, 'Coming up', 'dates');
  const run = (args, input) => spawnSync(process.execPath, [script, ...args], { input, encoding: 'utf8' });
  let r = run([p.project, 'coming UP'], '{"text":"the Miller job; $(rm -rf /)","date":"2027-01-08","by":"me"}');
  assert.equal(r.status, 0, r.stdout); assert.match(r.stdout, /Added to Coming up/);
  const e = list(p.project).parts[1].entries[0];
  assert.deepEqual([e.text, e.date, e.by], ['the Miller job; $(rm -rf /)', '2027-01-08', 'agent']);
  r = run([p.project, 'Coming up'], '{"text":"x","date":"Friday"}'); assert.equal(r.status, 1); assert.match(r.stdout, /Give the date/);
  r = run([p.project, 'Nope'], '{"text":"x"}'); assert.equal(r.status, 1); assert.match(r.stdout, /The cards are: Jobs, Coming up/);
  r = run([p.project], ''); assert.match(r.stdout, /Jobs \(A list with open and done\)/); assert.doesNotMatch(r.stdout, /Miller/, 'the list of cards holds no lines');
  r = run([p.project, 'Jobs'], 'not json'); assert.equal(r.status, 1);
  const skill = fs.readFileSync(new URL('../skill/office/SKILL.md', import.meta.url), 'utf8');
  assert.match(skill, /add\.mjs" "<project>"/); assert.match(skill, /never orders/);
});
