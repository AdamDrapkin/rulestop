// Every elevator carries the colour of its own building: lid, car and glass. Made-up people only.
import assert from 'node:assert/strict';
import test from 'node:test';
import { building, mix } from '../src/tower.mjs';

const people = (n) => Array.from({ length: n }, () => ({ state: 'working' }));
const lifts = (color, n = 30) => {
  const { body } = building({ id: 'b', name: 'B', color, members: people(n) }, { cx: 0, cy: 0 });
  return body.slice(body.indexOf('<g class="lift"'));
};

test('a red building has red elevators, a blue one blue ones', () => {
  for (const color of ['#c23b36', '#3a5fc8']) {
    const drawn = lifts(color);
    assert.ok(drawn.includes(color), 'the car and the glass');
    assert.ok(drawn.includes(mix(color, '#ffffff', 0.45)), 'the lid');
    for (const old of ['#F6BD4B', '#9C9488', '#6f7399']) assert.ok(!drawn.includes(old), old + ' was the same on every building');
  }
  assert.ok(!lifts('#c23b36').includes('#3a5fc8'));
});

test('the glass is light: nothing of it covers more than a quarter', () => {
  const panes = [...lifts('#c23b36').matchAll(/fill-opacity="([.\d]+)"/g)].map((m) => Number(m[1]));
  assert.ok(panes.length >= 2 && Math.max(...panes) <= 0.25, String(panes));
});
