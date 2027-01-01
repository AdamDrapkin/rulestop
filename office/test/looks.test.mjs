import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { execFileSync, spawnSync } from 'node:child_process';
import { LISTS, check, shuffle, saved, undo, set, whole } from '../src/looks.mjs';
import { HEADS, seated, standing } from '../src/people.mjs';
import { officeDir } from '../src/store.mjs';
import { snapshot } from '../src/model.mjs';
import { makeProject } from './make.mjs';
const lum = (h) => [1, 3, 5].reduce((s, i, k) => s + parseInt(h.slice(i, i + 2), 16) * [.3, .59, .11][k], 0);
test('deeper tones are on the list', () => assert.ok(LISTS.skin.filter((s) => lum(s) < 110).length >= 3));
test('every listed value draws, seated and standing', () => {
  const f = whole(HEADS.lead);
  for (const [k, vs] of Object.entries(LISTS)) for (const v of vs) {
    const L = { ...f, [k]: v }, a = seated(0, 0, L, { working: true, hands: [[1, 1], [2, 2]], n: 3 });
    assert.ok(!/undefined|NaN/.test(a.body + a.arms + standing(0, 0, L)), `${k}=${v}`);
  }
});
test('roll is saved, undo goes back step by step to the room look, and roll never takes the job into account', () => {
  const p = makeProject(1), d = officeDir(p.project);
  assert.equal(saved(d, 'a'), null);
  const one = shuffle(d, 'a'); assert.ok(check(one)); assert.deepEqual(saved(d, 'a'), one);
  const two = shuffle(d, 'a'); assert.notDeepEqual(two, one);
  assert.equal(undo(d, 'a'), true); assert.deepEqual(saved(d, 'a'), one);
  assert.equal(undo(d, 'a'), true); assert.equal(saved(d, 'a'), null);
  assert.equal(undo(d, 'a'), false);
  const skins = new Set(); for (let i = 0; i < 200; i++) skins.add(shuffle(d, 'b').skin);
  assert.equal(skins.size, LISTS.skin.length);
});
test('one look per room; a changed person keeps theirs, the others do not move', () => {
  const p = makeProject(3, () => 'Writes the docs'), svg = () => snapshot(p).floor.svg;
  const looksIn = (s) => new Set([...s.matchAll(/data-hair="([^"]+)" data-skin="([^"]+)"/g)].map((m) => m[1] + m[2]));
  const before = looksIn(svg()).size;
  set(officeDir(p.project), 'helper-2', HEADS.writing, [['style', 'spiky'], ['hair', '#3fa45b']]);
  assert.equal(looksIn(svg()).size, before + 1);
  undo(officeDir(p.project), 'helper-2');
  assert.equal(looksIn(svg()).size, before);
});
test('a saved look that carries markup is ignored', () => {
  const p = makeProject(1), d = officeDir(p.project);
  fs.writeFileSync(path.join(d, 'looks.json'), JSON.stringify({ 'helper-1': { form: { ...whole(HEADS.lead), skin: '"><script>' } } }));
  assert.equal(saved(d, 'helper-1'), null);
  assert.ok(!snapshot(p).floor.svg.includes('<script'));
});
test('the script refuses values not on the list, saves good ones, and undoes them', () => {
  const p = makeProject(1), bin = fileURLToPath(new URL('../bin/look.mjs', import.meta.url));
  const opts = { env: { ...process.env, HOME: p.home } };
  for (const bad of ['style=mohawk', 'skin=#00ff00', 'patch=yes', 'glasses=maybe', '__proto__=x']) assert.notEqual(spawnSync('node', [bin, p.project, 'helper-1', bad], opts).status, 0, bad);
  assert.notEqual(spawnSync('node', [bin, p.project, 'nobody', 'style=bun'], opts).status, 0);
  execFileSync('node', [bin, p.project, 'helper-1', 'style=bun', 'glasses=true'], opts);
  const form = saved(officeDir(p.project), 'helper-1');
  assert.equal(form.style, 'bun'); assert.equal(form.glasses, true);
  execFileSync('node', [bin, p.project, 'helper-1', 'undo'], opts);
  assert.equal(saved(officeDir(p.project), 'helper-1'), null);
});
