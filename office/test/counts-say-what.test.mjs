// Numbers side by side each say in their own words what they count.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { signTag } from '../src/tower.mjs';

const src = (f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the sign over a building says what each of its numbers counts', () => {
  const tag = signTag({ x: 0, y: 0, name: 'Sales', people: 12, needs: 2, stuck: 5 }, 's');
  assert.match(tag, /Sales · 12 seated · 2 need you · 5 stopped or silent<\/span>$/);
});

test('lists, the headline and the alert count say what they count', () => {
  assert.match(src('model.mjs'), /thing waits' : 'things wait'\} for you\. /);
  assert.match(src('model.mjs'), /<h2>Stopped agents<\/h2>/);
  assert.match(src('panel.mjs'), /sec\('Stuck or failed work'/);
  assert.match(src('records-view.js'), /stuck:'pieces of work stuck or failed'/);
  assert.match(src('records-view.js'), /unheard\+' new'/);
});
