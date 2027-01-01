// A curving staircase of solid stone treads from p0 (raised) to p1 (ground). Points are tile coordinates.
export function makeStairs({ proj, pts, esc }) {
  // a curving staircase of solid stone treads from P0 (raised, height raise) to P1 (ground). Points are tile coordinates.
  function stairs({ id, p0, c0, c1, p1, w = 0.8, n = 18, raise = 64, rail = '#5b3f8c' }) {
    const bz = (t) => { const u = 1 - t; return [0, 1].map((k) => u * u * u * p0[k] + 3 * u * u * t * c0[k] + 3 * u * t * t * c1[k] + t * t * t * p1[k]); };
    const tg = (t) => { const u = 1 - t; return [0, 1].map((k) => 3 * u * u * (c0[k] - p0[k]) + 6 * u * t * (c1[k] - c0[k]) + 3 * t * t * (p1[k] - c1[k])); };
    const side = (t, s) => { const c = bz(t), d = tg(t), L = Math.hypot(d[0], d[1]) || 1; return [c[0] - (d[1] / L) * w * s, c[1] + (d[0] / L) * w * s]; };
    let out = `<g class="stairs" data-stairs="${esc(id)}">`;
    const rails = [[], []];
    for (let i = 0; i < n; i++) {
      const t0 = i / n, t1 = (i + 1) / n, z = raise * (1 - (i + 1) / n) + 0.4;
      const q = [side(t0, -1), side(t0, 1), side(t1, 1), side(t1, -1)]; // a0 b0 b1 a1
      const cen = [(q[0][0] + q[1][0] + q[2][0] + q[3][0]) / 4, (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4];
      let faces = '';
      for (let e = 0; e < 4; e++) {
        const a = q[e], b = q[(e + 1) % 4]; let nx = b[1] - a[1], ny = -(b[0] - a[0]);
        const mx = (a[0] + b[0]) / 2 - cen[0], my = (a[1] + b[1]) / 2 - cen[1]; if (nx * mx + ny * my < 0) { nx = -nx; ny = -ny; }
        if (nx + ny <= 0.001) continue; // faces the camera only
        const cls = Math.abs(ny) >= Math.abs(nx) ? 'walk-s' : 'walk-s2';
        const fp = pts([proj(a[0], a[1], z), proj(b[0], b[1], z), proj(b[0], b[1], 0), proj(a[0], a[1], 0)]);
        faces += `<polygon class="${cls}" points="${fp}"/><polygon class="${cls === 'walk-s' ? 'lt-l' : 'lt-r'}" points="${fp}"/>`;
      }
      out += faces + `<polygon class="walk" points="${pts(q.map((p) => proj(p[0], p[1], z)))}"/><polygon class="lt-f" points="${pts(q.map((p) => proj(p[0], p[1], z)))}"/>`;
      if (i % 2 === 0) for (const s of [0, 1]) { const p = q[s === 0 ? 0 : 1]; rails[s].push([p[0], p[1], z]); }
    }
    for (const r of rails) {
      const line = r.map((p) => proj(p[0], p[1], p[2] + 13)).map((p) => p.join(',')).join(' ');
      out += r.map((p, i) => (i % 2 === 0 ? `<line class="post" x1="${proj(p[0], p[1], p[2])[0]}" y1="${proj(p[0], p[1], p[2])[1]}" x2="${proj(p[0], p[1], p[2] + 13)[0]}" y2="${proj(p[0], p[1], p[2] + 13)[1]}" stroke="${rail}"/>` : '')).join('');
      out += `<polyline class="rail" points="${line}" stroke="${rail}"/>`;
    }
    return out + '</g>';
  }
  return stairs;
}
