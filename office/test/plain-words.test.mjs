// Words an owner knows, and one way to say each thing.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { amount } from '../src/work/budget.mjs';

const dir = new URL('../src/', import.meta.url);
const all = fs.readdirSync(dir, { recursive: true }).filter((f) => /\.m?js$/.test(f))
  .map((f) => fs.readFileSync(new URL(f, dir), 'utf8').replace(/^\s*(\/\/|\/?\*).*$/gm, '')).join('\n');

test('an amount of AI use is not counted in a word the owner does not know', () => {
  assert.equal(amount(1234, 'tokens'), '1,234 word pieces');
});

test('the old words are nowhere on the page', () => {
  for (const old of [/helper jobs? (finished|today)/i, /'Helper (jobs|runs)'/, /No helper ran/, /Kind not said/, /[Yy]our main session/, /how many tokens were used/])
    assert.doesNotMatch(all, old);
});

test('a record file shown as the source is introduced in plain words', () => {
  assert.match(all, /'From the file ':'From '/);
});
