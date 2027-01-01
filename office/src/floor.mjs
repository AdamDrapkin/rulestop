// The floor: rooms on one plan around a front desk, with Alfred in the middle. It draws only what it is handed.
import { seated, standing, badge, walkLook, HEADS, PS, CLIPS } from './people.mjs';
import { gridOf as layoutOf } from './layout.mjs';
import { makeStairs } from './stairs.mjs';
import { walkMap, landingOf } from './walkmap.mjs';
import { spread, SQUARE, BACK } from './tower-room.mjs';
import { SIGNS } from './sentences.mjs';
import { cloudHead, CSS as CLOUD_CSS } from './cloud.mjs';

// rooms: [{ id, name, color, gx, gy, raised, stuck, members: [{ key, label, tag, state: 'working'|'idle', look }] }]
const DEFS = `<filter id="blur" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>
<linearGradient id="pshade" x1="0" y1="0" x2="1" y2="0"><stop id="pshade0" offset="0" stop-color="#000" stop-opacity="0"/><stop id="pshade1" offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="gpour" gradientUnits="userSpaceOnUse" x1="-900" y1="0" x2="900" y2="0"><stop id="gpour0" offset="0" stop-color="#fff" stop-opacity="0"/><stop id="gpour1" offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="pshadeF" x1="0" y1="0" x2="1" y2="0"><stop id="pshadeF0" offset="0" stop-color="#000" stop-opacity="0"/><stop id="pshadeF1" offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="pshadeW" x1="0" y1="0" x2="1" y2="0"><stop id="pshadeW0" offset="0" stop-color="#000" stop-opacity="0"/><stop id="pshadeW1" offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="castg"><stop offset="0" stop-color="#2b2236" stop-opacity=".5"/><stop offset=".6" stop-color="#2b2236" stop-opacity=".3"/><stop offset="1" stop-color="#2b2236" stop-opacity="0"/></radialGradient>
<linearGradient id="wsh" x1="0" y1="0" x2="0" y2="1"><stop id="wsh0" offset="0" stop-color="#2b2236"/><stop id="wsh1" offset="1" stop-color="#2b2236"/></linearGradient>
<radialGradient id="pool"><stop offset="0" stop-color="#ffd27a" stop-opacity=".62"/><stop offset=".55" stop-color="#ffc561" stop-opacity=".26"/><stop offset="1" stop-color="#ffc561" stop-opacity="0"/></radialGradient>
<radialGradient id="bglow"><stop offset="0" stop-color="#ffd27a" stop-opacity=".6"/><stop offset=".5" stop-color="#ffd27a" stop-opacity=".22"/><stop offset="1" stop-color="#ffd27a" stop-opacity="0"/></radialGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#ffd978" stop-opacity=".9"/><stop offset="1" stop-color="#ffd978" stop-opacity="0"/></radialGradient>`;

export function drawFloor({ rooms: input, night = false, asks = 0, counts = {}, built = 0, paths, mood = 'calm', deskRole = '' }) {
/* ---------- geometry ---------- */
const TW = 60, TH = 30;
const f1 = (n) => Math.round(n * 10) / 10;
const proj = (x, y, z = 0) => [f1((x - y) * TW / 2), f1((x + y) * TH / 2 - z)];
const pts = (a) => a.map((p) => p.join(',')).join(' ');
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const toHex = (a) => '#' + a.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
const mix = (h, o, t) => { const a = hex(h), b = hex(o); return toHex(a.map((v, i) => v * (1 - t) + b[i] * t)); };
const lighten = (h, t) => mix(h, '#ffffff', t), darken = (h, t) => mix(h, '#2a2118', t);
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\u2014/g, ', ');
const poly = (p, fill, extra = '') => `<polygon points="${pts(p)}" fill="${fill}"${extra}/>`;
const lt = (p, k) => `<polygon class="lt-${k}" points="${pts(p)}"/>`;
const face = (p, fill, k) => poly(p, fill) + lt(p, k);
function box(x0, y0, x1, y1, z0, z1, top, left, right) {
  const T = [proj(x0, y0, z1), proj(x1, y0, z1), proj(x1, y1, z1), proj(x0, y1, z1)];
  const L = [proj(x0, y1, z1), proj(x1, y1, z1), proj(x1, y1, z0), proj(x0, y1, z0)];
  const R = [proj(x1, y1, z1), proj(x1, y0, z1), proj(x1, y0, z0), proj(x1, y1, z0)];
  return face(L, left, 'l') + face(R, right, 'r') + face(T, top, 't');
}
const line = (a, b, col, w, extra = '') => `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${col}" stroke-width="${w}"${extra}/>`;
const stairs = makeStairs({ proj, pts, esc });

/* ---------- rooms, as handed in ---------- */
const TEAMS = input.map((r) => ({ id: r.id, kind: r.kind || r.id, gx: r.gx, gy: r.gy, raised: !!r.raised && !r.tower, down: !!r.raised && !!r.tower, head: r.head, tower: r.tower, color: r.color, name: esc(r.name) }));
const roster = Object.fromEntries(input.map((r) => [r.id, r.members]));
const staleOf = Object.fromEntries(input.map((r) => [r.id, !!r.stuck]));
const lookOf = (a, t) => a?.look || t.head || HEADS[t.kind];

/* ---------- layout ---------- */
const DS = 2.4;
// every room is as far from the desk as the biggest one needs
const lay = Object.fromEntries(TEAMS.map((t) => [t.id, t.tower ? { c: 1, r: 1, N: SQUARE } : layoutOf(roster[t.id].length)]));
const maxN = Math.max(5.5, ...Object.values(lay).map((l) => l.N));
const S = Math.max(7.5, maxN + 2), RAISE = 36, hubR = 2.3;
// where a row or column of the grid stands. A laid-out floor gives each one the width of its own biggest room, so a
// crowded office pushes apart only the line it stands in; the usual nine keep one even step
const lines = (k) => {
  const wide = (g) => Math.max(7.5, ...TEAMS.filter((t) => t[k] === g).map((t) => lay[t.id].N + 2));
  return (g) => { if (!paths) return g * S; let at = 0; for (let i = 0; i < Math.abs(g); i++) at += (wide(Math.sign(g) * i) + wide(Math.sign(g) * (i + 1))) / 2; return Math.sign(g) * at; };
};
let atX = lines('gx'), atY = lines('gy');
// a raised office that grew into a building stands on the ground; its walkway goes by the free place beside it
const downWays = TEAMS.filter((t) => t.down).flatMap((t) => {
  const tx = t.gx - Math.sign(t.gx), ty = t.gy - Math.sign(t.gy), beside = t.gx * t.gy > 0 ? [t.gx, ty] : [tx, t.gy];
  return [[[t.gx, t.gy], beside], [beside, [tx, ty]]];
});
const T = Object.fromEntries(TEAMS.map((t) => [t.id, t]));
const wp = (t, u, v, z = 0) => proj(t.cx - t.N / 2 + u, t.cy - t.N / 2 + v, z);
const scr = (t, u, v, z = 0) => wp(t, u, v, z + t.lift); // world screen point of a room-local tile
// walkways join whatever rooms stand next to each other, and the front desk to the four rooms beside it
const at = new Map(TEAMS.filter((t) => !t.raised).map((t) => [t.gx + ',' + t.gy, t.id]));
at.set('0,0', 'hub');
const walkPairs = [];
if (!paths) for (const [k, id] of at) { const [x, y] = k.split(',').map(Number); for (const [dx, dy] of [[1, 0], [0, 1]]) { const o = at.get(x + dx + ',' + (y + dy)); if (o) walkPairs.push(id === 'hub' || o !== 'hub' ? [id, o] : [o, id]); } }
// a laid-out floor says where its walkways run, from place to place; a place with no room is a bit of hall
for (const [a, b] of [...(paths || []), ...downWays]) walkPairs.push([a, b].map((p) => at.get(String(p)) || String(p)));
// buildings need room behind them: the lines of the grid move apart
if (TEAMS.some((t) => t.tower)) [atX, atY] = spread(TEAMS.map((t) => ({ ...t, N: lay[t.id].N })), atX, atY, walkPairs);
for (const t of TEAMS) { t.cx = atX(t.gx); t.cy = atY(t.gy); t.N = lay[t.id].N; t.lift = t.raised ? RAISE : 3; t.working = roster[t.id].filter((a) => a.state === 'working').length; t.stale = staleOf[t.id]; }
const G = (id) => { if (id === 'hub') return { gx: 0, gy: 0, cx: 0, cy: 0, r: hubR }; if (T[id]) return { ...T[id], r: T[id].N / 2 }; const [gx, gy] = id.split(',').map(Number); return { gx, gy, cx: atX(gx), cy: atY(gy), r: 0.4 }; };
const bounds = [1e9, 1e9, -1e9, -1e9];
const bAdd = (p) => { bounds[0] = Math.min(bounds[0], p[0]); bounds[1] = Math.min(bounds[1], p[1]); bounds[2] = Math.max(bounds[2], p[0]); bounds[3] = Math.max(bounds[3], p[1]); };

