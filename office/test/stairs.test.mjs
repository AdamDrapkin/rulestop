// The stair to a raised office, by geometry: clear of walls, railings, desks, furniture, rooms and names,
// from free floor to an opening, for any number of offices.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import '../src/walk.js';
import { drawFloor } from '../src/floor.mjs';
import { plan, place } from '../src/rooms.mjs';
import { mapOf } from './walk-offices.mjs';

const W = globalThis.OfficeWalk, HALF = 0.7; // half a stair's width, in floor tiles
const COLOR = '#4F8FA3';
const members = (id, n) => Array.from({ length: n }, (_, i) => ({ key: id === 'k0' && !i ? ':main' : `p:${id}-${i}`, who: 'a', tag: 't', says: 's', state: 'working' }));
const SIZES = [() => 1, (i) => (i % 3 ? 1 : 9), (i) => (i % 2 ? 12 : 2)];

function made(n, raised, size, late) {
  const up = (i) => (late ? i >= Math.max(2, n - raised) : i > 1 && i < 2 + raised);
  const p = plan(Array.from({ length: n }, (_, i) => ({ id: 'k' + i, name: 'Office ' + i, color: COLOR, kind: 'building', people: size(i), raised: up(i) })));
  return { rooms: p.rooms.map((r) => ({ ...r, members: members(r.id, size(Number(r.id.slice(1)))) })), paths: p.paths };
}

const hits = (p, r) => p[0] > r[0] + 0.02 && p[0] < r[2] - 0.02 && p[1] > r[1] + 0.02 && p[1] < r[3] - 0.02;
const onFloor = (p, g) => g.f.some((r) => p[0] >= r[0] - 1e-6 && p[0] <= r[2] + 1e-6 && p[1] >= r[1] - 1e-6 && p[1] <= r[3] + 1e-6) || Math.hypot(p[0], p[1]) <= g.h;

