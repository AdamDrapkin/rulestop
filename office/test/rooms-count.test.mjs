import test from 'node:test'; import assert from 'node:assert';
import { snapshot } from '../src/model.mjs';
import { makeProject, mainLog } from './make.mjs';
test('a room with nobody at work still says how many people belong to it', () => {
  const p = makeProject(3); mainLog(p);
  const s = snapshot({ project: p.project, home: p.home });
  for (const r of s.facts.rooms) {
    const name = s.cards['r:' + r.id].match(/<h3>([^<]*)<\/h3>/)[1];
    assert.ok(s.floor.tags.includes(`</span>${name} ${r.members.length}</span>`), `${name} ${r.members.length}`);
  }
});