/* ---------- the stairs up to the raised room ---------- */
const stairsOf = TEAMS.filter((t) => t.raised).map((V) => {
  // the floor's own middle: further floors stand to the right of the first
  const mid = Math.round(V.gx / 18) * 18, fx = V.gx < mid ? 1 : -1, fy = V.gy < 0 ? 1 : -1, K = 0.62;
  const to = !paths ? T.lead : TEAMS.find((t) => !t.raised && t.gx === V.gx + fx && t.gy === V.gy + fy)
    || { cx: atX(V.gx + fx), cy: atY(V.gy + fy), N: 5.5, gx: V.gx + fx, gy: V.gy + fy };
  if (!to) return null;
  // worked out as if the raised room stood at the back, then turned about the room the stairs come down to
  const real = V, M = { cx: to.cx, cy: to.cy, N: to.N };
  V = { cx: M.cx + fx * (real.cx - M.cx), cy: M.cy + fy * (real.cy - M.cy), N: real.N };
  const A = { id: 'right', p0: [V.cx + V.N / 2, V.cy], p1: [M.cx, M.cy - M.N / 2 - 1.0] };
  A.c0 = [A.p0[0] + K * (A.p1[0] - A.p0[0]), A.p0[1]]; A.c1 = [A.p1[0], A.p1[1] - K * (A.p1[1] - A.p0[1])];
  const B = { id: 'left', p0: [V.cx, V.cy + V.N / 2], p1: [M.cx - M.N / 2 - 1.0, M.cy] };
  B.c0 = [B.p0[0], B.p0[1] + K * (B.p1[1] - B.p0[1])]; B.c1 = [B.p1[0] - K * (B.p1[0] - B.p0[0]), B.p1[1]];
  const at = (q, t) => { const u = 1 - t; return [0, 1].map((k) => u * u * u * q.p0[k] + 3 * u * u * t * q.c0[k] + 3 * u * t * t * q.c1[k] + t * t * t * q.p1[k]); };
  const turn = (p) => [M.cx + fx * (p[0] - M.cx), M.cy + fy * (p[1] - M.cy)];
  // one stair on each side of the raised office with nothing beside it (the layout always leaves one free)
  const free = (x, y) => !TEAMS.some((t) => !t.raised && t.gx === x && t.gy === y);
  const sides = [free(real.gx + fx, real.gy) && A, free(real.gx, real.gy + fy) && B].filter(Boolean);
  const both = sides.length ? sides : [A];
  for (const q of both) for (const k of ['p0', 'p1', 'c0', 'c1']) q[k] = turn(q[k]);
  for (const q of both) { let L = 0, last = q.p0; for (let i = 1; i <= 40; i++) { const p = at(q, i / 40); L += Math.hypot(p[0] - last[0], p[1] - last[1]); last = p; } Object.assign(q, { raise: RAISE, w: 0.7, n: Math.max(10, Math.round(L / 0.55)) }); }
  return { both, at, room: real, to, fx, fy, turn };
}).filter(Boolean);

/* ---------- slab ---------- */
const hull = (p) => { p = [...p].sort((a, b) => a[0] - b[0] || a[1] - b[1]); const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); const half = (l) => { const h = []; for (const q of l) { while (h.length > 1 && cr(h.at(-2), h.at(-1), q) <= 0) h.pop(); h.push(q); } h.pop(); return h; }; return [...half(p), ...half([...p].reverse())]; };
const slabTiles = (() => {
  const h = maxN / 2 + 1.5, P = [], square = (x, y, r) => { for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) P.push([x + a * r, y + b * r]); };
  square(0, 0, hubR + 2);
  for (const t of TEAMS) square(t.cx, t.cy, t.raised ? maxN / 2 + 2.5 : h);
  for (const s of stairsOf) for (const q of s.both) for (let i = 0; i <= 20; i++) { const p = s.at(q, i / 20); square(p[0], p[1], 1.5); }
  for (const id of walkPairs.flat()) if (id !== 'hub' && !T[id]) square(G(id).cx, G(id).cy, 2);
  return hull(P);
})();
const slab = (() => {
  const top = slabTiles.map((p) => proj(p[0], p[1], 0)); 
  const xs = top.map((p) => p[0]), ys = top.map((p) => p[1]), mx = (Math.min(...xs) + Math.max(...xs)) / 2, my = (Math.min(...ys) + Math.max(...ys)) / 2;
  let o = `<ellipse cx="${f1(mx + 10)}" cy="${f1(my + 26 + 22)}" rx="${f1((Math.max(...xs) - Math.min(...xs)) / 2.15)}" ry="${f1((Math.max(...ys) - Math.min(...ys)) / 2.15)}" fill="rgba(8,9,30,.45)" filter="url(#blur)"/>`;
  const c = slabTiles.reduce((s, p) => [s[0] + p[0] / slabTiles.length, s[1] + p[1] / slabTiles.length], [0, 0]);
  slabTiles.forEach((a, i) => {
    const b = slabTiles[(i + 1) % slabTiles.length]; let nx = b[1] - a[1], ny = a[0] - b[0];
    if (nx * ((a[0] + b[0]) / 2 - c[0]) + ny * ((a[1] + b[1]) / 2 - c[1]) < 0) { nx = -nx; ny = -ny; }
    if (nx + ny <= 0.001) return;
    const q = [proj(a[0], a[1], 0), proj(b[0], b[1], 0), proj(b[0], b[1], -22), proj(a[0], a[1], -22)];
    o += ny >= nx ? face(q, '#9C9488', 'l') : face(q, '#857D72', 'r');
  });
  return o + poly(top, '#D6D0C6') + poly(top, 'url(#p-stone)') + lt(top, 't');
})();

/* ---------- corridors: the walk strips' geometry, 2 tiles wide, carpet ---------- */
const corridors = walkPairs.map(([a, b]) => {
  const A = G(a), B = G(b), cA = [A.cx, A.cy], cB = [B.cx, B.cy], along = A.gx === B.gx ? 1 : 0;
  const lo = Math.min(cA[along], cB[along]), hi = Math.max(cA[along], cB[along]), rLo = cA[along] < cB[along] ? A.r : B.r, rHi = cA[along] < cB[along] ? B.r : A.r;
  const s = lo + rLo - 0.6, e = hi - rHi + 0.6, m = along ? A.cx : A.cy;
  const P = (along_, across) => (along ? proj(across, along_) : proj(along_, across));
  const q = [P(s, m - 1), P(e, m - 1), P(e, m + 1), P(s, m + 1)];
  return poly(q, '#5A5F8F') + [m - 0.84, m + 0.84].map((k) => line(P(s, k), P(e, k), '#474B78', 2.6)).join('') + lt(q, 'f');
}).join('');

