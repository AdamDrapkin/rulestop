// The two stairs with a building in the office: buildings move the lines of the grid apart, so the rooms no longer
// stand in even steps. Each stair must still leave the opening of the raised room and reach its own side of the room below.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { drawFloor, reset } from '../src/towers.mjs';
import { plan, place } from '../src/rooms.mjs';
import { BACK, SQUARE } from '../src/tower-room.mjs';
import { mapOf } from './walk-offices.mjs';

const members = (id, n) => Array.from({ length: n }, (_, i) => ({ key: `${id}-${i}`, who: 'a', tag: 't', says: 's', state: 'working' }));
const near = (a, b, what) => assert.ok(Math.abs(a - b) < 0.03, `${what}: ${a} is not ${b}`);

function check(rooms, paths, at) {
  reset();
  const map = mapOf(drawFloor({ rooms, paths, built: 1_800_000_000_000 }).svg);
  // where every room and building really stands
  const stands = new Map([...map.r.map(([id, x, y, N]) => [id, { x, y, N }]), ...map.t.map(([id, x, y]) => [id, { x: x + BACK, y: y + BACK, N: SQUARE }])]);
  let stairs = 0, beside = 0;
  for (const up of map.u) {
    const V = rooms.find((r) => r.id === up.room), R = stands.get(V.id);
    const mid = Math.round(V.gx / 18) * 18, fx = V.gx < mid ? 1 : -1, fy = V.gy < 0 ? 1 : -1;
    const below = paths ? rooms.find((r) => !(r.raised && r.members.length <= 16) && r.gx === V.gx + fx && r.gy === V.gy + fy) : rooms.find((r) => r.id === 'lead');
    for (const st of up.st) {
      const who = `${at}, ${V.id}`, top = st.line[0], foot = st.line[16];
      stairs++;
      // the top: the middle of one of the two sides that look towards the room below
      const right = Math.abs(top[1] - R.y) < 0.03;
      near(top[0], R.x + (right ? fx * R.N / 2 : 0), `${who}: top x`);
      near(top[1], R.y + (right ? 0 : fy * R.N / 2), `${who}: top y`);
      assert.deepEqual(st.out, [foot[0], foot[1]], `${who}: the walk leaves at the foot`);
      assert.ok(map.g.k.some(([, line]) => String(line) === String(st.line.map((p) => [p[0], p[1]]))), `${who}: the walk map's stair`);
      // one landing on the walk map holds the foot
      const lands = map.g.f.filter((f) => f[4] === 3 && foot[0] > f[0] && foot[0] < f[2] && foot[1] > f[1] && foot[1] < f[3]);
      assert.ok(lands.length, `${who}: no landing at the foot ${foot}`);
      // the raised room's railing is open there
      assert.ok(!up.rail.some((r) => (right ? r[0] === r[2] && Math.abs(r[0] - top[0]) < 0.05 && top[1] > r[1] && top[1] < r[3] : r[1] === r[3] && Math.abs(r[1] - top[1]) < 0.05 && top[0] > r[0] && top[0] < r[2])), `${who}: the top ends against the railing`);
      if (!below) continue;
      const to = stands.get(below.id);
      // the foot: one tile out from the middle of the side of the room below that faces this stair
      const fromX = to.x - (right ? 0 : fx * (to.N / 2 + 1)), fromY = to.y - (right ? fy * (to.N / 2 + 1) : 0);
      near(foot[0], fromX, `${who}: foot x, to ${below.id}`);
      near(foot[1], fromY, `${who}: foot y, to ${below.id}`);
      // and the landing runs from there to that room's edge
      const edge = right ? [to.x, to.y - fy * to.N / 2] : [to.x - fx * to.N / 2, to.y];
      assert.ok(lands.some((f) => edge[0] >= f[0] - 0.03 && edge[0] <= f[2] + 0.03 && edge[1] >= f[1] - 0.03 && edge[1] <= f[3] + 0.03), `${who}: the landing stops short of ${below.id}`);
      // and no wall stands across that edge
      assert.ok(!map.g.b.some((b) => Math.min(b[2] - b[0], b[3] - b[1]) < 0.25 && edge[0] >= b[0] - 0.01 && edge[0] <= b[2] + 0.01 && edge[1] >= b[1] - 0.01 && edge[1] <= b[3] + 0.01), `${who}: a wall across the way into ${below.id}`);
      if (map.t.some((t) => t[0] === below.id)) beside++;
    }
  }
  return { stairs, beside, towers: map.t.length };
}

const office = (n, raised, big, size) => {
  const p = plan(Array.from({ length: n }, (_, i) => ({ id: 'k' + i, name: 'Office ' + i, color: '#4F8FA3', kind: 'building', people: big.includes(i) ? size : 1 + (i % 3) * 4, raised: i > 1 && i < 2 + raised })));
  return { paths: p.paths, rooms: p.rooms.map((r) => ({ ...r, members: members(r.id, r.people) })) };
};

test('a building anywhere in the office, and beside a raised room', () => {
  let stairs = 0, beside = 0;
  for (const n of [6, 9, 14, 25, 40, 70]) for (let raised = 1; raised <= 4; raised++) for (const size of [17, 60, 150]) {
    const base = office(n, raised, [], size);
    const up = base.rooms.filter((r) => r.raised);
    // one building at each place in turn that touches a raised room, then several at once
    const close = base.rooms.filter((r) => !r.raised && up.some((v) => Math.abs(v.gx - r.gx) <= 1 && Math.abs(v.gy - r.gy) <= 1)).map((r) => Number(r.id.slice(1)));
    for (const big of [...close.map((i) => [i]), close, [0], [n - 1], [0, n - 1]].filter((l) => l.length)) {
      const o = office(n, raised, big, size);
      const c = check(o.rooms, o.paths, `${n} offices, ${raised} raised, buildings ${big} of ${size}`);
      assert.ok(c.towers >= 1, 'a building is in');
      stairs += c.stairs; beside += c.beside;
    }
  }
  assert.ok(stairs > 500 && beside > 100, `${stairs} stairs, ${beside} down to a building`);
});

test('the usual nine with a building', () => {
  const ids = ['lead', 'planning', 'building', 'checking', 'writing', 'helping', 'design', 'money', 'audit'];
  let stairs = 0;
  for (const big of ids.filter((id) => id !== 'audit')) {
    const rooms = place(ids).map((r) => ({ ...r, members: members(r.id, r.id === big ? 40 : 2) }));
    stairs += check(rooms, undefined, `usual, ${big} a building`).stairs;
  }
  assert.ok(stairs >= 8);
});
