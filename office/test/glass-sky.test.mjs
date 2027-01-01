// Glass that takes its colour from the sky: the words on the clear glass, on Solid and on the boxes that open, in every
// weather at noon, dusk and midnight; and no fixed navy left for any of them.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import vm from 'node:vm';
import { ratio } from './contrast.mjs';
const read = (f) => fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const light = () => { const window = {}; vm.runInNewContext(read('src/light.js'), { window, document: { getElementById: () => null }, setInterval: () => 0, Date, Math }); return window; };
const KINDS = ['plain', 'clear', 'partly', 'cloudy', 'rain', 'heavy', 'storm', 'snow', 'fog'], TIMES = { noon: 28, dusk: -2, midnight: -60 };
const over = (top, a, under) => under.map((u, i) => top[i] * a + u * (1 - a));
const cut = (c) => c.map((v) => Math.max(0, Math.min(255, v)));
const through = (x, v) => { const y = 0.213 * v[0] + 0.715 * v[1] + 0.072 * v[2]; return cut(cut(v.map((q) => y + x.s * (q - y))).map((q) => (x.c * q + 127.5 * (1 - x.c)) * x.b)); };

test('words on the clear glass and the boxes (--g) and on Solid (--gs), every weather at noon, dusk and midnight', () => {
  const w = light(), low = [];
  for (const [when, al] of Object.entries(TIMES)) for (const kind of KINDS) {
    const x = w.__glassAt(al, kind), ink = x.light ? [21, 25, 54] : [255, 255, 255], sky = w.__skyAt(al);
    for (const v of [[255, 255, 255], [0, 0, 0], [255, 255, 0], [0, 255, 255], sky.top, sky.foot]) {
      const bg = over(x.g, x.a, through(x, [...v])), r = ratio(ink, bg); if (r < 4.5) low.push(`${when} ${kind} glass ${v} ${r.toFixed(2)}`);
    }
    for (const [name, pale, least] of [['solid', 1, 4.8], ['solid, the paler words', 0.94, 4.5]]) { const r = ratio(over(ink, pale, x.solid), x.solid); if (r < least) low.push(`${when} ${kind} ${name} ${r.toFixed(2)}`); }
  }
  assert.deepEqual(low, []);
});
test('Solid is the colour of its own sky, not one colour for all', () => {
  const w = light(), seen = new Set();
  for (const al of Object.values(TIMES)) for (const kind of KINDS) seen.add(w.__glassAt(al, kind).solid.join());
  assert.ok(seen.size > 12, `${seen.size} colours`);
  assert.ok(w.__glassAt(28, 'fog').solid[0] > 100 && w.__glassAt(28, 'clear').solid[2] > w.__glassAt(28, 'clear').solid[0]);
});
test('the page sets --gs beside --g and --gd', () => {
  const set = {}, window = { matchMedia: () => ({ matches: false }) };
  vm.runInNewContext(read('src/light.js'), { window, document: { getElementById: () => null, documentElement: { style: { setProperty: (k, v) => { set[k] = v; } }, dataset: {} } }, setInterval: () => 0, Date, Math });
  window.__glass(28, 'clear');
  assert.equal(set['--gs'], window.__glassAt(28, 'clear').solid.join(' '));
});
test('no fixed navy is left: not in a style sheet, and the boxes are the panels\' glass', () => {
  for (const f of ['assets/look.css', ...fs.readdirSync(new URL('../src/', import.meta.url)).filter((n) => /\.(css|js|mjs)$/.test(n)).map((n) => 'src/' + n)])
    assert.doesNotMatch(read(f), /#1E214E|rgb\(30[ ,]+33[ ,]+78\b/i, f);
  const css = read('assets/look.css'), box = css.split('\n').find((l) => l.startsWith('html #pop>div,'));
  assert.match(box, /rgb\(var\(--g\)\/\.55\)/); assert.match(box, /backdrop-filter:var\(--gf\)/);
  assert.doesNotMatch(css, /#FFFDF8;-webkit-backdrop-filter:none/, 'no box turns white in Solid');
});

// found by looking: Search is a deep glass under every sky, so its paler words stay pale under a light sky too
test('Search keeps pale words on its deep glass under a light sky', () => {
  const line = read('src/search.css').split('\n').find((l) => l.startsWith('#find{')), w = light(), low = [];
  const m = line.match(/--sec:rgb\(255 255 255\/(\.\d+)\)/); assert.ok(m, 'Search takes the page\'s --sec, which is dark under a light sky');
  for (const [when, al] of Object.entries(TIMES)) for (const kind of KINDS) {
    const x = w.__glassAt(al, kind), sky = w.__skyAt(al);
    for (const v of [sky.top, sky.foot, [255, 255, 255]]) { const bg = over(x.deep, 0.82, through(x, [...v])), r = ratio(over([255, 255, 255], Number(m[1]), bg), bg); if (r < 4.5) low.push(`${when} ${kind} ${v} ${r.toFixed(2)}`); }
  }
  assert.deepEqual(low, []);
});
test('"Needs you" and "Stuck" on Alerts can be read on the glass of a darker sky, clear and Solid', () => {
  const m = read('assets/look.css').match(/html:not\(\[data-sky=light\]\) #alerts \.al-kind:is\(\.k-need,\.k-stuck\)\{color:#([0-9A-F]{6})\}/);
  assert.ok(m, 'the amber words have their own colour there');
  const ink = [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)), w = light(), low = [];
  for (const [when, al] of Object.entries(TIMES)) for (const kind of KINDS) {
    const x = w.__glassAt(al, kind), sky = w.__skyAt(al); if (x.light) continue;
    for (const v of [sky.top, sky.foot, [255, 255, 255]]) { const r = ratio(ink, over(x.g, x.a, through(x, [...v]))); if (r < 4.5) low.push(`${when} ${kind} glass ${v} ${r.toFixed(2)}`); }
    const r = ratio(ink, x.solid); if (r < 4.5) low.push(`${when} ${kind} solid ${r.toFixed(2)}`);
  }
  assert.deepEqual(low, []);
});

// measured on the screen: the dark amber of a light sky was 4.2 to 1 on Solid at noon in fog and snow
test('under a light sky those words are darker than the other amber', () => {
  const m = read('assets/look.css').match(/html\[data-sky=light\] #alerts \.al-kind:is\(\.k-need,\.k-stuck\)\{color:#([0-9A-F]{6})\}/);
  assert.ok(m, 'no colour of their own under a light sky');
  const ink = [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)), w = light();
  for (const al of Object.values(TIMES)) for (const kind of KINDS) { const x = w.__glassAt(al, kind); if (x.light) assert.ok(ratio(ink, x.solid) >= 4.5, `${kind} ${ratio(ink, x.solid)}`); }
});