/* ---------- room objects: everything stands on a desk, the floor or a stand ---------- */
const GEO = { props: [], doors: [], stairs: [], rooms: {} };
// foot: [u0,v0,u1,v1] room tiles; h: height above the floor
const prop = (t, name, on, foot, h, body) => { GEO.props.push({ room: t.id, name, on, foot, h }); return `<g class="prop" data-prop="${name}" data-on="${on}">${body}</g>`; };
const onR = (t, u, z, v = 0.55) => wp(t, u, v, z);
const lbox = (t, u0, v0, u1, v1, z0, z1, col) => box(t.cx - t.N / 2 + u0, t.cy - t.N / 2 + v0, t.cx - t.N / 2 + u1, t.cy - t.N / 2 + v1, z0, z1, col, darken(col, 0.12), darken(col, 0.24));
const flat = (p, fill, stroke = 'none', sw = 0) => `<polygon points="${pts(p)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linejoin="round"/>`;
const rpanel = (t, a0, a1, z0, z1, fill, v, stroke, sw) => flat([onR(t, a0, z1, v), onR(t, a1, z1, v), onR(t, a1, z0, v), onR(t, a0, z0, v)], fill, stroke, sw);
const lpanel = (t, a0, a1, z0, z1, fill, u, stroke, sw) => flat([wp(t, u, a0, z1), wp(t, u, a1, z1), wp(t, u, a1, z0), wp(t, u, a0, z0)], fill, stroke, sw);
const sheet = (t, a, z, w, h, fill, v) => rpanel(t, a, a + w, z, z + h, fill, v, '#b9ae98', 0.6);
const shade = (t, u0, v0, u1, v1) => flat([wp(t, u0, v0), wp(t, u1 + 0.18, v0), wp(t, u1 + 0.18, v1 + 0.18), wp(t, u0, v1 + 0.18)], 'rgba(50,30,12,.20)');
const BOOKS = ['#c9a0a0', '#a9b8d6', '#d8c28a', '#a8c9b0', '#c7b0d6'];
const tasksBy = { backlog: 0, progress: counts.running || 0, done: counts.done || 0 };
// a board on two legs, 0.35 tile in front of the back-right wall
const stand = (t, name, fill, edge, inside) => {
  const u0 = t.N - 2.0, u1 = t.N - 0.5, v = 0.55;
  return prop(t, name, 'wall-stand', [u0, v - 0.1, u1, v + 0.1], 40, shade(t, u0 + 0.1, v - 0.08, u1 - 0.1, v + 0.02)
    + [u0 + 0.18, u1 - 0.18].map((u) => line(wp(t, u, v, 10), wp(t, u, v, 0), '#6b5540', 2.6) + line(wp(t, u, v - 0.14, 0), wp(t, u, v + 0.2, 0), '#6b5540', 2.6)).join('')
    + rpanel(t, u0, u1, 8, 38, fill, v, edge, 2.2) + inside(u0, v));
};
// open shelving, 0.35 deep and 40 high, in the clear stretch of the back-left wall
const rack = (t, name, fill) => {
  const v0 = t.N / 2 + 0.75, v1 = t.N - 0.35, u0 = 0.22, u1 = 0.57, wood = '#a9855a';
  let o = shade(t, u0, v0, u1, v1) + lpanel(t, v0, v1, 0, 40, '#8A6A45', u0) + lbox(t, u0, v0, u1, v0 + 0.08, 0, 40, wood);
  for (const z of [3, 15, 27]) o += lbox(t, u0, v0, u1, v1, z - 2, z, '#B99A69');
  o += fill(v0 + 0.14, v1 - 0.14, u1 - 0.05) + lbox(t, u0, v1 - 0.08, u1, v1, 0, 40, wood) + lbox(t, u0, v0, u1, v1, 38, 40, '#C9A46E');
  return prop(t, name, 'floor', [u0, v0, u1, v1], 40, o);
};
const props = {
  lead(t) {
    let o = stand(t, 'duty-board', '#2F3350', '#C9B48E', (u0, v) => TEAMS.filter((r) => r.raised ? Math.abs(r.gx) === 2 : Math.abs(r.gx) < 2 && Math.abs(r.gy) < 2).map((r) => { const gx = r.raised ? Math.sign(r.gx) * 1.6 : r.gx, gy = r.raised ? Math.sign(r.gy) * 1.6 : r.gy; const c = onR(t, u0 + 0.75 + (gx - gy) * 0.25, 22, v), y = f1(c[1] + (gx + gy) * 3.8 + 2);
      return r.working ? `<circle cx="${c[0]}" cy="${y}" r="2.4" fill="${r.color}" stroke="#fff" stroke-width=".8"/>` : `<circle cx="${c[0]}" cy="${y}" r="2.4" fill="none" stroke="${lighten(r.color, .35)}" stroke-width="1.2"/>`; }).join(''));
    const v = t.N - 1.0, b = wp(t, 0.55, v), y = b[1] - 30;
    o += prop(t, 'shift-sign', 'floor', [0.35, v - 0.2, 0.75, v + 0.2], 40, `<ellipse cx="${b[0]}" cy="${b[1]}" rx="9" ry="4" fill="#5b5f6b"/>` + line(b, [b[0], y], '#8d9097', 3) + (night
      ? `<circle cx="${b[0]}" cy="${y - 7}" r="9" fill="#2F3350"/><path d="M${b[0] + 1},${y - 14} a7,7 0 1 0 6,9 a6,6 0 0 1 -6,-9z" fill="#C9D4FF"/>`
      : `<circle cx="${b[0]}" cy="${y - 7}" r="8" fill="#FFD978"/>`));
    return o;
  },
  planning(t) {
    return stand(t, 'planning-board', '#FBF8F1', '#C9B48E', (u0, v) => {
      let o = [0.5, 1.0].map((k) => line(onR(t, u0 + k, 10, v), onR(t, u0 + k, 36, v), '#D9D2C4', 1.2)).join('');
      [['backlog', '#F6BD4B'], ['progress', '#86E0A8'], ['done', '#C9CCD6']].forEach(([k, col], i) => { for (let j = 0; j < Math.min(4, tasksBy[k]); j++) o += sheet(t, u0 + 0.08 + i * 0.5, 30 - j * 6, 0.34, 4.6, col, v); });
      const p = onR(t, u0 + 1.42, 38, v); o += `<path d="M${p[0]},${p[1]} v-7 l9,3 l-9,3" fill="#d19a2f" stroke="#8a6418" stroke-width=".8"/>`;
      return o;
    });
  },
  building(t) {
    let o = rack(t, 'shelf-rack', () => '');
    const u = t.N - 1.7, v = 0.4, h = wp(t, u + 0.35, v + 0.3, 14), hat = wp(t, u + 0.92, v + 0.32, 13);
    o += prop(t, 'workbench', 'floor', [u, v, u + 1.2, v + 0.6], 12, shade(t, u, v, u + 1.2, v + 0.6) + lbox(t, u, v, u + 0.1, v + 0.6, 0, 10, '#8a6a45') + lbox(t, u + 1.1, v, u + 1.2, v + 0.6, 0, 10, '#8a6a45') + lbox(t, u, v, u + 1.2, v + 0.6, 9, 12, '#C9A46E')
      + line([h[0] - 7, h[1] - 1], [h[0] + 7, h[1] + 3], '#8a5a2e', 2.4) + `<rect x="${h[0] + 4}" y="${h[1] - 1}" width="7" height="5" rx="1" fill="#6B7280" transform="rotate(15 ${h[0] + 7} ${h[1] + 2})"/>`
      + `<path d="M${hat[0] - 6},${hat[1]} Q${hat[0] - 6},${hat[1] - 9} ${hat[0]},${hat[1] - 9} Q${hat[0] + 6},${hat[1] - 9} ${hat[0] + 6},${hat[1]}Z" fill="#eab920"/><ellipse cx="${hat[0]}" cy="${hat[1]}" rx="8" ry="2.4" fill="#cf9e15"/>`);
    return o;
  },
  checking(t) {
    const v0 = t.N - 1.5, v1 = t.N - 0.5;
    let o = shade(t, 0.3, v0, 0.95, v1) + lbox(t, 0.3, v0, 0.95, v1, 0, 11, '#E9E3D8');
    for (const [v, col] of [[v0 + 0.08, '#86E0A8'], [v0 + 0.55, '#FF9A8A']]) o += flat([wp(t, 0.4, v, 11.5), wp(t, 0.85, v, 11.5), wp(t, 0.85, v + 0.36, 11.5), wp(t, 0.4, v + 0.36, 11.5)], '#cfc8ba', col, 2);
    const a = wp(t, 0.4, v0 + 0.5, 11), e = [a[0], a[1] - 22];
    o += line(a, e, '#2f6b7d', 2) + line(e, [e[0] + 9, e[1] - 4], '#2f6b7d', 2) + `<circle cx="${e[0] + 12}" cy="${e[1] - 3}" r="5.5" fill="#dbe5ff" stroke="#4F8FA3" stroke-width="2.2"/>`;
    return prop(t, 'inspection-table', 'floor', [0.3, v0, 0.95, v1], 34, o);
  },
  writing(t) {
    const u0 = t.N - 2.0, u1 = t.N - 0.5, v0 = 0.25, v1 = 0.6, wood = '#B9A98F';
    let o = shade(t, u0, v0, u1, v1) + rpanel(t, u0, u1, 0, 40, '#8f7c5e', v0 + 0.05) ;
    for (const z of [8, 19, 30]) o += lbox(t, u0, v0, u1, v1, z - 1.5, z, wood);
    for (const u of [u0 + 0.48, u0 + 0.97]) o += lbox(t, u, v1 - 0.05, u + 0.05, v1, 0, 40, wood);
    for (const u of [u0, u1 - 0.07]) o += lbox(t, u, v0, u + 0.07, v1, 0, 40, wood);
    o += lbox(t, u0, v0, u1, v1, 39, 41, '#d8c9a8');
    return prop(t, 'pigeonholes', 'floor', [u0, v0, u1, v1], 40, o);
  },
  helping(t) {
    let o = rack(t, 'shelves', (a0, a1, u) => { let s = ''; const w = (a1 - a0) / 6; for (let i = 0; i < 18; i++) { const r = Math.floor(i / 6), v = a0 + (i % 6) * w; s += lpanel(t, v, v + w * 0.7, 3 + r * 12, 3 + r * 12 + 8 + (i % 3), BOOKS[i % 5], u); } return s; });
    const u = t.N - 1.6, v = 0.4; let c = shade(t, u, v, u + 0.9, v + 0.5) + lbox(t, u, v, u + 0.9, v + 0.5, 3, 12, '#B9A98F');
    for (let i = 0; i < 3; i++) c += lbox(t, u + 0.12 + i * 0.24, v + 0.08, u + 0.28 + i * 0.24, v + 0.42, 12, 19 - i, BOOKS[i]);
    for (const du of [0.08, 0.82]) { const p = wp(t, u + du, v + 0.5, 1.5); c += `<circle cx="${p[0]}" cy="${p[1]}" r="2.4" fill="#2b2f3a"/>`; }
    return o + prop(t, 'cart', 'floor', [u, v, u + 0.9, v + 0.5], 19, c);
  },
  design(t) {
    const v = t.N - 1.0, a = wp(t, 0.6, v - 0.45), b = wp(t, 0.6, v + 0.35), m = wp(t, 0.6, v, 0), k = wp(t, 0.3, v);
    let o = line(k, [m[0], m[1] - 34], '#6b5540', 2) + line(a, [m[0] + 4, m[1] - 36], '#8A6A45', 2.4) + line(b, [m[0] - 4, m[1] - 36], '#8A6A45', 2.4) + `<rect x="${m[0] - 10}" y="${m[1] - 40}" width="20" height="25" rx="1" fill="#FFFDF8" stroke="#8A6A45" stroke-width="1.4"/>`;
    for (let i = 0; i < 3; i++) o += `<rect x="${m[0] - 7}" y="${m[1] - 35 + i * 6}" width="${i === 2 ? 8 : 14}" height="2" fill="#a9a59b"/>`;
    if (t.working) o += `<circle cx="${m[0] + 1}" cy="${m[1] - 29}" r="7" fill="none" stroke="#c0392b" stroke-width="1.6"/>`;
    const u = t.N - 1.7;
    return prop(t, 'easel', 'floor', [0.3, v - 0.45, 0.75, v + 0.4], 40, o) + prop(t, 'light-table', 'floor', [u, 0.35, u + 1.2, 1.1], 12, shade(t, u, 0.35, u + 1.2, 1.1) + lbox(t, u, 0.35, u + 1.2, 1.1, 0, 12, '#B9A98F') + flat([wp(t, u + 0.1, 0.45, 12.5), wp(t, u + 1.1, 0.45, 12.5), wp(t, u + 1.1, 1.0, 12.5), wp(t, u + 0.1, 1.0, 12.5)], t.working ? '#FFF7D6' : '#D9D4C8'));
  },
  money(t) {
    let o = stand(t, 'meter-board', '#2F3350', '#C9B48E', (u0, v) => [0.25, 0.85].map((da) => rpanel(t, u0 + da, u0 + da + 0.36, 12, 34, '#4d5274', v)).join(''));
    const v0 = t.N - 1.3, v1 = t.N - 0.55, c = wp(t, 1.0, (v0 + v1) / 2, 10);
    return o + prop(t, 'safe', 'floor', [0.3, v0, 1.0, v1], 20, shade(t, 0.3, v0, 1.0, v1) + lbox(t, 0.3, v0, 1.0, v1, 0, 20, '#6B7280') + `<circle cx="${c[0]}" cy="${c[1]}" r="3.6" fill="#c4c9d3"/><circle cx="${c[0]}" cy="${c[1]}" r="1.2" fill="#2F3350"/>`);
  },
  audit(t) {
    const v = t.N - 1.0, b = wp(t, 0.6, v), last = ''; let o = `<ellipse cx="${b[0]}" cy="${b[1]}" rx="9" ry="4" fill="#3d3450"/>` + line(b, [b[0], b[1] - 24], '#6B5A8E', 3) + `<rect x="${b[0] - 7}" y="${b[1] - 56}" width="14" height="34" rx="6" fill="#2F3350"/>`;
    [['GO', '#86E0A8'], ['HOLD', '#F6BD4B'], ['NO', '#FF9A8A']].forEach(([k, col], i) => { const y = b[1] - 49 + i * 10; o += last === k ? `<circle cx="${b[0]}" cy="${y}" r="4" fill="${col}"/>` : `<circle cx="${b[0]}" cy="${y}" r="3.4" fill="none" stroke="${col}" stroke-width="1.2"/>`; });
    return prop(t, 'signal-post', 'floor', [0.4, v - 0.2, 0.8, v + 0.2], 56, o);
  },
};

