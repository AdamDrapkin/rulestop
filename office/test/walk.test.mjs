// Walking: only for what the records say, and never through a wall or a desk.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import '../src/walk.js';
import { office, mapOf } from './walk-offices.mjs';

const W = globalThis.OfficeWalk;
const inside = (p, r, e = 0) => p[0] > r[0] + e && p[0] < r[2] - e && p[1] > r[1] + e && p[1] < r[3] - e;
const onFloor = (p, g) => g.f.some((r) => p[0] >= r[0] - 1e-6 && p[0] <= r[2] + 1e-6 && p[1] >= r[1] - 1e-6 && p[1] <= r[3] + 1e-6) || (g.h && Math.hypot(p[0], p[1]) <= g.h);

function checkRoute(map, path, at) {
  assert.ok(path && path.length > 1, at + ': a route');
  for (let i = 1; i < path.length; i++) {
    const a = path[i - 1], b = path[i];
    if (a[3] !== b[3] || a[3] < 0) continue; // on the stairs
    const g = a[3] ? map.u[a[3] - 1] : map.g, n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05) + 1;
    const near = g.b.filter((r) => r[0] <= Math.max(a[0], b[0]) && r[2] >= Math.min(a[0], b[0]) && r[1] <= Math.max(a[1], b[1]) && r[3] >= Math.min(a[1], b[1]));
    for (let k = 0; k <= n; k++) {
      const p = [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n];
      for (const r of near) assert.ok(!inside(p, r, 1e-6), `${at}: ${p} inside ${r}`);
      assert.ok(onFloor(p, g), `${at}: ${p} off the floor`);
    }
  }
}

for (const [name, people, kinds, opt] of [['one person', 1, 1], ['41, the usual rooms', 41, 'ours'], ['130, several wings with stairs', 130, 30, { raised: true }], ['130 offices, several floors', 130, 130, { raised: true }]]) {
  test(`routes stay on the floor, out of walls and desks: ${name}`, () => {
    const map = mapOf(office(people, kinds, opt).svg);
    const keys = Object.keys(map.s), main = map.s[':main'];
    assert.equal(keys.length, people);
    const some = keys.filter((_, i) => i % Math.max(1, Math.floor(keys.length / 25)) === 0).concat(keys.slice(-3));
    for (const k of some) {
      if (k !== ':main') checkRoute(map, W.route(map, main, map.s[k]), 'main to ' + k);
      checkRoute(map, W.route(map, map.s[k], map.front), k + ' to the desk');
    }
  });
}

test('a raised office is reached by its stairs only', () => {
  const map = mapOf(office(41, 'ours').svg);
  assert.ok(map.u.length === 1);
  const up = Object.keys(map.s).find((k) => map.s[k][2] === 1);
  const path = W.route(map, map.s[':main'], map.s[up]);
  assert.ok(path.some((p) => p[3] === -1 && p[2] > 1 && p[2] < 35), 'goes up step by step');
});

const who = (state, sign, unsure) => ({ state, sign: sign || '', unsure: !!unsure });
const ev = (a, b) => W.events({ ':main': who('working'), ...a }, { ':main': who('working'), ...b });

test('a lead stays at its desk when a helper starts', () => {
  for (const was of [undefined, who('done'), who('idle'), who('idle', 'done')])
    assert.deepEqual(ev(was ? { 'p:a': was } : {}, { 'p:a': who('working') }), []);
  for (const was of [who('idle', 'need'), who('idle', 'silent'), who('idle', '', true), who('working')]) assert.deepEqual(ev({ 'p:a': was }, { 'p:a': who('working') }), []);
  assert.deepEqual(ev({}, { '@tool:x': who('working') }), []);
});

test('a helper that ends walks to the main session', () => {
  for (const now of [who('done'), who('idle', 'done'), who('idle', 'error'), who('idle', 'stopped'), undefined])
    assert.deepEqual(ev({ 'p:a': who('working') }, now ? { 'p:a': now } : {}), [{ who: 'p:a', to: ':main' }]);
  for (const now of [who('idle'), who('idle', 'silent'), who('working')]) assert.deepEqual(ev({ 'p:a': who('working') }, { 'p:a': now }), []);
});

test('a question for the owner goes to the front desk, once', () => {
  assert.deepEqual(ev({ 'p:a': who('working') }, { 'p:a': who('idle', 'need') }), [{ who: 'p:a', to: 'front' }]);
  assert.deepEqual(ev({ 'p:a': who('idle', 'need') }, { 'p:a': who('idle', 'need') }), []);
});

test('nothing changed, nobody walks; without a main session nobody is sent to or from it', () => {
  assert.deepEqual(ev({ 'p:a': who('working') }, { 'p:a': who('working') }), []);
  assert.deepEqual(W.events({}, { 'p:a': who('working') }), []);
});

test('desk life is slow and not all at once', () => {
  const keys = Array.from({ length: 41 }, (_, i) => 'p:' + i);
  const seen = new Set();
  for (let t = 0; t < 400; t++) {
    const now = keys.map((k) => W.pose(k, t));
    now.forEach((p) => seen.add(p));
    assert.ok(new Set(now).size > 1, 'all alike at ' + t);
  }
  assert.deepEqual([...seen].sort(), ['a', 'b', 'drink', 'lean', 'rest']);
  for (const k of keys) { let changes = 0; for (let t = 1; t < 400; t++) if (W.pose(k, t) !== W.pose(k, t - 1)) changes++; assert.ok(changes < 200, k); }
});

test('a large office steps more slowly, and never more than four times a second', () => {
  assert.equal(W.pace(1), 250);
  assert.equal(W.pace(40), 250);
  assert.equal(W.pace(130), 500);
  assert.equal(W.pace(0), 5000);
});

test('eight who finish at the same time all get up and leave together', () => {
  const at = (state) => ({ state, sign: null }), was = { ':main': at('working') }, now = { ':main': at('working') };
  for (let i = 1; i <= 8; i++) { was['h' + i] = at('working'); now['h' + i] = at('done'); }
  const ends = W.events(was, now);
  assert.deepEqual(ends.map((e) => e.who).sort(), ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'h7', 'h8']);
  let walking = 0; for (const e of ends) if (W.admits(walking, e)) walking++;
  assert.equal(walking, 8);
  assert.equal(W.admits(8, { who: ':main', to: 'h9' }), false, 'other errands still wait for room');
});
