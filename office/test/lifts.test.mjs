import { test } from 'node:test';
import assert from 'node:assert/strict';
import { drawnLifts, hiddenLifts, bank } from '../src/lifts.mjs';

const range = (a, b) => Array.from({ length: b - a + 1 }, (_, k) => a + k);

/** Steps the bank in small ticks until idle; returns every event. */
function run(b, from = 0, events = [], each) {
  let t = from;
  for (; t <= from + 600000; t += 50) {
    events.push(...b.step(t));
    each?.(t);
    if (b.idle) return events;
  }
  assert.fail('bank never became idle');
}
const of = (ev, type) => ev.filter((e) => e.type === type);
const landed = (ev) => of(ev, 'land').flatMap((e) => e.ids);

test('lift counts', () => {
  const want = { 1: [0, 0], 2: [1, 0], 3: [1, 0], 4: [2, 0], 5: [3, 0], 6: [3, 0], 7: [3, 4], 8: [3, 5], 17: [3, 5], 18: [3, 6], 63: [3, 10] };
  for (const [f, [d, h]] of Object.entries(want)) {
    assert.equal(drawnLifts(+f), d, `drawn ${f}`);
    assert.equal(hiddenLifts(+f), h, `hidden ${f}`);
    assert.equal(bank(+f).cars(0).length, d + h);
  }
});

test('one floor: no lift, a ground floor call lands at once', () => {
  const b = bank(1);
  b.call(0, ['a'], 0);
  assert.deepEqual(landed(b.step(0)), ['a']);
  assert.equal(b.idle, true);
});

test('a call goes to the nearest free drawn car', () => {
  const b = bank(6);
  b.up(5, ['u'], 0);
  const ev = run(b);
  const car = of(ev, 'land')[0].car;
  b.call(4, ['a'], 20000);
  assert.equal(of(b.step(20000), 'called')[0].car, car);
});

test('hidden cars only when all drawn cars are busy', () => {
  const b = bank(20);
  for (const f of [3, 6, 9]) b.call(f, [`p${f}`], 0);
  assert.ok(of(b.step(0), 'called').every((e) => e.car < 3));
  b.call(12, ['q'], 0);
  const [c] = of(b.step(0), 'called');
  assert.ok(c.car >= 3);
  assert.equal(b.cars(0)[c.car].drawn, false);
  assert.deepEqual(landed(run(b)).sort(), ['p3', 'p6', 'p9', 'q']);
});

test('small building: people wait and the next free car comes back for them', () => {
  const b = bank(3);
  b.call(2, ['a'], 0);
  const ev = b.step(0);
  ev.push(...b.step(1200));
  b.call(1, ['b'], 1200);
  run(b, 1250, ev);
  assert.deepEqual(landed(ev), ['a', 'b']);
  assert.equal(of(ev, 'called').length, 2);
  const second = of(ev, 'called')[1];
  assert.equal(second.floor, 1);
  assert.equal(second.at, of(ev, 'land')[0].at + 300);
});

test('one call per floor; late people still board', () => {
  const b = bank(10);
  b.call(8, ['a'], 0);
  const ev = b.step(0);
  b.call(8, ['b'], 100);
  run(b, 100, ev);
  assert.equal(of(ev, 'called').length, 1);
  assert.deepEqual(of(ev, 'board')[0].ids, ['a', 'b']);
});

for (const n of [1, 4, 20]) {
  test(`${n} at once on several floors`, () => {
    for (const floors of [3, 6, 63]) {
      const b = bank(floors);
      const all = [];
      for (const f of range(1, floors - 1).slice(0, 8)) {
        const ids = range(1, n).map((k) => `${f}-${k}`);
        all.push(...ids);
        b.call(f, ids, 0);
      }
      assert.deepEqual(landed(run(b)).sort(), all.sort());
    }
  });
}

test('4 s cap at 63 floors with a free car', () => {
  for (const f of range(1, 62)) {
    const b = bank(63);
    b.call(f, ['a'], 1000);
    const ev = run(b, 1000);
    const land = of(ev, 'land')[0];
    assert.equal(land.floor, 0);
    assert.ok(land.at - 1000 <= 4000, `floor ${f}: ${land.at - 1000}`);
  }
});