/* ---------- the one thing on each desk: at most 9 x 12 before PS, bottom centre at 0,0 ---------- */
const R = (x, y, w, h, f, r = 1) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"/>`;
const E = (x, y, rx, ry, f) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}"/>`;
const THING = {
  lead: () => R(-4.5, -4, 5, 4, '#2f4a6b') + R(-4.5, -5, 5, 1.4, '#f4efe6', .4) + R(.8, -6.5, 3.4, 6.5, '#f4efe6'),
  planning: () => R(-4.5, -4.5, 5.6, 4.5, '#f4efe6', .6) + R(-4.5, -3, 5.6, .8, '#c9bfa8', 0) + R(-3, -5.6, 2.6, 1.6, '#4a4a52', .4) + R(1.6, -6, 2.8, 6, '#c8683f') + R(2, -10, .9, 4.4, '#3f6fb0', .3) + R(3.2, -9, .9, 3.4, '#d1a02f', .3),
  building: () => E(0, -3.5, 3.6, 3.6, '#eab920') + E(0, -3.5, 1.4, 1.4, '#6b5a20') + R(1.6, -1.4, 2.8, 1.4, '#c9ccd6', .2),
  checking: () => R(-4.5, -3, 9, 3, '#3a3f4d') + E(0, -3, 3, 1, '#b3323f') + R(-2, -7, 4, 4, '#c0392b') + E(0, -8.6, 2.6, 2.2, '#8a5a2e'),
  writing: () => R(-3, -7, 6, 7, '#e2a43a', 2) + R(-3.4, -8.6, 6.8, 2, '#8a5e32', .8) + R(-2, -5, 4, 3, '#f4ecd8', .6) + `<path d="M1,-8.6 L4,-11.6" stroke="#9a6b3c" stroke-width="1.2" stroke-linecap="round"/>`,
  helping: () => R(-4.5, -2.6, 9, 2.6, '#6a55a8', .4) + R(-4, -5.2, 8, 2.6, '#c0644a', .4) + R(-4.4, -7.8, 8.4, 2.6, '#3f9a72', .4) + R(1, -10, 1.6, 2.4, '#fff7d6', 0),
  design: () => `<path d="M-2,0 Q-3.4,-4 -1.2,-7 H1.2 Q3.4,-4 2,0 Z" fill="#c4d3e4"/><path d="M0,-6 V-9.6" stroke="#4f8a4f" stroke-width="1"/>` + E(0, -10, 2.4, 2, '#c0394f'),
  money: () => E(-.3, -3.6, 4, 3, '#eeaabb') + E(3.6, -3.2, 1.2, 1.4, '#d97f9a') + R(-3, -1.4, 1.4, 1.4, '#d98aa0', .2) + R(1, -1.4, 1.4, 1.4, '#d98aa0', .2) + `<path d="M-1,-6 l1,-2 l1.8,1.6z" fill="#d97f9a"/>` + R(-1.8, -6.8, 2.8, .9, '#9a4a60', .4),
  audit: () => E(-1.2, -1.6, 3, 1.6, '#4a2f22') + `<path d="M-1,-4 L4.5,-1.2" stroke="#8a6444" stroke-width="1.5" stroke-linecap="round"/>` + `<g transform="rotate(27 -1.6 -4.6)">${R(-4.2, -6.6, 5.2, 4, '#6a4631')}</g>`,
};
const thing = (t, x, y, key) => { const [X, Y] = proj(x, y, DZ); GEO.props.push({ room: t.id, name: 'thing-' + key, on: 'desk' }); return `<g class="prop thing" data-prop="thing" data-on="desk" transform="translate(${X},${Y}) scale(${PS})">${THING[key]()}</g>`; };

