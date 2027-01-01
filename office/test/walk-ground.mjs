// What the drawing shows of the ground, read back from the drawing alone, and a count of the walking points that are
// not on it. It takes nothing from the walking map, so the two can disagree. Made-up people only.
import fs from 'node:fs'; import path from 'node:path';
import '../src/walk.js';
import { snapshot } from '../src/model.mjs';
import { plan } from '../src/rooms.mjs';
import { drawFloor, reset } from '../src/towers.mjs';
import { make } from '../examples/company.mjs';
import { dayFor } from '../examples/company-clock.mjs';
import { temp } from './make.mjs';
import { mapOf } from './walk-offices.mjs';

const W = globalThis.OfficeWalk;
// screen to floor tiles, for a shape drawn z above the floor
const tile = (s, z = 0) => s.trim().split(' ').map((p) => { const [X, Y] = p.split(',').map(Number), a = X / 30, b = (Y + z) / 15; return [(a + b) / 2, (b - a) / 2]; });
const all = (text, re) => [...text.matchAll(re)].map((m) => m[1]);
const POLY = (fill) => new RegExp(`<polygon (?:class="[^"]*" )?points="([^"]*)" fill="${fill}"`, 'g');

export function ground(svg) {
  const g = { floor: [[], []], walls: [[], []], desks: [[], []], rails: [], stairs: [], hub: 0 };
  g.floor[0].push(...all(svg, POLY('#5A5F8F')).map((p) => tile(p)));
  g.hub = Number(/<ellipse cx="0" cy="-3" rx="([\d.]+)"/.exec(svg)[1]) / 30 / Math.SQRT2;
  for (const chunk of svg.split(/(?=<g class="plate")|(?=<g class="alfred)|(?=<g class="tower")|(?=<g class="stairs")/)) {
    if (chunk.startsWith('<g class="plate"')) {
      const up = /transform="translate\(0,-36\)"/.test(chunk.slice(0, 400)) ? 1 : 0;
      const floor = tile(all(chunk, POLY('url\\(#p-oak\\)'))[0]);
      g.floor[up].push(floor);
      if (up) g.walls[0].push(floor); // what carries a raised office is solid
      for (const w of chunk.split('<g class="wall" ').slice(1)) g.walls[up].push(tile(all(w.slice(0, w.indexOf('</g>')), POLY('#F4EFE6'))[0], 18));
      for (const d of chunk.split('<g class="desk">').slice(1)) g.desks[up].push(tile(all(d.slice(0, d.indexOf('</g>')), POLY('#DDB374'))[0], 14));
      for (const m of chunk.matchAll(/<line x1="([^"]*)" y1="([^"]*)" x2="([^"]*)" y2="([^"]*)" stroke="#6B5A8E" stroke-width="2"/g)) g.rails.push(tile(`${m[1]},${m[2]} ${m[3]},${m[4]}`, 12));
    } else if (chunk.startsWith('<g class="stairs"')) {
      const end = chunk.indexOf('</g>'), treads = all(chunk.slice(0, end), /<polygon class="walk" points="([^"]*)"/g);
      treads.forEach((p, i) => g.stairs.push(tile(p, 36 * (1 - (i + 1) / treads.length) + 0.4)));
      const landing = all(chunk.slice(end), POLY('#D6D0C6'))[0];
      if (landing) g.floor[0].push(tile(landing, 3));
    } else if (chunk.startsWith('<g class="alfred')) {
      g.desks[0].push(tile(all(chunk, POLY('#F4EFE6'))[0], 23));
    } else if (chunk.startsWith('<g class="tower"')) {
      const base = tile(all(chunk, POLY('#D6D0C6'))[0], 5), xs = base.map((p) => p[0]), ys = base.map((p) => p[1]);
      const x0 = Math.min(...xs) + 0.5, x1 = Math.max(...xs) - 0.5, y0 = Math.min(...ys) + 0.5, y1 = Math.max(...ys) - 0.5;
      g.walls[0].push([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], [[x1, y1 - 2.6], [x1 + 1.5, y1 - 2.6], [x1 + 1.5, y1 - 0.7], [x1, y1 - 0.7]]);
    }
  }
  return g;
}

const near = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t); };
const within = (p, s) => { let n = false; for (let i = 0, j = s.length - 1; i < s.length; j = i++) if ((s[i][1] > p[1]) !== (s[j][1] > p[1]) && p[0] < s[i][0] + (p[1] - s[i][1]) / (s[j][1] - s[i][1]) * (s[j][0] - s[i][0])) n = !n; return n; };
const rim = (p, s) => Math.min(...s.map((a, i) => near(p, a, s[(i + 1) % s.length])));
// on it, its edge included; and well inside it
const on = (p, s) => within(p, s) || rim(p, s) < 0.03;
const deep = (p, s) => within(p, s) && rim(p, s) > 0.03;