function check(input, at, route) {
  const out = drawFloor(input), map = mapOf(out.svg);
  const names = [...out.tags.matchAll(/<span class="tag rt" data-room="([^"]*)" data-x="([^"]*)" data-y="([^"]*)">(.*?)<\/span>(?=<span class="(?:tag|fs)|$)/g)]
    .map((m) => { const w = m[4].replace(/<[^>]*>/g, '').length * 7 + 24, x = +m[2], y = +m[3]; return [x - w / 2, y - 22, x + w / 2, y]; });
  assert.equal(names.length, input.rooms.length, at + ': names');
  for (const u of map.u) {
    const who = `${at}: ${u.room}`, room = map.r.find((r) => r[0] === u.room), [, cx, cy, N] = room;
    assert.ok(u.st.length >= 1, who + ': a stair');
    for (const st of u.st) {
      const own = (b) => st.line.slice(2, 14).some((p) => Math.abs((b[0] + b[2]) / 2 - p[0]) < 0.02 && Math.abs((b[1] + b[3]) / 2 - p[1]) < 0.02 && Math.abs(b[2] - b[0] - 0.8) < 0.02);
      const solid = [...map.g.b.filter((b) => !own(b) && !(Math.abs(b[2] - b[0] - room[3]) < 0.02 && Math.abs((b[0] + b[2]) / 2 - cx) < 0.02 && Math.abs((b[1] + b[3]) / 2 - cy) < 0.02)), ...map.u.flatMap((x) => x.b), ...map.u.flatMap((x) => x.rail || [])
        .map((r) => [Math.min(r[0], r[2]) - 0.05, Math.min(r[1], r[3]) - 0.05, Math.max(r[0], r[2]) + 0.05, Math.max(r[1], r[3]) + 0.05])];
      const rooms = map.r.map((r) => { const h = r[3] / 2 - (r[0] === u.room ? 0.12 : 0); return [r[1] - h, r[2] - h, r[1] + h, r[2] + h]; });
      // the footprint: across the stair at many places along it, and the landing round its foot
      const foot = st.line[16], prints = [];
      for (let i = 0; i < 16; i++) {
        const a = st.line[i], b = st.line[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / l, ny = (b[0] - a[0]) / l;
        for (let k = 0; k < 5; k++) for (const s of [-HALF + 0.03, 0, HALF - 0.03]) prints.push([0, 1, 2].map((j) => a[j] + (b[j] - a[j]) * k / 5 + (j === 0 ? nx * s : j === 1 ? ny * s : 0)));
      }
      for (const dx of [-HALF, 0, HALF]) for (const dy of [-HALF, 0, HALF]) prints.push([foot[0] + dx * 0.97, foot[1] + dy * 0.97, 0]);
      const box = prints.reduce((s, p) => [Math.min(s[0], p[0]), Math.min(s[1], p[1]), Math.max(s[2], p[0]), Math.max(s[3], p[1])], [1e9, 1e9, -1e9, -1e9]);
      const near = (l) => l.filter((b) => b[0] < box[2] && b[2] > box[0] && b[1] < box[3] && b[3] > box[1]);
      const close = near(solid), by = near(rooms);
      for (const p of prints) {
        const where = `${who}: stair at ${p.map((v) => v.toFixed(2))}`;
        for (const b of close) assert.ok(!hits(p, b), `${where} crosses ${b}`);
        for (const r of by) assert.ok(!hits(p, r), `${where} is inside the room ${r}`);
        const x = (p[0] - p[1]) * 30, y = (p[0] + p[1]) * 15 - p[2];
        for (const n of names) assert.ok(!(x > n[0] && x < n[2] && y > n[1] && y < n[3]), `${where} crosses a name`);
      }
      // the top: on the office's edge, in an opening of its railing or a doorway of its wall
      const top = st.line[0], dx = top[0] - cx, dy = top[1] - cy, alongX = Math.abs(dy) > Math.abs(dx);
      assert.ok(Math.abs(Math.max(Math.abs(dx), Math.abs(dy)) - N / 2) < 0.03, who + ': the top is on the edge');
      assert.ok(u.rail, who + ': a railing');
      for (const s of [-0.6, 0, 0.6]) {
        const q = alongX ? [top[0] + s, top[1] - Math.sign(dy) * 0.1] : [top[0] - Math.sign(dx) * 0.1, top[1] + s];
        for (const b of u.b) assert.ok(!hits(q, b), `${who}: the top ends against ${b}`);
        for (const r of u.rail) assert.ok(!(alongX ? Math.abs(r[1] - top[1]) < 0.05 && r[1] === r[3] && top[0] + s > r[0] && top[0] + s < r[2] : Math.abs(r[0] - top[0]) < 0.05 && r[0] === r[2] && top[1] + s > r[1] && top[1] + s < r[3]), `${who}: the top ends against the railing`);
      }
      assert.ok(onFloor(foot, map.g), `${who}: the foot ${foot} stands on no floor`);
    }
    const seat = Object.values(map.s).find((s) => map.u[s[2] - 1] === u);
    if (route && seat) {
      const path = W.route(map, map.s[':main'], seat);
      assert.ok(path && path.some((p) => p[3] === -1), who + ': a walk up the stair');
      for (let i = 1; i < path.length; i++) {
        const a = path[i - 1], b = path[i];
        if (a[3] !== b[3] || a[3] < 0) continue;
        const g = a[3] ? map.u[a[3] - 1] : map.g, k = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1) + 1;
        for (let j = 0; j <= k; j++) {
          const p = [a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k];
          assert.ok(onFloor(p, g), `${who}: walk ${p} off the floor`);
          for (const r of g.b) assert.ok(!hits(p, r), `${who}: walk ${p} inside ${r}`);
        }
      }
    }
  }
  return map.u.length;
}

test('every plan of 1 to 130 offices, one to four raised', () => {
  let seen = 0;
  for (let n = 1; n <= 130; n++) for (let raised = 1; raised <= 4; raised++) {
    const v = (n + raised) % 3;
    seen += check(made(n, raised, SIZES[v], false), `${n} offices, ${raised} raised, sizes ${v}`, (n + raised) % 6 === 0);
  }
  assert.ok(seen > 1000);
});

test('small and large offices beside it, and raised ones that come last', () => {
  for (const n of [6, 9, 25, 60]) for (let raised = 1; raised <= 4; raised++) for (const v of [0, 1, 2]) for (const late of [false, true])
    check(made(n, raised, SIZES[v], late), `${n} offices, ${raised} raised, sizes ${v}${late ? ', last' : ''}`, true);
});

test('the nine usual offices', () => {
  for (const extra of [0, 1, 2]) {
    const ids = ['lead', 'planning', 'building', 'checking', 'writing', 'helping', 'design', 'money', 'audit'].slice(0);
    const rooms = place(ids).map((r, i) => ({ ...r, members: members(r.id === 'lead' ? 'k0' : r.id, SIZES[extra](i)) }));
    assert.equal(check({ rooms }, 'usual ' + extra, true), 1);
  }
});