/* ---------- desks: everyone sits behind the desk, facing us ---------- */
const SCREEN = { need: ['#FFD27A', '#F2AE2B', '#C98A12'], error: ['#FF8D7A', '#E5533D', '#B83A27'], stopped: ['#DDE0E8', '#B9BECB', '#969BAB'], silent: ['#F7B27A', '#E58436', '#BC641F'], done: ['#B4ECC9', '#6FD098', '#4BAC76'] };
const atWork = (a) => a.state === 'working' || a.sign === 'silent';
const roleTags = [], taskTags = [], awayTags = [], signTags = [], deskSpots = [], DZ = 14, HW = 0.8, HD = 0.42, OAK = '#DDB374';
const oakBox = (x0, y0, x1, y1, z0, z1, lit) => { const s = box(x0, y0, x1, y1, z0, z1, OAK, darken(OAK, .12), darken(OAK, .22)); return lit ? s.replace(/<polygon class="lt-[lrt]"[^>]*\/>/g, '') : s; };
const chair = (x, y) => { const [X, Y] = proj(x, y), c = '#6b6f86', d = '#585c72'; return `<g class="chair">${line([X - 9, Y + 2], [X + 9, Y - 3], '#3a3d4d', 3)}${line([X - 8, Y - 4], [X + 8, Y + 3], '#3a3d4d', 3)}${line([X, Y], [X, Y - 10], '#3a3d4d', 3.6)}${box(x - 0.3, y - 0.24, x + 0.3, y + 0.24, 9, 13, '#7b7f96', '#62667c', '#51556a')}<g transform="translate(${X},${Y - 3}) scale(${PS})"><path d="M-7,-8 V-22 M7,-8 V-22" stroke="#3a3d4d" stroke-width="2.2"/><rect x="-10.5" y="-30" width="21" height="13" rx="5" fill="${c}"/><path d="M3,-30 H5.5 Q10.5,-30 10.5,-25 V-22 Q10.5,-17 5.5,-17 H3 Z" fill="${d}"/><path d="M-12,-14 v5 M12,-14 v5" stroke="#3a3d4d" stroke-width="2.6" stroke-linecap="round"/></g></g>`; };
// papers for what ended at this desk, one sheet over the other; a refusal has a red bar
const sheets = (list, x, y) => (list || []).map((p, i) => { const [X, Y] = proj(x + 0.3, y + 0.18, DZ); return `<g data-paper="${esc(p.card)}"${p.refused ? ' data-refused' : ''} data-card="${esc(p.card)}" role="button" tabindex="0" aria-label="${esc(p.says)}" transform="translate(${X},${Y - i * 3})" style="cursor:pointer"><title>${esc(p.says)}</title><path d="M-13,0 L0,-7 L13,0 L0,7 Z" fill="#FFFDF8" stroke="#1E1B16" stroke-width="1.2" stroke-linejoin="round"/><path d="M-6,0 L2,-4 M-2,2.5 L6,-1.5" stroke="${p.refused ? '#C2341F' : '#9a958a'}" stroke-width="${p.refused ? 2.6 : 1.2}" fill="none"/></g>`; }).join('');
function station(t, x, y, a, L, isHead, no, away) { // away: a lead's desk without the figure
  const st = a ? a.state : 'done', working = st === 'working', done = st === 'done';
  const py = y - 0.62, [PX, PY] = proj(x, py);
  deskSpots.push({ room: t.id, key: a?.key, x, y });
  const desk = `<g class="desk">${oakBox(x - HW, y - HD, x + HW, y + HD, 0, DZ, true)}</g>`;
  const kb = `<g class="kb">${box(x - 0.05, y - 0.36, x + 0.6, y - 0.06, DZ, DZ + 1.6, '#e9e3d8', '#cfc8ba', '#bdb5a5')}</g>`;
  // screen seen from behind, on the front edge, left of the keyboard
  const sx0 = x - 0.76, sx1 = x - 0.06, sy = y + 0.24, z0 = DZ + 5, z1 = DZ + 21;
  let screen = line(proj((sx0 + sx1) / 2, sy, DZ), proj((sx0 + sx1) / 2, sy, z0 + 2), '#3a3d4d', 3.4) + box((sx0 + sx1) / 2 - 0.16, sy - 0.08, (sx0 + sx1) / 2 + 0.16, sy + 0.1, DZ, DZ + 1.4, '#3a3d4d', '#33364a', '#2b2e40')
    + (a?.sign ? `<g class="scr" data-screen="${a.sign}">${box(sx0, sy - 0.06, sx1, sy, z0, z1, ...SCREEN[a.sign])}</g>` : box(sx0, sy - 0.06, sx1, sy, z0, z1, '#6a6f82', '#4A4E5E', '#3c4050'));
  if (working && !a.sign) screen += `<polyline points="${pts([proj(sx0, sy - 0.06, z1), proj(sx1, sy - 0.06, z1), proj(sx1, sy, z1), proj(sx1, sy, z0)])}" fill="none" stroke="#FFE7A0" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`;
  if (t.kind === 'checking' && isHead) { const [mx, my] = proj((sx0 + sx1) / 2, sy + 0.01, (z0 + z1) / 2); screen += E(mx, my, 2.6, 2.6, '#e0654f') + R(mx - .4, my - 2.6, .8, 5.2, '#26323a', 0); }
  let person = '', arms = '';
  if (t.id === 'lead') L = { ...L, mouth: true };
  if (!done && !away) {
    const hands = working ? [proj(x + 0.14, y - 0.22, DZ + 2.4), proj(x + 0.42, y - 0.2, DZ + 2.4)] : [proj(x - 0.12, y - 0.22, DZ + 1)];
    const s = seated(PX, PY, L, { working, hands, mug: true, n: no });
    person = s.body; arms = s.arms;
    if (a.cloud) arms = arms.replace(/<\/g>$/, `${cloudHead(a.senior)}</g>`);
    const [hx, hy] = [PX, PY - 38 * PS];
    if (!a.sign) taskTags.push({ room: t.id, x: hx, y: hy - 18 - t.lift - (a.senior ? 12 : 0), n: no, working, unsure: a.unsure, text: '#' + no + ' ' + a.tag });
  }
  if (away && atWork(a)) awayTags.push({ room: t.id, x: proj(x, y + HD)[0], y: proj(x, y + HD)[1] + 6 - t.lift, text: `${/^Main lead \d+/.exec(a.who)?.[0] || (a.key.startsWith(':main#') ? 'Another session' : 'Another lead')}, ${a.sign === 'silent' ? 'stuck' : 'working'}` });
  // without the figure the number stays, on the front of the desk
  let plate = '';
  if (away && !done) { const [bx, by] = proj(x, y + HD, DZ / 2); plate = `<g transform="translate(${bx},${by}) scale(${PS})">${badge(no, -5, -5)}</g>`; }
  if (a?.role && !away) roleTags.push({ room: t.id, x: PX, y: PY - 38 * PS - 9 - t.lift - (a.senior ? 14 : 0), text: (a.who.length > 20 ? a.who.slice(0, 19) + '…' : a.who) + ' · ' + a.role });
  // the sign stands where the head is, or was
  if (a?.sign) signTags.push({ room: t.id, key: a.key, who: a.who, sign: a.sign, label: a.label, x: PX, y: PY - 38 * PS - 16 - t.lift, n: no });
  // nobody can see whether this one works: a card with a question mark stands on the desk, a shape and not a colour
  let sign = '';
  if (a?.unsure) {
    const [qx, qy] = proj(x + 0.34, y + 0.22, DZ);
    sign = `<g class="unsure" role="img" aria-label="Can't tell right now" transform="translate(${qx},${qy})"><title>Can't tell right now</title><path d="M-9,0 V-22 H9 V0 Z" fill="#FFFDF8" stroke="#1E1B16" stroke-width="2" stroke-linejoin="round"/><text y="-5.5" text-anchor="middle" font-size="17" font-weight="800" fill="#1E1B16">?</text></g>`;
  }
  const pool = working ? `<ellipse class="pool"${t.id === 'lead' ? ' clip-path="url(#norug)"' : ''} cx="${proj(x, y + 0.2)[0]}" cy="${proj(x, y + 0.2)[1]}" rx="90" ry="44"/>` : '';
  const glow = working ? `<circle class="lamp" cx="${PX - 10}" cy="${PY - 30}" r="36" fill="url(#glow)"/>` : '';
  const [cx, cy] = proj(x, y);
  const id = a ? esc(a.key) : t.id + '-empty';
  return `<g class="${isHead ? 'ndesk ' : ''}agent ${st}${a?.cloud ? ' incloud' : ''}" data-agent-id="${id}" data-state="${st}"${t.id === 'lead' && a && a.key !== ':main' ? ' data-lead' : ''}>${pool}<g clip-path="url(#wclip${TEAMS.indexOf(t)})"><ellipse class="cast" cx="${cx}" cy="${cy + 3}" rx="34" ry="11" style="--r:34"/></g>${chair(x, done || away ? y - 0.5 : py - 0.05)}${glow}${person}${desk}${plate}${done ? '' : kb}${screen}${isHead ? thing(t, x + 0.68, y + 0.2, t.kind) : ''}${arms}${sheets(a?.papers, x, y)}${sign}</g>`;
}
/* ---------- rooms ---------- */
const CAP = '#F4EFE6';
const nbrs = (t) => walkPairs.map(([a, b]) => (a === t.id ? b : b === t.id ? a : null)).filter(Boolean).map((o) => [Math.sign(G(o).gx - t.gx), Math.sign(G(o).gy - t.gy)]);
function walls(t) {
  const col = t.color, rf = lighten(col, .50), lf = lighten(col, .38);
  // a back wall opens where a stair lands beside it, or arrives at a raised office from that side
  const has = (dx, dy) => stairsOf.some((s) => s.both.some((q) => (s.to === t && (q.id === 'right' ? !dx && dy === -s.fy : !dy && dx === -s.fx)) || (s.room === t && (q.id === 'right' ? !dy && dx === s.fx : !dx && dy === s.fy)))) || nbrs(t).some(([x, y]) => x === dx && y === dy);
  const segs = (door) => (door ? [[0, t.N / 2 - 0.7], [t.N / 2 + 0.7, t.N]] : [[0, t.N]]);
  const X = t.cx - t.N / 2, Y = t.cy - t.N / 2;
  const wall = (x0, y0, x1, y1, lc, rc) => box(x0, y0, x1, y1, 0, 18, CAP, lc, rc);
  let o = poly([wp(t, 0.2, 0.2), wp(t, t.N, 0.2), wp(t, t.N, 0.55), wp(t, 0.55, 0.55)], 'rgba(60,40,20,.14)') + poly([wp(t, 0.2, 0.2), wp(t, 0.55, 0.55), wp(t, 0.55, t.N), wp(t, 0.2, t.N)], 'rgba(60,40,20,.14)');
  GEO.rooms[t.id] = { cx: t.cx, cy: t.cy, N: t.N, wallL: has(-1, 0) ? [t.N / 2 - 0.7, t.N / 2 + 0.7] : null, wallR: has(0, -1) ? [t.N / 2 - 0.7, t.N / 2 + 0.7] : null, wf: [lf, rf] };
  // the shadow each back wall throws on its own floor: a unit square, laid along the wall's foot and stretched away from the light by the style sheet
  const cast = (p, q) => `<polygon class="wshade" points="0,0 1,0 1,1 0,1" style="--ax:${f1(q[0] - p[0])};--ay:${f1(q[1] - p[1])};--ox:${p[0]};--oy:${p[1]}"/>`;
  const wclip = 'wclip' + TEAMS.indexOf(t);
  o += `<clipPath id="${wclip}">${poly([wp(t, 0, 0), wp(t, t.N, 0), wp(t, t.N, t.N), wp(t, 0, t.N)], '#000')}</clipPath><g clip-path="url(#${wclip})">${segs(has(-1, 0)).map(([a, b]) => cast(wp(t, 0.2, a), wp(t, 0.2, b))).join('')}${segs(has(0, -1)).map(([a, b]) => cast(wp(t, a, 0.2), wp(t, b, 0.2))).join('')}</g>`;
  for (const [a, b] of segs(has(-1, 0))) { o += `<g class="wall" data-wall="${lf}">${wall(X, Y + a, X + 0.2, Y + b, darken(lf, .15), lf)}</g>`; if (t.stale) o += face([wp(t, 0.2, a, 18), wp(t, 0.2, b, 18), wp(t, 0.2, b, 14), wp(t, 0.2, a, 14)], '#FF9A8A', 'r'); }
  for (const [a, b] of segs(has(0, -1))) { o += `<g class="wall" data-wall="${rf}">${wall(X + a, Y, X + b, Y + 0.2, rf, darken(rf, .2))}</g>`; if (t.stale) o += face([wp(t, a, 0.2, 18), wp(t, b, 0.2, 18), wp(t, b, 0.2, 14), wp(t, a, 0.2, 14)], '#FF9A8A', 'l'); }
  return o;
}
// a folding floor sign in the doorway nearest the middle; the raised room's stands at the head of the right stair
function sign(t) {
  let u, v;
  if (t.raised || !nbrs(t).length) { u = t.N - 0.5; v = t.N / 2 - 1.15; }
  else {
    const doors = nbrs(t).map(([dx, dy]) => { const e = [t.N / 2 + dx * t.N / 2, t.N / 2 + dy * t.N / 2]; return { dx, dy, e, far: Math.hypot(t.cx + dx * t.N / 2, t.cy + dy * t.N / 2) }; }).sort((a, b) => Number(a.dx < 0 || a.dy < 0) - Number(b.dx < 0 || b.dy < 0) || a.far - b.far);
    const q = doors[0]; u = q.e[0] - q.dx * 0.6 + Math.abs(q.dy) * 0.6 * (q.dy > 0 ? 1 : -1); v = q.e[1] - q.dy * 0.6 + Math.abs(q.dx) * 0.6 * (q.dx > 0 ? 1 : -1);
  }
  const c = wp(t, u, v); GEO.doors.push({ room: t.id, u, v });
  const w = 24, h = 32, tri = [[c[0] - 4, c[1] - h], [c[0] + w / 2 - 2, c[1]], [c[0] - w / 2 - 6, c[1]]];
  return `<g class="sign" data-sign="${t.id}"><ellipse cx="${c[0]}" cy="${c[1] + 1}" rx="17" ry="5" fill="rgba(40,20,10,.3)"/><polygon points="${pts([[c[0] - 4, c[1] - h], [c[0] + 6, c[1] - h + 2], [c[0] + w / 2 + 6, c[1] - 4], [c[0] + w / 2 - 2, c[1]]])}" fill="#c9645a"/><polygon points="${pts(tri)}" fill="#FF9A8A"/><rect x="${c[0] - 6}" y="${c[1] - 23}" width="4.6" height="12" rx="1.6" fill="#4a1a14"/><circle cx="${c[0] - 3.7}" cy="${c[1] - 6}" r="2.7" fill="#4a1a14"/></g>`;
}
const roomAnchor = {};
// a building on the square of its office: it draws itself. It is no room of the walk map, so nobody walks where its desks were
function towerRoom(t) {
  const X = t.cx, Y = t.cy, drawn = t.tower.draw({ cx: X, cy: Y });
  const [mx, my] = proj(X, Y);
  roomAnchor[t.id] = { x: mx, y: my - drawn.high, mx, my };
  for (const p of drawn.bounds) bAdd(p);
  return drawn.markup;
}
function room(t) {
  if (t.tower) return towerRoom(t);
  const N = t.N, list = roster[t.id], L = lay[t.id], col = t.color, lit = list.some((a) => a.state === 'working');
  const [A, B, C, D] = [wp(t, 0, 0), wp(t, N, 0), wp(t, N, N), wp(t, 0, N)];
  const dn = (p, k) => [p[0], p[1] + k];
  let under = '';
  if (t.raised) {
    under = face([D, C, dn(C, RAISE), dn(D, RAISE)], '#E9E3D8', 'l') + face([C, B, dn(B, RAISE), dn(C, RAISE)], '#D3CCBF', 'r')
      + [4, 9].map((k) => `<polyline class="cornice" points="${pts([D, C, B].map((p) => dn(p, k)))}"/>`).join('');
  } else under = face([D, C, dn(C, 3), dn(D, 3)], '#B99A69', 'l') + face([C, B, dn(B, 3), dn(C, 3)], '#A48758', 'r');
  let s = under + poly([A, B, C, D], '#DDBE8E') + poly([A, B, C, D], 'url(#p-oak)');
  // where the desks go
  const u0 = (N - L.c * DS) / 2 + DS / 2, v0 = (N - L.r * DS) / 2 + DS / 2 + 0.3;
  const X = t.cx - N / 2, Y = t.cy - N / 2;
  const placed = list.map((a, i) => ({ a, u: u0 + (i % L.c) * DS, v: v0 + Math.floor(i / L.c) * DS }));
  placed.sort((p, q) => (p.u + p.v) - (q.u + q.v));
  // rug under the desks that exist, grown 0.4
  const us = placed.map((p) => p.u), vs = placed.map((p) => p.v);
  // one rule of size for every rug; the main lead's is blue
  const his = t.id === 'lead', base = his ? '#4a6da7' : mix(col, '#ffffff', .30);
  const r = [Math.max(0.4, Math.min(...us) - HW - 0.4), Math.max(0.4, Math.min(...vs) - HD - 0.9), Math.min(N - 0.3, Math.max(...us) + HW + 0.4), Math.min(N - 0.3, Math.max(...vs) + HD + 0.4)];
  const rect = ([a, b, c, e], k = 0) => [wp(t, a + k, b + k), wp(t, c - k, b + k), wp(t, c - k, e - k), wp(t, a + k, e - k)];
  const rug = `<g class="rug" data-rug="${base}">${poly(rect(r), base)}<polygon points="${pts(rect(r, 0.15))}" fill="none" stroke="${mix(his ? base : col, '#ffffff', his ? .28 : .55)}" stroke-width="1.8"/></g>`;
  if (placed.length && !his) s += rug;
  s += lt([A, B, C, D], 'f');
  s += walls(t);
  // the room's own lamp: on in the evening where someone works (daylight.js fades it when that changes)
  s += `<polygon class="roomlamp" data-lamp="${t.id}" data-lit="${lit ? 1 : 0}" points="${pts([A, B, C, D])}"/>`;
  // the lead's rug lies over the light on his floor, and his warm pool is cut round it: warm light on blue reads grey
  if (placed.length && his) s += rug + `<clipPath id="norug"><path clip-rule="evenodd" d="M-99999,-99999H99999V99999H-99999ZM${pts(rect(r)).split(' ').join('L')}Z"/></clipPath>`;
  s += `<g class="wallobj">${props[t.kind](t)}</g>`;
  if (t.raised) {
    // the railing on the two open sides, with an opening only where a stair arrives
    const st = stairsOf.find((x) => x.room === t), rails = [];
    for (const [f, open] of [[(k) => [k, N], st?.both.some((q) => q.id === 'left') && st.fy > 0], [(k) => [N, k], st?.both.some((q) => q.id === 'right') && st.fx > 0]]) {
      for (const [a, b] of open ? [[0, N / 2 - 0.9], [N / 2 + 0.9, N]] : [[0, N]]) {
        const up = (p) => [p[0], p[1] - 12], g = (k) => wp(t, ...f(k), 0);
        for (let k = a; k <= b + 0.01; k += 1) s += line(g(k), up(g(k)), '#6B5A8E', 1.4);
        s += line(g(b), up(g(b)), '#6B5A8E', 1.4) + line(up(g(a)), up(g(b)), '#6B5A8E', 2);
        rails.push([...f(a).map((v, i) => v + (i ? Y : X)), ...f(b).map((v, i) => v + (i ? Y : X))]);
      }
    }
    GEO.rooms[t.id].rails = rails;
  }
  // the first in the room is its head and is number 1; the others follow in the order given
  const headP = placed.find((p) => p.a === list[0]);
  // a name that ends in a number (capitalised words, then digits) wears that number; the others take the numbers nobody holds
  const own = list.map((a) => Number(/^(?:[A-Z][a-z]+ ){1,4}(\d{1,3})$/.exec(a.who)?.[1]) || 0), held = new Set(own);
  let free = 0; const next = () => { do free++; while (held.has(free)); return free; };
  const nos = new Map(list.map((a, i) => [placed.find((p) => p.a === a), own[i] || next()]));
  // one figure at the lead's place: the main session's while it works, is stuck or asks; else the first other lead at
  // work or stuck; else the main session's
  const main = list.find((a) => a.key === ':main') || list[0];
  const lead = t.id !== 'lead' || !main ? null : atWork(main) || main.sign === 'need' ? main : list.find(atWork) || main;
  for (const p of placed) {
    const isHead = p === headP;
    s += station(t, X + p.u, Y + p.v, p.a, lookOf(p.a, t), isHead, nos.get(p), lead && p.a !== lead);
  }
  // a stop for the keyboard at each place, in the order of the numbers (the drawing order is back to front)
  for (const a of list) { const p = placed.find((x) => x.a === a), [x, y] = proj(X + p.u, Y + p.v);
    s += `<g class="who" data-who="${esc(a.key)}" tabindex="0" role="button" aria-label="${esc(a.who)}, ${a.role ? esc(a.role) + ', ' : ''}${esc(a.says)}"><ellipse cx="${x}" cy="${y}" rx="34" ry="14" fill="none" pointer-events="none"/></g>`; }
  const quiet = !lit;
  const [ax, ay] = [A[0], A[1] - t.lift - 18]; roomAnchor[t.id] = { x: ax, y: ay, mx: proj(t.cx, t.cy)[0], my: proj(t.cx, t.cy)[1] - t.lift };
  for (const p of [A, B, C, D]) { bAdd([p[0], p[1] - t.lift - 44]); bAdd([p[0], p[1] - t.lift + (t.raised ? RAISE : 3)]); } bAdd([ax, ay - 52]);
  // past 16 offices a phone opens on the desk and the offices right round it, so those are marked
  const near = TEAMS.length > 16 && ((Math.abs(t.gx) <= 1 && Math.abs(t.gy) <= 1 && !t.raised) || (t.raised && t.gx === t.gy && t.gx < 0));
  return `<g class="plate"${near ? ' data-near' : ''} data-plate="${t.id}" data-agents="${list.length}" data-working="${t.working}" data-hb="${t.stale ? 'stale' : lit ? 'working' : 'idle'}" data-tag="${ax},${ay - 6}" transform="translate(0,${-t.lift})" tabindex="0" role="button" aria-label="${t.name}: ${t.working} working${t.stale ? ', stuck' : ''}"><g class="body${quiet ? ' quiet' : ''}">${s}</g><polygon class="selring" points="${pts([A, B, C, D])}"/>${t.stale ? sign(t) : ''}</g>`;
}

