// The page about the office names the sound of a building going up, as docs/building-sounds.md has it.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';
import { PLACES } from '../src/sound.mjs';

const at = (p) => new URL(p, import.meta.url);

test('the office page names the building sound and where the file goes', () => {
  assert.ok(PLACES.includes('building'));
  const page = readFileSync(at('../README.md'), 'utf8');
  assert.match(page, /\.office\/voices\/building\.mp3/);
  assert.match(page, /building-sounds\.md/);
});

test('the office carries no sound file', () => {
  const found = readdirSync(at('..'), { recursive: true }).filter((f) => /\.(mp3|wav|ogg)$/i.test(f) && !/node_modules/.test(f));
  assert.deepEqual(found, []);
});
