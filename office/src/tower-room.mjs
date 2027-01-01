// Room for buildings on the floor plan. A building stands on the square of its own office and is much higher than a
// wall, so the lines of the grid behind it are moved apart until it covers no office, no desk and no walkway.
// Only numbers: places on the grid, tiles and screen pixels. No drawing.
export const SQUARE = 11; // tiles a side: the square of a full office of 16
export const FLOOR_HIGH = 102; // screen pixels from one floor of a building to the next
export const BACK = 0.6; // how far the house stands behind the middle of its square, which leaves the front for the way to the lift
const at = (x, y) => [(x - y) * 30, (x + y) * 15];
const move = (poly, [x, y]) => poly.map(([a, b]) => [a + x, b + y]);

// what an office takes on the screen: its floor, its people and the name over its back corner
const office = (N, lift = 0, high = 60) => [[-N * 30, -lift], [0, N * 15 + lift], [N * 30, -lift], [N * 30, -high - lift], [70, -N * 15 - 62 - lift], [-70, -N * 15 - 62 - lift], [-N * 30, -high - lift]];
// what a building takes: the house with its lift, and the sign over it
function building({ shown, sky, sign }) {
  const H = shown * FLOOR_HIGH + 5 + (sky ? 140 : 40), dy = -30 * BACK;
  const body = [[-248, dy], [0, 124 + dy], [248, dy], [248, dy - H], [0, -124 + dy - H], [-248, dy - H]];
  const top = -124 + dy - H;
  return [body, [[-sign / 2, top - 70], [sign / 2, top - 70], [sign / 2, top + 30], [-sign / 2, top + 30]]];
}

// two convex shapes meet when no edge of either has them on two sides
export function meet(a, b) {
  for (const p of [a, b]) for (let i = 0; i < p.length; i++) {
    const [x1, y1] = p[i], [x2, y2] = p[(i + 1) % p.length], nx = y2 - y1, ny = x1 - x2;
    const on = (s) => s.map(([x, y]) => x * nx + y * ny), u = on(a), v = on(b);
    if (Math.max(...u) <= Math.min(...v) || Math.max(...v) <= Math.min(...u)) return false;
  }
  return true;
}

// the outline round a handful of points
function wrap(p) {
  const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (l) => { const h = []; for (const q of l) { while (h.length > 1 && turn(h.at(-2), h.at(-1), q) <= 0) h.pop(); h.push(q); } return h.slice(0, -1); };
  return [...half(p), ...half([...p].reverse())];
}

/**
 * teams: [{ id, gx, gy, N, raised, tower? }]; atX, atY: where a grid line stands, in tiles; paths: [[from, to]] ids
 * or "gx,gy". Returns the two new line functions. A line never moves in front of one it was behind.
 */
export function spread(teams, atX, atY, paths) {
  const gaps = [new Map(), new Map()];
  const shift = (k, g) => { let s = 0; for (const [b, e] of gaps[k]) s += b > 0 ? (g >= b ? e : 0) : (g < b ? -e : 0); return s; };
  const X = (g) => atX(g) + shift(0, g), Y = (g) => atY(g) + shift(1, g);
  const place = (id) => teams.find((t) => t.id === id) || (id === 'hub' ? { gx: 0, gy: 0 } : { gx: Number(String(id).split(',')[0]), gy: Number(String(id).split(',')[1]) });
  const towers = teams.filter((t) => t.tower);
  for (let turn = 0; turn < 400; turn++) {
    const things = teams.map((t) => ({ id: t.id, gx: [t.gx], gy: [t.gy], polys: t.tower ? building(t.tower).map((p) => move(p, at(X(t.gx), Y(t.gy)))) : [move(office(t.raised ? t.N + 3 : t.N, t.raised ? 36 : 0), at(X(t.gx), Y(t.gy)))] }));
    // the stairs of a raised office swing out between it and the place they come down to, one step towards the desk
    for (const t of teams) if (t.raised) {
      const g = [t.gx - Math.sign(t.gx), t.gy - Math.sign(t.gy)], [a, b, c, d] = [X(t.gx), Y(t.gy), X(g[0]), Y(g[1])];
      const corners = [[a, b], [c, b], [c, d], [a, d]].map(([x, y]) => at(x, y));
      things.push({ gx: [t.gx, g[0]], gy: [t.gy, g[1]], polys: [[...corners, ...corners.map(([x, y]) => [x, y - 56])].sort((p, q) => p[0] - q[0] || p[1] - q[1])].map(wrap), line: [a, b, c, d] });
    }
    things.push({ id: 'hub', gx: [0], gy: [0], polys: [move(office(5, 0, 96), [0, 0])] });
    for (const [a, b] of paths) {
      const p = place(a), q = place(b), [px, py, qx, qy] = [X(p.gx), Y(p.gy), X(q.gx), Y(q.gy)];
      const along = Math.abs(px - qx) < Math.abs(py - qy), dx = along ? 1 : 0, dy = along ? 0 : 1;
      things.push({ ends: [a, b], gx: [p.gx, q.gx], gy: [p.gy, q.gy], polys: [[at(px - dx, py - dy), at(qx - dx, qy - dy), at(qx + dx, qy + dy), at(px + dx, py + dy)]], line: [px, py, qx, qy] });
    }
    const wanted = [new Set(), new Set()];
    for (const t of towers) {
      const [tx, ty] = [X(t.gx), Y(t.gy)], mine = building(t.tower).map((p) => move(p, at(tx, ty)));
      for (const o of things) {
        if (o.id === t.id || o.ends?.includes(t.id)) continue;
        // only what lies wholly on a line behind can be moved out of the way
        const back = [Math.max(...o.gx) < t.gx, Math.max(...o.gy) < t.gy];
        if (!back[0] && !back[1]) continue;
        const cx = o.line ? (o.line[0] + o.line[2]) / 2 : X(o.gx[0]), cy = o.line ? (o.line[1] + o.line[3]) / 2 : Y(o.gy[0]);
        if (cx + cy > tx + ty + 0.1 || !mine.some((m) => o.polys.some((p) => meet(m, p)))) continue;
        for (const k of [0, 1]) if (back[k]) wanted[k].add([t.gx, t.gy][k]);
      }
    }
    if (!wanted[0].size && !wanted[1].size) break;
    for (const k of [0, 1]) for (const b of wanted[k]) gaps[k].set(b, (gaps[k].get(b) || 0) + 0.5);
  }
  return [X, Y];
}
