// Where one can walk, in floor tiles: made from the geometry the floor was drawn with. No drawing and no records here.
// g: the ground; u: each raised office with its stairs; s: where one stands at each desk [x, y, level, room];
// f: floor [x0,y0,x1,y1,cost]; b: what stands there [x0,y0,x1,y1]; h: the round floor's radius.
const n2 = (v) => Math.round(v * 100) / 100;
const rect = (x0, y0, x1, y1, ...more) => [n2(Math.min(x0, x1)), n2(Math.min(y0, y1)), n2(Math.max(x0, x1)), n2(Math.max(y0, y1)), ...more];

// the landing at the foot of a stair, as it is drawn: [x0,y0,x1,y1]
export function landingOf({ to: M, turn }, q) {
  const w = M.cy - M.N / 2, u = M.cx - M.N / 2;
  const [a, b] = q.id === 'right' ? [[M.cx - 0.7, w - 1.05], [M.cx + 0.7, w + 0.2]] : [[u - 1.05, M.cy - 0.7], [u + 0.2, M.cy + 0.7]];
  const p = turn(a), r = turn(b);
  return [Math.min(p[0], r[0]), Math.min(p[1], r[1]), Math.max(p[0], r[0]), Math.max(p[1], r[1])];
}

// towers: [{ id, cx, cy, side, house: [x, y, half], keys, look }]: a building on its square, and who is in it
export function walkMap({ rooms, desks, props, pairs, place, stairs, towers = [], hubR, HW, HD }) {
  const g = { f: [], b: [], h: hubR }, u = [], s = {}, r = [];
  // a way round an office, where one is needed; the floor draws these strips too, so nobody walks on air
  const ways = [], round = new Set();
  const goRound = (id, t) => {
    if (round.has(id)) return; round.add(id);
    const x0 = t.cx - t.N / 2, y0 = t.cy - t.N / 2, x1 = x0 + t.N, y1 = y0 + t.N;
    for (const w of [rect(x0 - 0.9, y0 - 0.9, x1 + 0.9, y0), rect(x0 - 0.9, y1, x1 + 0.9, y1 + 0.9), rect(x0 - 0.9, y0, x0, y1), rect(x1, y0, x1 + 0.9, y1)]) { ways.push(w); g.f.push([...w, 2]); }
  };
  const level = {};
  for (const t of Object.values(rooms)) {
    const X = t.cx - t.N / 2, Y = t.cy - t.N / 2, whole = rect(X, Y, X + t.N, Y + t.N);
    let on = g;
    if (t.raised) { g.b.push(whole); on = { f: [], b: [], st: [], room: t.id, rail: (t.rails || []).map((r) => r.map(n2)) }; u.push(on); }
    level[t.id] = t.raised ? u.length : 0;
    on.f.push([...whole, 3]);
    r.push([t.id, n2(t.cx), n2(t.cy), t.N, level[t.id]]);
    const segs = (gap) => (gap ? [[0, gap[0]], [gap[1], t.N]] : [[0, t.N]]);
    for (const [a, b] of segs(t.wallL)) on.b.push(rect(X, Y + a, X + 0.2, Y + b));
    for (const [a, b] of segs(t.wallR)) on.b.push(rect(X + a, Y, X + b, Y + 0.2));
    for (const p of props) if (p.room === t.id && p.foot) on.b.push(rect(X + p.foot[0], Y + p.foot[1], X + p.foot[2], Y + p.foot[3]));
  }
  for (const d of desks) {
    const lv = level[d.room], on = lv ? u[lv - 1] : g;
    on.b.push(rect(d.x - HW, d.y - 0.92, d.x + HW, d.y + HD));
    if (d.key != null) s[d.key] = [n2(d.x + 1.1), n2(d.y - 0.5), lv, d.room];
  }
  for (const [a, b] of pairs) {
    const A = place(a), B = place(b), along = A.gx === B.gx, ka = along ? 'cy' : 'cx';
    const [lo, hi] = A[ka] < B[ka] ? [A, B] : [B, A], from = lo[ka] + lo.r - 0.6, to = hi[ka] - hi.r + 0.6, m = along ? A.cx : A.cy;
    const way = along ? rect(m - 1, from, m + 1, to, 2) : rect(from, m - 1, to, m + 1, 2);
    g.f.push(way);
    // a long corridor runs under offices it does not serve: one walks round those
    for (const t of Object.values(rooms)) if (t.id !== a && t.id !== b && way[0] < t.cx + t.N / 2 - 0.5 && way[2] > t.cx - t.N / 2 + 0.5 && way[1] < t.cy + t.N / 2 - 0.5 && way[3] > t.cy - t.N / 2 + 0.5) goRound(t.id, t);
  }
  // Alfred and the counter round him
  g.b.push(rect(-0.8, -0.8, 1.05, 1.05));
  for (const st of stairs) {
    const up = u.find((x) => x.room === st.room.id); if (!up) continue;
    const M = st.to;
    for (const q of st.both) {
      const line = Array.from({ length: 17 }, (_, i) => { const p = st.at(q, i / 16); return [n2(p[0]), n2(p[1]), n2(q.raise * (1 - i / 16))]; });
      // the stairs are solid and railed: nobody passes through their side, as wide as they are drawn
      (g.k ||= []).push([q.w, line.map((p) => [p[0], p[1]])]);
      const top = line[0], foot = line[16];
      const dx = st.room.cx - top[0], dy = st.room.cy - top[1], l = Math.hypot(dx, dy) || 1;
      up.st.push({ in: [n2(top[0] + dx / l * 0.45), n2(top[1] + dy / l * 0.45)], line, out: [foot[0], foot[1]] });
      // the landing; with no office there, a walkway on from it to the hall in that place
      g.f.push([...rect(...landingOf(st, q)), 3]);
      if (!M.id) {
        const ax = M.cx - foot[0], ay = M.cy - foot[1], along = Math.abs(ax) < Math.abs(ay), len = Math.abs(along ? ay : ax) + 0.5;
        const land = along ? rect(foot[0] - 0.7, foot[1] - Math.sign(ay) * 0.7, foot[0] + 0.7, foot[1] + Math.sign(ay) * len) : rect(foot[0] - Math.sign(ax) * 0.7, foot[1] - 0.7, foot[0] + Math.sign(ax) * len, foot[1] + 0.7);
        g.f.push([...land, 3]); ways.push(land);
      }
    }
  }
  // a building: its square is paved, the house and the lift on it are solid, and everybody in it stands at its door
  const t = towers.map(({ id, cx, cy, side, house: [x, y, half], keys, look }) => {
    g.f.push([...rect(cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2), 2]);
    g.b.push(rect(x - half, y - half, x + half, y + half), rect(x + half, y + half - 2.6, x + half + 1.5, y + half - 0.7));
    for (const k of keys) s[k] = [n2(x), n2(y + half + 0.5), 0, id];
    return [id, n2(x), n2(y), half * 2, look];
  });
  return { map: { g, u, s, r, t, front: [1.35, 1.35, 0] }, ways };
}
