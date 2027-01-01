// Where each office stands, for any number of them. No drawing here: only the numbers.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { layout, sizeOf, roomy } from '../src/layout.mjs';
import { ROOMS, place } from '../src/rooms.mjs';

const COUNTS = [...Array.from({ length: 150 }, (_, i) => i + 1), 151, 200, 300, 500];
const kinds = (n, raised = 0, people = 1) => Array.from({ length: n }, (_, i) => ({ id: 'k' + i, people: i === 1 ? people : 1, raised: i > 1 && i < 2 + raised }));
const each = (fn) => { for (const n of COUNTS) for (const raised of [0, 1, 2, 4]) for (const people of [1, 12, 40]) fn(layout(kinds(n, raised, people)), `${n} kinds, ${raised} raised, ${people} in one`, n, raised); };

test('every kind has one office and no two overlap', () => each((plan, at, n, raised) => {
  assert.equal(plan.offices.length, n, at);
  assert.equal(plan.offices.filter((o) => o.raised).length, Math.min(raised, Math.max(0, n - 2)), at);
  for (const f of plan.floors) {
    assert.equal(new Set(f.offices.map((o) => `${o.gx},${o.gy}`)).size, f.offices.length, at);
    for (const o of f.offices) assert.ok(o.size < f.step && (o.gx || o.gy), at); // smaller than the space between two, and not on the front desk
  }
}));

test('every office is reached from the front desk by a path', () => each((plan, at) => {
  for (const f of plan.floors) {
    const next = new Map();
    for (const [a, b] of [...f.paths, ...f.stairs.map((s) => [s.from, s.to])]) for (const [x, y] of [[a, b], [b, a]]) { const k = String(x); if (!next.has(k)) next.set(k, []); next.get(k).push(String(y)); }
    const seen = new Set(['0,0']), todo = ['0,0'];
    while (todo.length) for (const c of next.get(todo.pop()) || []) if (!seen.has(c)) { seen.add(c); todo.push(c); }
    for (const o of f.offices) assert.ok(seen.has(`${o.gx},${o.gy}`), `${at}: ${o.id}`);
    for (const o of f.offices.filter((x) => x.raised)) assert.ok(f.stairs.some((s) => String(s.from) === `${o.gx},${o.gy}`), `${at}: stairs of ${o.id}`);
  }
}));

test('a name has room to be read on a computer and on a phone', () => each((plan, at) => {
  for (const screen of [1440, 390]) for (const view of roomy(plan, screen)) assert.ok(view.cell[0] >= 64 && view.cell[1] >= 36, `${at} at ${screen}: ${view.name} ${view.cell}`);
  for (const screen of [1440, 390]) assert.equal(roomy(plan, screen).reduce((n, v) => n + v.offices, 0), plan.offices.length, at);
}));

test('the same input gives the same plan, and an added kind moves none of the others', () => {
  for (const raised of [0, 1, 2, 4]) {
    let was = layout(kinds(1, raised));
    assert.deepEqual(layout(kinds(30, raised)), layout(kinds(30, raised)));
    for (let n = 2; n <= 500; n++) {
      const now = layout(kinds(n, raised));
      for (const o of was.offices) { const b = now.offices.find((x) => x.id === o.id); assert.deepEqual([b.floor, b.gx, b.gy, b.raised], [o.floor, o.gx, o.gy, o.raised], `${o.id} moved at ${n}`); }
      was = now;
    }
  }
});

test('the four plans, and nine kinds stand as ours do', () => {
  const nine = Object.keys(ROOMS).map((id) => ({ id, people: 1, raised: id === 'audit', home: ROOMS[id].home }));
  const where = (l) => Object.fromEntries(l.map((o) => [o.id, [o.gx, o.gy, !!o.raised]]));
  assert.deepEqual(where(layout(nine).offices), where(place(Object.keys(ROOMS))));
  assert.deepEqual([9, 10, 24, 25, 64, 65, 500].map((n) => layout(kinds(n)).plan), ['ours', 'ring', 'ring', 'wings', 'wings', 'floors', 'floors']);
  assert.equal(layout(kinds(150)).floors.length, 3);
  const corners = layout(kinds(12, 4)).offices.filter((o) => o.raised).map((o) => `${o.gx},${o.gy}`);
  assert.deepEqual(corners, ['-2,-2', '2,-2', '-2,2', '2,2']);
});

test('an office grows with its people', () => {
  assert.ok(sizeOf(40) > sizeOf(12) && sizeOf(12) > sizeOf(1) && sizeOf(1) === 5.5);
});

test('a corridor ends at an office: it never runs on past the last one it serves', () => {
  for (const n of COUNTS) for (const raised of [0, 1, 2, 4]) for (const f of layout(kinds(n, raised)).floors) {
    const rooms = new Set([...f.offices.filter((o) => !o.raised).map((o) => `${o.gx},${o.gy}`), ...f.stairs.map((s) => String(s.to)), '0,0']), links = new Map(); // a stair's foot counts as a place
    for (const [a, b] of f.paths) for (const [p, q] of [[a, b], [b, a]]) links.set(String(p), [...(links.get(String(p)) || []), q]);
    for (const [at, to] of links) {
      const [x, y] = at.split(',').map(Number);
      if (rooms.has(at) || (Math.abs(x) <= 2 && Math.abs(y) <= 2)) continue; // round the desk a way may turn
      // an empty place in a wing is only passed through, or has offices on both sides: never a loose end or a lone corner
      const sum = to.reduce((s, [a, b]) => [s[0] + a - x, s[1] + b - y], [0, 0]);
      assert.ok(to.length >= 3 || (to.length === 2 && !sum[0] && !sum[1]), `${n} offices, ${raised} raised: corridor bends or ends at empty ${at}`);
    }
  }
});