test('hold keeps car 0 out of calls until released', () => {
  const b = bank(6);
  b.hold(true, 0);
  b.call(3, ['a'], 0);
  b.call(4, ['b'], 0);
  b.call(5, ['c'], 0);
  const ev = run(b);
  assert.ok(ev.every((e) => e.car !== 0));
  assert.deepEqual(landed(ev).sort(), ['a', 'b', 'c']);
  b.hold(false, 20000);
  b.call(1, ['d'], 20000);
  assert.equal(of(b.step(20000), 'called')[0].car, 0);
});

test('a held car finishes its trip; a lone held car leaves people waiting', () => {
  const b = bank(2);
  b.call(1, ['a'], 0);
  const ev = b.step(0);
  b.hold(true, 10);
  b.call(1, ['b'], 2000);
  for (let t = 50; t <= 10000; t += 50) ev.push(...b.step(t));
  assert.deepEqual(landed(ev), ['a']);
  assert.equal(b.idle, false);
  b.hold(false, 10000);
  run(b, 10000, ev);
  assert.deepEqual(landed(ev), ['a', 'b']);
});

test('cars: fractional floor, doors, ids, busy', () => {
  const b = bank(2);
  b.up(1, ['u'], 0);
  b.step(0);
  assert.deepEqual(b.cars(0)[0], { i: 0, drawn: true, floor: 0, doors: 1, ids: ['u'], busy: true });
  const mid = b.cars(425)[0];
  assert.ok(mid.floor > 0 && mid.floor < 1);
  assert.equal(mid.doors, 0);
  const ev = run(b, 450);
  assert.equal(of(ev, 'land')[0].floor, 1);
  assert.equal(b.cars(5000)[0].busy, false);
});

test('one big step gives the same events as small ones', () => {
  const make = () => {
    const b = bank(12);
    for (const f of range(1, 11)) b.call(f, [f], 0);
    return b;
  };
  assert.deepEqual(make().step(100000), run(make()));
});

test('1000 people on 63 floors all land exactly once, no ride over 4 s', () => {
  const b = bank(63);
  const events = [];
  let seed = 7;
  const rnd = (n) => (seed = (seed * 48271) % 2147483647) % n;
  let next = 0;
  const down = [], up = [];
  for (let t = 0; t < 120000; t += 50) {
    events.push(...b.step(t));
    if (t % 1000 === 0 && next < 1000) {
      const floor = 1 + rnd(62);
      const count = next === 0 ? 100 : 1 + rnd(20);
      for (let k = 0; k < count && next < 1000; k += 1) {
        const id = next++;
        // the first hundred are spread over many floors at once
        const f = id < 100 ? 1 + (id % 50) : floor;
        if (id >= 100 && floor % 3 === 0) { b.up(f, [id], t); up.push(id); } else { b.call(f, [id], t); down.push(id); }
      }
    }
  }
  run(b, 120000, events);
  assert.equal(next, 1000);
  assert.ok(up.length > 0);
  const all = range(0, 999);
  assert.deepEqual(landed(events).sort((x, y) => x - y), all);
  const boarded = new Map();
  for (const e of of(events, 'board')) for (const id of e.ids) { assert.ok(!boarded.has(id)); boarded.set(id, e.at); }
  for (const e of of(events, 'land')) for (const id of e.ids) assert.ok(e.at - boarded.get(id) <= 4000, `ride ${id}: ${e.at - boarded.get(id)}`);
});

test('a car stopping on the way down takes the floor even if another car has since been sent', () => {
  const b = bank(6);
  b.call(5, ['a'], 0);
  b.call(1, ['b'], 500);
  b.call(2, ['c'], 500);
  b.call(3, ['w'], 1520);
  const ev = run(b, 1520);
  assert.equal(of(ev, 'board').find((e) => e.ids.includes('w')).car, 0);
  assert.deepEqual(landed(ev).sort(), ['a', 'b', 'c', 'w']);
});
