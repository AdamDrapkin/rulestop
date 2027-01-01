// Agents of other tools: made-up files in each tool's documented form, in a made-up project and home folder.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { findOthers } from '../src/others.mjs';
import { business } from '../src/business.mjs';
import { makeProject, put, SECRET } from './make.mjs';
const md = (name, description) => `---\n${name ? `name: ${name}\n` : ''}${description ? `description: ${description}\n` : ''}tools: ${SECRET}\n---\n${SECRET}\n`;
const toml = `name = "reviewer" # who\ndeveloper_instructions = """\nname = "not-this"\n[not.a.table]\n"""\ndescription = 'Reviews the code'\nmodel = "${SECRET}"\n`;
const got = (p) => findOthers(p.project, p.home);
const rows = (p) => got(p).agents.map((a) => [a.tool, a.name, a.description, a.from]);

test('each tool: its own folders, its own form, name and description only', () => {
  const p = makeProject(0), at = (root, f, t) => put(path.join(root, f), t);
  at(p.project, '.codex/agents/reviewer.toml', toml);
  at(p.home, '.codex/agents/docs.toml', `name = "docs \\"writer\\""\ndescription = """\nWrites the\ndocs"""\ndeveloper_instructions = "${SECRET}"\n`);
  at(p.project, '.cursor/agents/verifier.md', md('', 'Checks work'));
  at(p.home, '.gemini/agents/auditor.md', md('auditor', 'Audits security'));
  at(p.project, '.github/agents/planner.agent.md', md('', 'Plans the work'));
  at(p.home, '.copilot/agents/builder.md', md('Builder', 'Builds features'));
  at(p.project, '.opencode/agents/team/explainer.md', md('', 'Explains code'));
  at(p.home, '.config/opencode/agents/helper.md', md('', ''));
  assert.deepEqual(rows(p), [
    ['codex', 'reviewer', 'Reviews the code', 'project'], ['codex', 'docs "writer"', 'Writes the docs', 'home'],
    ['cursor', 'verifier', 'Checks work', 'project'], ['gemini', 'auditor', 'Audits security', 'home'],
    ['copilot', 'planner', 'Plans the work', 'project'], ['copilot', 'Builder', 'Builds features', 'home'],
    ['opencode', 'team/explainer', 'Explains code', 'project'], ['opencode', 'helper', '', 'home']]);
  assert.deepEqual(got(p).broken, []);
  assert.ok(!JSON.stringify(got(p)).includes(SECRET));
});
test('a wrong file is named and the rest still works; other folders are not looked in', () => {
  const p = makeProject(0);
  put(path.join(p.project, '.codex/agents/bad.toml'), 'name = "x"\n[agents]\ndescription = "too late"\n');
  put(path.join(p.project, '.gemini/agents/bare.md'), 'no header\n');
  put(path.join(p.project, '.github/agents/mute.agent.md'), md('mute', ''));
  put(path.join(p.project, '.cursor/agents/ok.md'), md('ok', 'Fine'));
  put(path.join(p.project, '.cursor/agents/deep/under.md'), md('under', 'Not documented'));
  put(path.join(p.project, '.cursor/agents/notes.txt'), SECRET);
  put(path.join(p.project, '.agents/x.md'), md('x', 'Nobody'));
  assert.deepEqual(rows(p).map((r) => r[1]), ['ok']);
  assert.deepEqual(got(p).broken.map((b) => [b.tool, b.file, b.why]), [
    ['codex', 'this project: bad.toml', 'no description'], ['gemini', 'this project: bare.md', 'no header at the top'], ['copilot', 'this project: mute.agent.md', 'no description']]);
});
test('a link that leads out is not followed, for a file or for the folder', () => {
  const p = makeProject(0), out = path.join(p.root, 'out');
  put(path.join(out, 'a.md'), md('leak', 'Outside'));
  fs.mkdirSync(path.join(p.project, '.cursor/agents'), { recursive: true });
  fs.symlinkSync(path.join(out, 'a.md'), path.join(p.project, '.cursor/agents/a.md'));
  fs.mkdirSync(path.join(p.project, '.gemini')); fs.symlinkSync(out, path.join(p.project, '.gemini/agents'));
  assert.deepEqual(rows(p), []);
  assert.deepEqual(got(p).broken.map((b) => [b.tool, b.why]), [['cursor', 'a link that leads out of the agent folder'], ['gemini', 'the agent folder is a link to somewhere else']]);
});

const biz = (p, j) => put(path.join(p.project, '.office/business.json'), JSON.stringify(j));
test('others written by the person: name, what, where, room; wrong ones named; at most 40', () => {
  const p = makeProject(0);
  biz(p, { rooms: [{ name: 'Phones', words: ['call'] }, { name: 'Rest' }], others: [
    { name: 'Night line', what: 'Answers calls', where: 'our phone provider' },
    { name: 'Desk bot', what: 'Sorts tickets', where: 'the help desk', room: 'phones' },
    { name: 'No place', what: 'Something' }, { name: 'Lost', what: 'Sends mail', where: 'x', room: 'Attic' }, 'junk'] });
  const b = business(p.project, []);
  assert.deepEqual(b.others.map((o) => [o.name, o.where, o.room]), [['Night line', 'our phone provider', null], ['Desk bot', 'the help desk', 'lead'], ['Lost', 'x', null]]);
  assert.deepEqual(b.wrong, ['"No place" in "others" needs "where": where it runs, in quotes.', 'There is no room called "Attic", so "Lost" is seated by what it does.', 'Entry 5 in "others" has no name, so it is left out.']);
  biz(p, { others: Array.from({ length: 41 }, (_, i) => ({ name: 'n' + i, what: 'w', where: 'z' })) });
  const c = business(p.project, []);
  assert.equal(c.others.length, 40); assert.deepEqual(c.wrong, ['"others" can hold at most 40; the rest are left out.']);
  biz(p, { others: {} }); assert.deepEqual(business(p.project, []).wrong, ['"others" has to be a list.']);
});