/* ---------- the middle: the round floor, Alfred and his front desk ---------- */
const rx = f1(hubR * TW / 2 * Math.SQRT2), ry = f1(hubR * TH / 2 * Math.SQRT2);
const hubDisc = `<path d="M${-rx},-3 V0 A${rx},${ry} 0 0 0 ${rx},0 V-3Z" fill="#B99A69"/><ellipse cx="0" cy="-3" rx="${rx}" ry="${ry}" fill="#DDBE8E"/><ellipse cx="0" cy="-3" rx="${rx}" ry="${ry}" fill="url(#p-oak)"/><ellipse cx="0" cy="-3" rx="${f1(rx * .86)}" ry="${f1(ry * .86)}" fill="none" stroke="#b08a55" stroke-width="3"/><ellipse class="lt-f" cx="0" cy="-3" rx="${rx}" ry="${ry}"/>`;
const ALF = { x: 0, y: -3 };
const alfred = (() => {
  const RA = 0.5, H = 23, DEEP = 9, A0 = 14, A1 = 166;
  const at = (deg, k, z) => [f1(Math.cos(deg * Math.PI / 180) * rx * k), f1(Math.sin(deg * Math.PI / 180) * ry * k * 0.42 + 4 - z)];
  const arc = (k, z) => Array.from({ length: 33 }, (_, i) => at(A0 + i * (A1 - A0) / 32, k, z));
  const band = (a, b, fill) => `<polygon points="${pts([...a, ...b.reverse()])}" fill="${fill}"/>`;
  const out = RA + DEEP / rx;
  const n = Math.min(5, asks);
  const stripes = Array.from({ length: 7 }, (_, i) => { const d = A0 + 14 + i * (A1 - A0 - 28) / 6; return line(at(d, out, 3), at(d, out, H - 3), '#7a5a38', 1.6); }).join('');
  const desk = `<g class="desk"><ellipse cx="0" cy="${f1(ry * out * .3)}" rx="${f1(rx * out + 3)}" ry="${f1(ry * out * .3)}" fill="rgba(50,30,12,.18)"/>${band(arc(out, 0), arc(out, H), '#8A6A45')}${stripes}${band(arc(out, H), arc(RA, H), '#F4EFE6')}<polyline points="${pts(arc(out, H))}" fill="none" stroke="#d8cdb6" stroke-width="2"/></g>`;
  const mid = RA + DEEP / rx / 2; // on the counter top
  const onTop = (dx) => { const deg = 90 - dx; return at(deg, mid, H); };
  const L = HEADS.front;
  let things = '';
  const bell = onTop(-52);
  things += prop({ id: 'hub' }, 'bell', 'desk', null, 6, `<ellipse cx="${bell[0]}" cy="${bell[1]}" rx="6" ry="2.2" fill="#8a6a2a"/><path d="M${bell[0] - 5},${bell[1] - 1} Q${bell[0] - 5},${bell[1] - 8} ${bell[0]},${bell[1] - 8} Q${bell[0] + 5},${bell[1] - 8} ${bell[0] + 5},${bell[1] - 1}Z" fill="#d9ad45"/><circle cx="${bell[0]}" cy="${bell[1] - 9}" r="1.6" fill="#8a6a2a"/>`);
  const rk = onTop(-4); // the letter rack, front and centre
  let sheets = '';
  for (let i = 0; i < n; i++) { const x = rk[0] - (n - 1) * 3.5 + i * 7, y = rk[1] - 3 + (i % 2) * .6; sheets += (i === 4 && asks > 5 ? `<rect x="${f1(x - 3.6)}" y="${f1(y - 16.5)}" width="11" height="15" rx="1" fill="#efe6d2" stroke="#6b5f4a" stroke-width=".8"/><rect x="${f1(x - 5)}" y="${f1(y - 15.2)}" width="11" height="15" rx="1" fill="#f7f0e0" stroke="#6b5f4a" stroke-width=".8"/>` : '') + `<rect class="ask-sheet" x="${f1(x - 6)}" y="${f1(y - 14)}" width="11" height="15" rx="1" fill="#FFFDF8" stroke="#6b5f4a" stroke-width=".9"/><path d="M${f1(x - 3.6)},${f1(y - 10)}h6M${f1(x - 3.6)},${f1(y - 7)}h6M${f1(x - 3.6)},${f1(y - 4)}h4" stroke="#9a917f" stroke-width=".9"/>`; }
  const rw = Math.max(20, n * 7 + 8);
  things += prop({ id: 'hub' }, 'rack', 'desk', null, 18, sheets + `<rect x="${f1(rk[0] - rw / 2)}" y="${f1(rk[1] - 5)}" width="${rw}" height="7" rx="1.6" fill="#5a3b29"/><rect x="${f1(rk[0] - rw / 2)}" y="${f1(rk[1] - 5)}" width="${rw}" height="1.8" rx=".9" fill="#8a6444"/>`);
  const lm = onTop(46);
  things += prop({ id: 'hub' }, 'lamp', 'desk', null, 20, `<ellipse cx="${lm[0]}" cy="${lm[1]}" rx="6" ry="2.2" fill="#8a6a2a"/>` + line([lm[0], lm[1]], [lm[0], lm[1] - 13], '#b8933c', 2) + `<path class="${n ? 'ask-lamp' : 'lamp-off'}" d="M${lm[0] - 11},${lm[1] - 12} Q${lm[0] - 9},${lm[1] - 21} ${lm[0]},${lm[1] - 20} Q${lm[0] + 6},${lm[1] - 20} ${lm[0] + 7},${lm[1] - 12}Z" fill="${n ? '#F6BD4B' : '#8a7a5a'}"/>`);
  const glow = n ? `<ellipse class="hubglow" cx="0" cy="-8" rx="86" ry="46" fill="url(#glow)"/><circle cx="${lm[0] - 4}" cy="${lm[1] - 10}" r="22" fill="url(#glow)"/>` : '';
  const fig = standing(ALF.x, ALF.y, L, { sheet: n > 0, clasp: !n, lit: n > 0, extra: ' data-feet="0,0"' });
  return `<g class="alfred hub" data-gk="1" tabindex="0" role="button" aria-label="Alfred, at the front desk${deskRole ? ', ' + deskRole : ''}" data-tag="0,${-ALF.y}">${glow}${fig}${desk}<g class="asks" data-asks="${n}">${things}</g></g>`;
})();

