// A width a stranger met on a first walk: the name in the top bar stays whole. And the tab icon is Rulestop's mark.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { ICON } from '../src/page.mjs';

test('on a wide bar the office name does not give way to the status line', () => {
  const css = fs.readFileSync(new URL('../src/brand.js', import.meta.url), 'utf8');
  assert.ok(css.includes('@media (min-width:1000px){#top .said{flex:1 1 0;min-width:0;white-space:normal}}'));
});

test('the tab icon is the mark in docs/logo, not changed in any way', () => {
  const mark = fs.readFileSync(new URL('../../docs/logo/favicon.svg', import.meta.url));
  assert.deepEqual(fs.readFileSync(new URL('../src/favicon.svg', import.meta.url)), mark);
  assert.equal(decodeURIComponent(ICON.slice('data:image/svg+xml,'.length)), mark.toString('utf8'));
});
