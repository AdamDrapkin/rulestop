// Other ways to the harm of some mended faults, tried again.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { read } from '../src/store.mjs';

const noModes = process.platform === 'win32';
for (const [old, got] of [[0o600, 0o600], [0o640, 0o640], [0o644, 0o644], [0o400, 0o400], [0o666, 0o644]]) {
  test(`the copy kept of a broken file of mode ${old.toString(8)} is no more open than it`, { skip: noModes }, () => {
    const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'attack-mode-')), 'settings.json');
    fs.writeFileSync(f, '{broken'); fs.chmodSync(f, old);
    assert.deepEqual(read(f), {});
    assert.equal(fs.statSync(f + '.broken').mode & 0o777 & ~got, 0);
    assert.equal(fs.readFileSync(f + '.broken', 'utf8'), '{broken');
  });
}
test('a file that reads, or is not there, leaves no copy', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'attack-mode-')), f = path.join(dir, 'a.json');
  assert.deepEqual(read(f), {});
  fs.writeFileSync(f, '{"a":1}'); assert.deepEqual(read(f), { a: 1 });
  assert.deepEqual(fs.readdirSync(dir), ['a.json']);
});