/* ---------- assemble ---------- */
const order2 = [...TEAMS].sort((a, b) => (a.gx + a.gy) - (b.gx + b.gy) || a.gx - b.gx);
// a landing at the foot of each stair
const landing = (s) => (q) => box(...landingOf(s, q), 0, 3, '#D6D0C6', '#bfb7a9', '#a89f90');
bAdd([-rx - 20, -90]); bAdd([rx + 20, ry + 20]);
// each stair is drawn behind an office it leaves or reaches by a back side, and in front of one it meets at a front side
const before = new Map(), after = new Map(), put = (m, t, x) => m.set(t, (m.get(t) || '') + x);
for (const s of stairsOf) {
  const V = s.room, M = order2.includes(s.to) ? s.to : V, iv = order2.indexOf(V), im = order2.indexOf(M);
  for (const q of s.both) {
    const fromFront = (q.id === 'right' ? s.fx : s.fy) > 0, toFront = (q.id === 'right' ? s.fy : s.fx) < 0, x = stairs(q) + landing(s)(q);
    if (fromFront && toFront) put(after, iv > im ? V : M, x);
    else if (fromFront) put(after, V, x);
    else if (toFront) put(after, M, x);
    else put(before, iv < im ? V : M, x);
  }
}
const rooms = order2.map((t) => (before.get(t) || '') + room(t) + (after.get(t) || '')).join('');
const M = 'matrix(30 15 -30 15 0 0)';
const patterns = `<pattern id="p-stone" width="2" height="2" patternUnits="userSpaceOnUse" patternTransform="${M}"><circle cx=".3" cy=".4" r=".04" fill="#BDB5A8"/><circle cx="1.4" cy="1.5" r=".04" fill="#BDB5A8"/><circle cx="1.2" cy=".6" r=".04" fill="#EAE5DC"/></pattern><pattern id="p-oak" width="2" height="1" patternUnits="userSpaceOnUse" patternTransform="${M}"><path d="M0,0H2M0,.5H2M.4,0V.5M1.4,.5V1" stroke="#C9A774" stroke-width=".03" fill="none"/></pattern>`;
// a small office is not blown up to fill the screen: the view never gets narrower than a middle-sized one
const pad = 14, vw = Math.max(980, bounds[2] - bounds[0] + 2 * pad), vh = Math.max(680, bounds[3] - bounds[1] + 2 * pad);
const VB = [Math.floor((bounds[0] + bounds[2] - vw) / 2), Math.floor((bounds[1] + bounds[3] - vh) / 2), Math.ceil(vw), Math.ceil(vh)];
const { map: walk, ways } = walkMap({ rooms: Object.fromEntries(Object.entries(GEO.rooms).map(([id, r]) => [id, { ...r, id, raised: T[id].raised }])), desks: deskSpots, props: GEO.props, pairs: walkPairs, place: G, stairs: stairsOf, hubR, HW, HD,
  // where each building's house stands on its square is set by towers.mjs: BACK behind the middle, 3 tiles narrower
  towers: TEAMS.filter((t) => t.tower).map((t) => ({ id: t.id, cx: t.cx, cy: t.cy, side: SQUARE, house: [t.cx - BACK, t.cy - BACK, (SQUARE - 3) / 2], keys: roster[t.id].map((a) => a.key), look: walkLook(t.head || HEADS[t.kind] || HEADS.building) })) });
const rounds = ways.map((w) => poly([proj(w[0], w[1]), proj(w[2], w[1]), proj(w[2], w[3]), proj(w[0], w[3])], '#5A5F8F')).join('');
const svg = `<svg id="scene" xmlns="http://www.w3.org/2000/svg" data-mood="${mood}" viewBox="${VB.join(' ')}" data-home="${VB.join(' ')}" role="img" aria-label="The office floor: ${TEAMS.length} ${TEAMS.length === 1 ? 'room' : 'rooms'} around a front desk" preserveAspectRatio="xMidYMid meet"><defs>${DEFS}${patterns}${CLIPS}</defs>
<g id="world">${corridors}${rounds}${hubDisc}${rooms}${alfred}<g id="walkers" data-map="${esc(JSON.stringify(walk))}"></g></g></svg>`;
/* ---------- the page ---------- */
const asking = new Set(input.filter((r) => r.needs).map((r) => r.id));
const shape = (t) => (asking.has(t.id) ? `<span class="s need" role="img" aria-label="Needs you"></span>` : '') + (t.stale ? `<span class="s stuck" role="img" aria-label="Silent"></span>` : '') + (t.working ? `<span class="s work" role="img" aria-label="Working"></span>` : t.stale || asking.has(t.id) ? '' : `<span class="s quiet" role="img" aria-label="Not working"></span>`);
const heads = Object.fromEntries(input.map((r) => [r.id, r.members.length]));
const tags = TEAMS.filter((t) => !t.tower).map((t) => `<span class="tag rt" data-room="${t.id}" data-x="${roomAnchor[t.id].x}" data-y="${roomAnchor[t.id].y + 12}">${shape(t)}${t.name} ${heads[t.id]}</span>`).join('')
  + (asks ? `<span class="tag at" data-x="0" data-y="${-70}"><span class="s need" role="img" aria-label="Needs you"></span>Needs you${asks > 1 ? ` ${asks}` : ''}</span>` : '')
  + taskTags.map((k) => `<span class="tag tk" data-room="${k.room}" data-x="${k.x}" data-y="${k.y}">${k.unsure ? `<span class="s unsure" role="img" aria-label="Can't tell right now">?</span>` : ''}${esc(k.text)}</span>`).join('')
  + roleTags.map((k) => `<span class="tag rp" aria-hidden="true" data-room="${k.room}" data-x="${k.x}" data-y="${k.y}">${esc(k.text)}</span>`).join('')
  + (deskRole ? `<span class="tag rp desk" aria-hidden="true" data-x="0" data-y="${-70}">Alfred · ${deskRole}</span>` : '')
  + awayTags.map((k) => `<span class="tag ld" data-room="${k.room}" data-x="${k.x}" data-y="${k.y}">${k.text}</span>`).join('')
  + signTags.map((k) => `<span class="tag sg sg-${k.sign}" data-room="${k.room}" data-card="p:${esc(k.key)}" data-x="${k.x}" data-y="${k.y}"><i class="sh" aria-hidden="true"></i>${esc(k.who.length > 26 ? k.who.slice(0, 25) + '…' : k.who)}: ${(k.label || SIGNS[k.sign]).toLowerCase()}</span>`).join('');
