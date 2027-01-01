// The inside of a building: the lift, and the carpet under the desks. Only the drawing is read.
import test from 'node:test';
import assert from 'node:assert/strict';
import { floorPlate, SHAFT } from '../src/tower-inside.mjs';

const people = (n) => Array.from({ length: n }, (_, i) => ({ key: `a-${i}`, who: `Agent ${i}`, says: 'Writing', state: 'working' }));
const plate = (n, more = {}) => floorPlate({ number: 2, people: people(n), first: 17, color: '#4a7fb5', ...more });
const count = (s, re) => (s.match(re) || []).length;
const rug = (s) => s.match(/class="rug" data-rug="([^"]+)"/)[1].split(',').map(Number);

test('every floor of every building has the lift at the same place, with doors, a car and someone to step out, and no stairs', () => {
  const floors = [plate(16), plate(5), plate(1), plate(0)];
  const shaft = (s) => s.match(/class="liftshaft" data-at="([^"]+)"/)[1];
  for (const p of floors) {
    assert.equal(shaft(p), shaft(floors[0]));
    for (const part of ['car', 'doors shut', 'doors open', 'rider']) assert.equal(count(p, new RegExp(`class="${part}"`, 'g')), 1, part);
    assert.doesNotMatch(p, /class="(step|stairrail|stairrun|opening)"/);
  }
});

test('the carpet lies under the desks and grows with each person', () => {
  const size = (n) => { const [u0, v0, u1, v1] = rug(plate(n)); return (u1 - u0) * (v1 - v0); };
  assert.ok(size(1) < 8, `one person has a small one: ${size(1)}`);
  assert.ok(size(2) > size(1) && size(5) > size(2) && size(16) > size(5));
  assert.equal(count(plate(0), /class="rug"/g), 0);
  const [, , u1] = rug(plate(16));
  assert.ok(u1 < SHAFT[0], 'the carpet stops before the lift');
});
