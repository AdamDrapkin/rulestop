import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { findAgents, writeFound } from '../src/finder.mjs';
import { makeProject, put, SECRET } from './make.mjs';
for (const n of [0, 1, 40]) test(`finds ${n} agents, names and descriptions only`, () => {
  const p = makeProject(n), out = path.join(p.root, 'found.json');
  writeFound(out, findAgents(p.project, p.home));
  const text = fs.readFileSync(out, 'utf8'), j = JSON.parse(text);
  assert.equal(j.agents.length, n);
  for (const a of j.agents) assert.deepEqual(Object.keys(a).sort(), ['description', 'from', 'id', 'name']);
  assert.ok(!text.includes(SECRET));
});
test('broken files are listed, never fatal; home agents are read; two with one name both stay, the project first', () => {
  const p = makeProject(1), d = path.join(p.project, '.claude/agents');
  put(path.join(d, 'nohead.md'), `no header ${SECRET}`);
  put(path.join(d, 'open.md'), `---\nname: open\n${SECRET}`);
  put(path.join(d, 'noname.md'), `---\ndescription: x\n---\n`);
  fs.mkdirSync(path.join(d, 'folder.md'));
  put(path.join(p.home, '.claude/agents/sub/mine.md'), '---\nname: mine\ndescription: >\n  Plans the\n  week\n---\n');
  put(path.join(p.home, '.claude/agents/helper-1.md'), '---\nname: helper-1\ndescription: from home\n---\n');
  const r = findAgents(p.project, p.home);
  assert.deepEqual(r.agents.map((a) => a.name).sort(), ['helper-1', 'helper-1', 'mine']);
  assert.equal(r.agents.find((a) => a.name === 'mine').description, 'Plans the week');
  assert.deepEqual(r.agents.filter((a) => a.name === 'helper-1').map((a) => [a.id, a.from]), [['helper-1', 'project'], ['helper-1~2', 'home']]);
  assert.equal(r.broken.length, 4);
  assert.ok(!JSON.stringify(r).includes(SECRET));
});