export function count(g, paths) {
  const bad = { sky: 0, wall: 0, railing: 0, desk: 0 };
  for (const path of paths) for (let i = 1; i < path.length; i++) {
    const a = path[i - 1], b = path[i], lv = a[3] === b[3] ? a[3] : -1, n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05) + 1;
    for (let k = 0; k <= n; k++) {
      const p = [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n], up = Math.min(1, lv);
      const hub = Math.hypot(p[0], p[1]) <= g.hub;
      if (lv < 0) { if (!hub && ![...g.floor[0], ...g.floor[1], ...g.stairs].some((s) => on(p, s))) bad.sky++; continue; }
      if (!(lv === 0 && hub) && !g.floor[up].some((s) => on(p, s))) bad.sky++;
      if (g.walls[up].some((s) => deep(p, s))) bad.wall++;
      if (g.desks[up].some((s) => deep(p, s))) bad.desk++;
      if (up ? g.rails.some(([c, d]) => near(p, c, d) < 0.03) : g.stairs.some((s) => deep(p, s))) bad.railing++;
    }
  }
  return bad;
}

// every walk there can be on a floor: from each desk to the lead's and to the front desk, and the lead's to it
export function walks(map) {
  const main = map.s[':main'], out = [];
  let none = 0;
  const go = (a, b) => { if (!a || !b || (a[0] === b[0] && a[1] === b[1])) return; // two who stand at the same door are there already
 const p = W.route(map, a, b); if (p && p.length > 1) out.push(p); else none++; };
  for (const [k, seat] of Object.entries(map.s)) { if (k !== ':main') go(seat, main); go(seat, map.front); }
  return { paths: out, none };
}

/** A made-up company of so many, its day played to eleven in the morning, drawn as the page would get it. */
export function busy(people) {
  const made = make({ agents: people, kind: 'software', out: path.join(temp('office-walk-'), 'company') });
  // everyone is given a seat, not only as many as are usually at work at once
  const biz = path.join(made.project, '.office/business.json');
  fs.writeFileSync(biz, JSON.stringify({ ...JSON.parse(fs.readFileSync(biz, 'utf8')), seats: people }));
  const day = dayFor(made);
  for (const e of day.list) if (e.h <= 11) e.run();
  return snapshot({ project: made.project, home: made.home }).floor.svg;
}
export { mapOf };

/** Offices of these sizes; any over sixteen people stands as a building. */
export function grown(sizes) {
  const made = plan(sizes.map((people, i) => ({ id: i ? 'k' + i : 'lead', name: 'Room ' + i, color: '#4F8FA3', kind: ['lead', 'building', 'checking', 'writing'][i % 4], people, raised: i === 8 })));
  reset();
  const rooms = made.rooms.map((r) => ({ ...r, members: Array.from({ length: sizes[r.id === 'lead' ? 0 : Number(r.id.slice(1))] }, (_, i) => ({ key: r.id === 'lead' && !i ? ':main' : `p:${r.id}-${i}`, who: 'a', tag: 't', says: 's', state: 'working' })) }));
  return drawFloor({ rooms, paths: made.paths, built: 1 }).svg;
}
