import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { makeProject } from './make.mjs';
import { business } from '../src/business.mjs';

const BIN = fileURLToPath(new URL('../bin/example.mjs', import.meta.url)), DIR = fileURLToPath(new URL('../examples/', import.meta.url));
const ALL = ['law-office', 'online-shop', 'plumbing', 'software-team'];
const run = (...a) => spawnSync(process.execPath, [BIN, ...a], { encoding: 'utf8' });

test('four examples, rooms and words only, each read with nothing wrong', () => {
  assert.deepEqual(fs.readdirSync(DIR).filter((f) => !/^company[\w-]*\.mjs$/.test(f)).sort(), ALL.map((n) => n + '.json'));
  for (const n of ALL) {
    assert.deepEqual(Object.keys(JSON.parse(fs.readFileSync(DIR + n + '.json', 'utf8'))), ['rooms'], n);
    const p = makeProject(1), r = run(p.project, n);
    assert.equal(r.status, 0, r.stderr);
    const b = business(p.project, []); assert.deepEqual(b.wrong, []); assert.ok(b.rooms.length >= 4 && b.rooms.slice(0, -1).filter((x) => !x.words.length).length <= 1);
  }
});
test('a file that is there is kept unless told to replace it; a link is never written through', () => {
  const p = makeProject(1), f = path.join(p.project, '.office/business.json');
  assert.equal(run(p.project, 'plumbing').status, 0); fs.writeFileSync(f, '{"name":"mine"}');
  const no = run(p.project, 'law-office'); assert.equal(no.status, 1); assert.match(no.stderr, /--replace/); assert.equal(fs.readFileSync(f, 'utf8'), '{"name":"mine"}');
  assert.equal(run(p.project, 'law-office', '--replace').status, 0); assert.notEqual(fs.readFileSync(f, 'utf8'), '{"name":"mine"}');
  const victim = path.join(p.root, 'victim'); fs.writeFileSync(victim, 'mine'); fs.unlinkSync(f); fs.symlinkSync(victim, f);
  assert.equal(run(p.project, 'plumbing').status, 1); assert.equal(run(p.project, 'plumbing', '--replace').status, 0); assert.equal(fs.readFileSync(victim, 'utf8'), 'mine');
  for (const a of [[p.project, '../package'], [p.project, 'nope'], ['/no/such/folder', 'plumbing']]) assert.equal(run(...a).status, 1);
});
