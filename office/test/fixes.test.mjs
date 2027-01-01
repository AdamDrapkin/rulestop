import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path';
import { findAgents } from '../src/finder.mjs';
import { makeProject, put } from './make.mjs';
test('agents come in number order', () => {
  const p = makeProject(0); for (const n of ['fix-17', 'fix', 'fix-2']) put(path.join(p.project, '.claude/agents', n + '.md'), `---\nname: ${n}\n---\n`);
  assert.deepEqual(findAgents(p.project, p.home).agents.map((a) => a.name), ['fix', 'fix-2', 'fix-17']);
});
