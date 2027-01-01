// What walking costs, for 1, 41 and 130 people: node test/walk-cost.mjs. Not a test; it prints numbers.
import '../src/walk.js';
import { office, mapOf } from './walk-offices.mjs';

const W = globalThis.OfficeWalk;
for (const [n, kinds] of [[1, 1], [41, 'ours'], [130, 30]]) {
  const svg = office(n, kinds, { raised: n > 100 }).svg;
  const bytes = Buffer.byteLength(/<g id="walkers"[^>]*><\/g>/.exec(svg)[0]);
  const map = mapOf(svg), keys = Object.keys(map.s).filter((k) => k !== ':main').slice(0, 6);
  let t = performance.now(); W.grid(map.g); const grid = performance.now() - t;
  const times = (keys.length ? keys : [':main']).map((k) => { t = performance.now(); W.route(map, map.s[':main'], k === ':main' ? map.front : map.s[k]); return performance.now() - t; });
  // one tick's arithmetic for everyone; the writes to the page are not in it
  t = performance.now(); for (let i = 0; i < 1000; i++) for (const k of Object.keys(map.s)) W.pose(k, i); const tick = (performance.now() - t) / 1000;
  let writes = 0; for (let i = 1; i <= 1000; i++) for (const k of Object.keys(map.s)) if (W.pose(k, i) !== W.pose(k, i - 1)) writes++;
  console.log(`${n} people: map ${bytes} B of ${Buffer.byteLength(svg)} B, grid ${grid.toFixed(1)} ms, route ${(times.reduce((a, b) => a + b) / times.length).toFixed(1)} ms (worst ${Math.max(...times).toFixed(1)}), tick ${tick.toFixed(3)} ms, poses changed per tick ${(writes / 1000).toFixed(1)}`);
}