const far = TEAMS.filter((t) => !t.tower).map((t) => `<span class="fs" data-x="${roomAnchor[t.id].mx}" data-y="${roomAnchor[t.id].my}">${t.stale ? '<i class="s stuck" role="img" aria-label="' + t.name + ' silent"></i>' : t.working ? '<i class="s work" role="img" aria-label="' + t.name + ' working"></i>' : '<i class="s quiet" role="img" aria-label="' + t.name + ' not working"></i>'}</span>`).join('');
const chips = `<nav class="chips" aria-label="Rooms">${TEAMS.map((t) => `<button type="button" class="tag chip1" data-${t.tower ? 'enter' : 'go'}="${t.id}">${shape(t)}${t.name}</button>`).join('')}</nav>`;

const lightCss = `#scene .lt-l{fill:var(--lt-l,transparent)}#scene .lt-r{fill:var(--lt-r,transparent)}#scene .lt-t{fill:var(--lt-t,transparent)}#scene .lt-f{fill:url(#gpour)}
#scene .lt-l,#scene .lt-r,#scene .lt-t,#scene .lt-f{pointer-events:none;stroke:none}
#scene .cast{fill:url(#castg);pointer-events:none;opacity:var(--co,.4);transform-box:fill-box;transform-origin:center;transform:translate(calc(var(--cdx,0)*(var(--ck,1) - 1)*var(--r,20)*1px),calc(var(--cdy,0)*(var(--ck,1) - 1)*var(--r,20)*1px)) rotate(var(--ca,0deg)) scale(var(--ck,1),1)}
#scene .wshade{pointer-events:none;fill:url(#wsh);opacity:var(--co,.4);transform:matrix(var(--ax),var(--ay),calc(var(--cdx,0)*var(--ck,2)*18),calc(var(--cdy,.5)*var(--ck,2)*18),var(--ox),var(--oy))}
body[data-slow] #scene :is(.cast,.wshade){transition:transform 8s steps(16,end),opacity 8s steps(16,end)}
#scene #wsh0{stop-opacity:.42;transition:stop-opacity 8s steps(16,end)}#scene #wsh1{stop-opacity:.14;transition:stop-opacity 8s steps(16,end)}
#scene .roomlamp{pointer-events:none;fill:#ffbe55;fill-opacity:.24;opacity:var(--poolo,0);transition:opacity 8s steps(16,end)}#scene .roomlamp[data-lit="0"]{opacity:0}
body[data-soft] #scene .cast{opacity:calc(var(--co,.4)*.55);transform:translate(calc(var(--cdx,0)*(var(--ck,1) - 1)*var(--r,20)*1px),calc(var(--cdy,0)*(var(--ck,1) - 1)*var(--r,20)*1px)) rotate(var(--ca,0deg)) scale(calc(var(--ck,1)*1.15),1.4)}
body[data-soft] #scene #wsh0{stop-opacity:.16}body[data-soft] #scene #wsh1{stop-opacity:0}
#scene .pool{fill:url(#pool);pointer-events:none;opacity:var(--poolo,0);transition:opacity 8s steps(16,end)}
#scene .walk{fill:#efe6d6;stroke:#e1d5bf}#scene .walk-s{fill:#cfc0a5}#scene .walk-s2{fill:#bfae90}#scene .cornice{fill:none;stroke:#f1ebf8;stroke-width:2;stroke-linejoin:round}#scene .rail{fill:none;stroke-width:2.2;stroke-linecap:round;opacity:.9}#scene .post{stroke-width:1.4;opacity:.8}
:root{--san:Archivo,system-ui,sans-serif}`;
const floorCss = `
#floor{position:fixed;z-index:1;left:0;top:0;width:100vw;height:100vh}
#floor svg{display:block;width:100%;height:100%}
@media (prefers-reduced-motion:reduce){body #scene :is(.cast,.wshade,.roomlamp,.pool,stop){transition:none!important}}
#scene *{animation:none!important}#scene .body.quiet{filter:brightness(${night ? .90 : .96}) saturate(.92)}#scene .pool{opacity:var(--poolo,0)}#scene .hubglow{pointer-events:none}
#scene .selring{fill:none;stroke:none;pointer-events:none}#scene .plate{cursor:pointer}#scene .plate:focus{outline:none}
#scene .plate:focus-visible .selring{stroke:#F6BD4B;stroke-width:2}#scene .who:focus{outline:none}#scene .who:focus-visible ellipse{stroke:#F6BD4B;stroke-width:3}#scene .plate.sel .selring{stroke:#F6BD4B;stroke-width:3}
.tag{transform:translate(-50%,-100%);pointer-events:none;line-height:16px}
.tag.tk{display:none}.tag.tk.on{display:flex}
.tag.ld{transform:translate(-50%,0);white-space:nowrap}
.fs,.chips,#toFloor{display:none}
@media (max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px),(pointer:coarse) and (max-width:999px) and (orientation:landscape),(pointer:coarse) and (max-width:1100px) and (min-aspect-ratio:4/5) and (max-aspect-ratio:5/4),(pointer:coarse) and (max-width:1100px) and (max-height:599px){
 #floor{position:absolute!important;z-index:1;left:calc(12px + var(--sl))!important;top:calc(72px + var(--st))!important;width:calc(100vw - 24px - var(--sl) - var(--sr))!important;height:var(--mini)!important}
 #scene[data-far] :is(.agent,.ndesk,.prop,.wk,.ppl,.arms,.who,#walkers,.stairs .post){display:none}
 #scene[data-far] #world .alfred :is(.agent,.ndesk,.prop,.ppl,.arms){display:inline}
 #tags .tag{display:none}
 .fs{display:block;position:absolute;z-index:2;transform:translate(-50%,-50%);width:16px;height:16px;border-radius:8px;background:rgb(var(--tint)/.85)}
 .fs i.s{position:absolute;left:3px;top:3px}.fs i.stuck{width:12px;height:10px;left:2px;top:3px}
 #toFloor{display:block;position:absolute;left:calc(12px + var(--sl));top:calc(72px + var(--st));right:calc(12px + var(--sr));height:var(--mini);z-index:4}
 html.floor body{overflow:hidden;height:var(--vh);min-height:0}
 html.floor :is(.scroll,.sentence){display:none}
 html.floor #floor{position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:var(--vh)!important;touch-action:none}
 html.floor #tags .tag{display:flex;position:fixed}html.floor #tags .tag.tk{display:none}html.floor #tags .tag.tk.on{display:flex}
 html.floor .fs,html.floor #toFloor{display:none}
 html.floor #tags .tag.mark{font-size:0;gap:2px;height:18px;min-width:18px;padding:0 4px;border-radius:9px;justify-content:center;overflow:visible}
 html.floor #tags .tag.mark[data-n]::after{content:attr(data-n);content:attr(data-n)/"";position:static;transform:none;width:auto;height:auto;margin:0;background:none;font-size:11px;font-weight:700}
 html.floor #tags .tag.mark .sh,html.floor #tags .tag.mark .s{width:9px;height:9px}
 html.floor #tags .tag.sg.mark::before{content:"";position:absolute;inset:-13px -9px}
 html.floor #tags .tag:is(.rt,.at).mark{pointer-events:auto;cursor:pointer}
 html.floor #tags .tag:is(.rt,.at).mark::before{content:"";position:absolute;inset:-13px -9px}
 html.floor #tags .tag.gone{opacity:0;pointer-events:none}
 html.floor #tags .tag.off{visibility:hidden}
 html.floor #tags .tag{touch-action:none}
 html.floor .chips{display:flex;position:fixed;z-index:6;left:var(--sl);right:var(--sr);bottom:calc(80px + var(--sb));gap:8px;overflow-x:auto;padding:0 12px}
 .chip1{position:static!important;transform:none;flex:none;height:44px!important;border-radius:22px;display:flex!important;pointer-events:auto;color:#fff}
}
@media (max-height:500px) and (max-width:1199px) and (pointer:coarse),(max-height:500px) and (max-width:600px){#floor,#toFloor{width:calc(100vw - 96px - var(--sl) - var(--sr))!important}#toFloor{right:auto}html.floor #floor{width:100vw!important}html.floor .chips{right:calc(80px + var(--sr));bottom:calc(8px + var(--sb))}}`;
return { svg, tags: tags + far, chips, css: lightCss + floorCss + '#scene .alfred{cursor:pointer}' + CLOUD_CSS };
}
