// How many glass lifts a building shows, outside and inside, and the carpet that keeps clear of them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { building, drawnLifts, shape, proj, PER_FLOOR } from '../src/tower.mjs';
import { floorPlate, shaftAt, SHAFT } from '../src/tower-inside.mjs';

const WANT = [[2, 1], [3, 1], [4, 2], [5, 3], [6, 3], [7, 3], [8, 3], [17, 3], [18, 3], [63, 3]];
const people = (n) => Array.from({ length: n }, (_, i) => ({ key: `a-${i}`, who: `Agent ${i}`, says: 'Writing', state: 'working' }));
const outside = (floors) => building({ id: 'x', name: 'X', color: '#4a7fb5', members: people((floors - 1) * PER_FLOOR + 1) }, { cx: 0, cy: 0 }).body;
const lifts = (s) => [...s.matchAll(/<g class="lift" data-lift="(\d)" data-door="(-?\d+\.\d\d),(-?\d+\.\d\d)">/g)].map((m) => m.slice(1).map(Number));
const plate = (n, more = {}) => floorPlate({ number: 2, people: people(n), first: 17, color: '#4a7fb5', ...more });

test('the number of lifts follows the true number of floors, three at most', () => {
  assert.equal(drawnLifts(1), 0);
  for (const [floors, n] of WANT) assert.equal(drawnLifts(floors), n, `${floors}`);
});

test('outside: side by side toward the back, each with a door to walk from and an empty car on the ground', () => {
  assert.equal(lifts(outside(1)).length, 1);
  for (const [floors, n] of WANT) {
    assert.equal(shape((floors - 1) * PER_FLOOR + 1).floors, floors);
    const svg = outside(floors), found = lifts(svg).sort((a, b) => a[0] - b[0]);
    assert.deepEqual(found.map((l) => l[0]), [...Array(n).keys()], `${floors}`);
    assert.equal((svg.match(/<g class="car">/g) || []).length, n);
    for (const [i, x, y] of found) assert.deepEqual([x, y], [4.75, Number((3.65 - i * 1.3).toFixed(2))], `${floors}: door ${i}`);
  }
  // the car's floor plate lies on the ground, and nobody stands in it
  // (the front shaft is drawn last)
  const car = outside(5).match(/<g class="car">.*?<\/g>/gs).at(-1);
  assert.ok(car.includes(proj(5.35, 3.15, 0).join(',')));
  assert.doesNotMatch(car, /<ellipse/);
});

test('inside: the shafts stand in a row, only the first with the owner in it', () => {
  assert.deepEqual(shaftAt(0), SHAFT);
  for (const [floors, n] of WANT) {
    const svg = plate(16, { lifts: drawnLifts(floors), figure: '<g class="owner"/>' });
    const shafts = svg.split('<g class="liftshaft"').slice(1);
    assert.equal(shafts.length, n, `${floors}`);
    shafts.forEach((s, i) => {
      assert.ok(s.startsWith(` data-at="${shaftAt(i)[0]},${shaftAt(i)[2]}" data-lift="${i}">`), `shaft ${i}`);
      for (const part of ['class="car"', 'class="doors shut"', 'class="doors open"']) assert.ok(s.includes(part), part);
      for (const part of ['class="owner"', 'class="rider"']) assert.equal(s.includes(part), i === 0, `${part} in ${i}`);
    });
  }
});

test('the carpet never meets a shaft, seen on the screen', () => {
  const nums = (s) => s.split(' ').map((p) => p.split(',').map(Number));
  // two convex shapes are apart when some edge of one has all of the other beyond it
  const apart = (a, b) => [a, b].some((p) => p.some(([x, y], i) => {
    const [u, v] = p[(i + 1) % p.length], on = (q) => q.map(([s, t]) => (s - x) * (v - y) - (t - y) * (u - x));
    const mine = on(p), other = on(p === a ? b : a);
    return (Math.max(...mine) <= 0.5 && Math.min(...other) >= 0) || (Math.min(...mine) >= -0.5 && Math.max(...other) <= 0);
  }));
  for (const lifts of [1, 2, 3]) for (let n = 1; n <= 16; n++) {
    const rug = nums(plate(n, { lifts }).match(/<polygon points="([^"]*)"[^>]*class="rug"/)[1]);
    for (let i = 0; i < lifts; i++) {
      const [u0, u1, v0, v1] = shaftAt(i);
      // the outline of the glass box on the screen
      const box = [proj(u0, v0, 90), proj(u1, v0, 90), proj(u1, v0, 0), proj(u1, v1, 0), proj(u0, v1, 0), proj(u0, v1, 90)];
      assert.ok(apart(rug, box), `${n} people, shaft ${i} of ${lifts}`);
    }
  }
});
