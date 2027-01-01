// Nobody walks over open sky, through a wall, a railing or a desk. Held against the drawing itself.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ground, count, walks, busy, grown, mapOf } from './walk-ground.mjs';

const W = globalThis.OfficeWalk;

const NONE = { sky: 0, wall: 0, railing: 0, desk: 0 };
// one drawing serves every screen width: the page only moves its view over it
for (const people of [9, 18, 40, 100]) test(`every point of every walk of a busy hour is on the ground: ${people} people`, (t) => {
  const svg = busy(people), map = mapOf(svg), { paths, none } = walks(map), bad = count(ground(svg), paths);
  t.diagnostic(`${people}: ${paths.length} walks, no way ${none}, ${JSON.stringify(bad)}`);
  assert.ok(paths.length >= people, 'there are walks to look at');
  assert.equal(none, 0, 'every walk has a way');
  assert.deepEqual(bad, NONE);
});

test('a floor drawn anew in the middle of a walk: the walker goes on over the new floor only', (t) => {
  for (const [a, b] of [[9, 18], [18, 40], [40, 100], [100, 40], [18, 9]]) {
    const was = mapOf(busy(a)), svg = busy(b), now = mapOf(svg);
    const paths = [];
    for (const [who, from] of Object.entries(was.s)) for (const to of ['front', ':main']) {
      if (who === ':main' && to === ':main') continue;
      const goal = to === 'front' ? was.front : was.s[to];
      if (!goal) continue;
      const old = W.route(was, from, goal);
      if (!old || old.length < 2) continue;
      const on = W.onward(now, { who, to, from, path: old });
      if (on) paths.push(on);
    }
    const bad = count(ground(svg), paths);
    t.diagnostic(`${a} drawn anew as ${b}: ${paths.length} walks go on, ${JSON.stringify(bad)}`);
    assert.deepEqual(bad, NONE, `${a} to ${b}`);
  }
});

test('where a building stands, people walk to its door and from it', (t) => {
  for (const sizes of [[20, 5, 3, 2], [3, 40, 5, 2], [3, 5, 40, 120, 20, 4, 6, 3, 2]]) {
    const svg = grown(sizes), map = mapOf(svg), { paths, none } = walks(map), bad = count(ground(svg), paths);
    assert.equal(Object.keys(map.s).length, sizes.reduce((n, x) => n + x), 'everybody has a place to start from and arrive at');
    t.diagnostic(`${sizes}: ${paths.length} walks, no way ${none}, ${JSON.stringify(bad)}`);
    assert.equal(none, 0);
    assert.deepEqual(bad, NONE);
  }
});
