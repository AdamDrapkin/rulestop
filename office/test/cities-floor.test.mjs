// The moving picture of a floor being added: the made-up office behind it, the file itself, and (with
// OFFICE_PLAYWRIGHT) that the office's own page really adds the floor while it is recorded.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { temp } from './make.mjs';
import { world, record, PEOPLE, NAME, GIF } from '../cities/cities-floor.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;

test('the office behind the picture is made up, says so, and fills two floors', () => {
  const w = world();
  assert.match(NAME, /^Simulated\b/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(w.project, '.office/business.json'), 'utf8')).name, NAME);
  assert.equal(fs.readdirSync(path.join(w.project, '.claude/agents')).length, PEOPLE);
  assert.equal((PEOPLE + 1) % 16, 0, 'with the main session every floor is full, so one more hire adds a floor');
});

test('the picture is a short moving GIF under 2 MB', () => {
  const b = fs.readFileSync(GIF);
  assert.equal(b.toString('latin1', 0, 6), 'GIF89a');
  assert.ok(b.length < 2e6, `${b.length} bytes`);
  let cs = 0, frames = 0; // every frame has a graphic control block with its delay
  for (let i = b.indexOf('\x21\xf9\x04', 0, 'latin1'); i >= 0; i = b.indexOf('\x21\xf9\x04', i + 8, 'latin1')) { cs += b.readUInt16LE(i + 4); frames++; }
  assert.ok(frames > 15, `${frames} frames`);
  assert.ok(cs >= 200 && cs <= 800, `${cs / 100} seconds`);
});

test('the page itself adds the floor, and it arrives from above', { skip: !lib, timeout: 180e3 }, async () => {
  const out = path.join(temp('cf-'), 'floor.gif'), got = await record({ lib, out });
  assert.deepEqual([got.before, got.after], [2, 3]);
  assert.deepEqual(got.grew, [3]);
  assert.ok(got.drop[0] < got.drop.at(-1) - 40, `the new floor came down: ${got.drop[0]} to ${got.drop.at(-1)}`);
  assert.deepEqual(got.errors, []);
  assert.ok(fs.statSync(out).size < 2e6);
});
