// Audit: a card the person made private stays private when the office writes it again.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { addPart, addEntry, changeEntry, takeOut, dropPart, restorePart, list } from '../src/records.mjs';
import { write, change } from '../src/store.mjs';

const noModes = process.platform === 'win32';
test('a rewritten card keeps the mode the person gave it', { skip: noModes }, (t) => {
  const project = fs.mkdtempSync(path.join(os.tmpdir(), 'audit-disk-'));
  t.after(() => fs.rmSync(project, { recursive: true, force: true }));
  const { id } = addPart(project, 'Owed', 'list');
  const file = path.join(project, '.office', 'records', id + '.json');
  fs.chmodSync(file, 0o600);
  addEntry(project, id, { text: 'made-up line' });
  assert.equal(fs.statSync(file).mode & 0o777, 0o600);
});

const posix = { skip: noModes };
const mode = (f) => fs.statSync(f).mode & 0o777;
const folder = () => fs.mkdtempSync(path.join(os.tmpdir(), 'audit-mode-'));
// old: the mode the file has (none: it is not there); asked: what the writer asks for; got: what it may at most be
for (const [old, asked, got] of [[0o600, 0o644, 0o600], [0o644, 0o600, 0o600], [0o666, 0o600, 0o600], [0o640, 0o644, 0o640], [0o644, 0o644, 0o644], [0o400, 0o600, 0o400], [0o604, 0o640, 0o600]]) {
  test(`a ${old.toString(8)} file written as ${asked.toString(8)} becomes ${got.toString(8)}`, posix, () => {
    const f = path.join(folder(), 'a'); fs.writeFileSync(f, 'old'); fs.chmodSync(f, old);
    write(f, 'new', asked);
    assert.equal(mode(f), got); assert.equal(fs.readFileSync(f, 'utf8'), 'new');
  });
}
test('a new file gets no more than asked, and leaves nothing beside it', () => {
  const dir = folder(), f = path.join(dir, 'a');
  write(f, 'x', 0o600);
  assert.equal(fs.readFileSync(f, 'utf8'), 'x'); assert.deepEqual(fs.readdirSync(dir), ['a']);
  if (process.platform !== 'win32') assert.equal(mode(f) & 0o077, 0);
});
test('a link standing in the way is replaced, and what it leads to keeps its text and mode', posix, () => {
  const dir = folder(), victim = path.join(dir, 'victim'), f = path.join(dir, 'a');
  fs.writeFileSync(victim, 'mine'); fs.chmodSync(victim, 0o400); fs.symlinkSync(victim, f);
  write(f, 'new', 0o600);
  assert.equal(fs.lstatSync(f).isSymbolicLink(), false); assert.equal(fs.readFileSync(victim, 'utf8'), 'mine'); assert.equal(mode(victim), 0o400);
});
test('settings narrowed by the person stay narrowed, and are still changed', posix, () => {
  const p = folder(); change(p, { name: 'a' }); const f = path.join(p, '.office/settings.json');
  fs.chmodSync(f, 0o600); change(p, { name: 'b' });
  assert.equal(mode(f), 0o600); assert.equal(JSON.parse(fs.readFileSync(f, 'utf8')).name, 'b');
});
test('a card narrowed by the person stays so through every edit, taken out and put back', posix, () => {
  const p = folder(), { id } = addPart(p, 'Owed', 'list'), f = path.join(p, '.office/records', id + '.json');
  fs.chmodSync(f, 0o600);
  addEntry(p, id, { text: 'one' }); const e = list(p).parts[0].entries[0].id;
  changeEntry(p, id, e, { text: 'two' }); takeOut(p, id, e); assert.equal(mode(f), 0o600);
  dropPart(p, id); restorePart(p, id); assert.equal(mode(f), 0o600);
});
