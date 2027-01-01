// Like words: a small list in the project's own office folder, filled by the owner's agent. No model is called.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { smallBusiness, clientList } from './companies.mjs';
import { collect } from '../src/search/collect.mjs';
import { buildIndex, search } from '../src/search/find.mjs';
import { likeWords } from '../src/search/like.mjs';

const bin = fileURLToPath(new URL('../skill/office/like.mjs', import.meta.url));
const make = () => { const p = smallBusiness(); clientList(p); return p; };
const add = (p, text) => spawnSync(process.execPath, [bin, p.project], { input: text, encoding: 'utf8' });
const ask = (p, q) => search(buildIndex(collect({ project: p.project, home: p.home }), likeWords(p.project)), q);

test('a word the records do not use finds the record through its like word', () => {
  const p = make();
  assert.equal(ask(p, 'signage').total, 0);
  assert.equal(add(p, 'sign, signage\nphotos, pictures\n').status, 0);
  assert.ok(ask(p, 'signage').total > 0);
  assert.ok(ask(p, 'pictures of the ferns').total > 0);
});
test('adding joins groups that share a word, and keeps what is there', () => {
  const p = make();
  add(p, 'sign, signage'); add(p, 'signage, signboard'); add(p, 'tax, VAT');
  assert.deepEqual(likeWords(p.project).map((g) => [...g].sort()), [['sign', 'signage', 'signboard'], ['tax', 'vat']]);
});
test('what is not plain words is refused and nothing is written', () => {
  const p = make();
  for (const bad of ['one', 'a, <b>', '', 'x, ' + 'y'.repeat(40)]) assert.notEqual(add(p, bad).status, 0, bad);
  assert.equal(fs.existsSync(path.join(p.project, '.office/like-words.json')), false);
});
test('a broken or foreign list is passed over', () => {
  const p = make();
  fs.mkdirSync(path.join(p.project, '.office'), { recursive: true });
  for (const t of ['{', '{"a":1}', '[1,["x",2,null],"y"]']) { fs.writeFileSync(path.join(p.project, '.office/like-words.json'), t); assert.doesNotThrow(() => ask(p, 'sign'), t); }
});
test('near records need a shared word that matters', () => {
  const p = make();
  for (const q of ['when is the shed due for a service', 'what did we do last week with the compost']) assert.deepEqual(ask(p, q).near, [], q);
});
test('the skill says to add like words when a record is written', () => {
  assert.match(fs.readFileSync(new URL('../skill/office/SKILL.md', import.meta.url), 'utf8'), /like\.mjs" "<project>"/);
});
