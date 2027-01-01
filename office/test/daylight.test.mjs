// The light in the office follows the day: wall shadows, soft shadows in bad weather, lamps only where someone works.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import vm from 'node:vm';
import { drawFloor } from '../src/floor.mjs';

const read = (f) => fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const man = (key, state) => ({ key, label: key, who: key, says: state, state });
const office = (states) => drawFloor({ rooms: states.map((s, i) => ({ id: 'r' + i, kind: i % 2 ? 'checking' : 'writing', name: 'Room ' + i, color: '#8899cc', gx: i ? 1 : -1, gy: i > 1 ? 1 : 0, members: [man('m' + i, s)] })) });
const lamps = (svg) => Object.fromEntries([...svg.matchAll(/class="roomlamp" data-lamp="([^"]+)" data-lit="(\d)"/g)].map((m) => [m[1], m[2]]));

test('a lamp is lit only in a room where someone works', () => {
  assert.deepEqual(lamps(office(['working', 'idle', 'working']).svg), { r0: '1', r1: '0', r2: '1' });
});
test('with nobody at work no lamp is lit and none is drawn glowing', () => {
  const f = office(['idle', 'idle']);
  assert.deepEqual(lamps(f.svg), { r0: '0', r1: '0' });
  assert.match(f.css, /\.roomlamp\[data-lit="0"\]\{opacity:0\}/);
  assert.match(f.css, /\.roomlamp\{[^}]*opacity:var\(--poolo,0\)/);
});
test('each room has wall shadows that follow the light and stay on its own floor', () => {
  const f = office(['working', 'idle']);
  assert.ok((f.svg.match(/class="wshade"/g) || []).length >= 4);
  assert.equal((f.svg.match(/<clipPath id="wclip\d+"/g) || []).length, 2);
  assert.match(f.css, /\.wshade\{[^}]*matrix\([^}]*var\(--cdx[^}]*var\(--ck/);
});
test('shadows turn with the hour and with the city', () => {
  const run = (iso, lat, lon) => {
    const style = {}, w = { __skyMs: Date.parse(iso), __skyHome: { lat, lon } };
    const doc = { body: { setAttribute() {}, style: { setProperty: (k, v) => { style[k] = v; } } }, getElementById: (id) => (id === 'scene' ? { getAttribute: () => null } : null) };
    vm.runInNewContext(read('src/light.js'), { window: w, document: doc, setInterval: () => 0, Date, Math }); w.__paint(); return [style['--cdx'], style['--ck'], style['--shx']].join();
  };
  const am = run('2026-06-21T13:00:00Z', 40, -74), pm = run('2026-06-21T21:00:00Z', 40, -74), tokyo = run('2026-06-21T13:00:00Z', 35, 139);
  assert.notEqual(am, pm); assert.notEqual(am, tokyo);
});

// daylight.js in a small stand-in for the page
function page({ still = false, hidden = false } = {}) {
  const watch = [], animated = [], attrs = new Set();
  const lamp = (id, lit) => ({ getAttribute: (a) => (a === 'data-lamp' ? id : String(lit)), animate: (k, o) => animated.push({ id, from: k[0].opacity, to: k[1].opacity, o }), parentNode: { querySelectorAll: () => [] } });
  let shown = [];
  const floor = { querySelectorAll: () => shown }, sky = { dataset: { wx: 'clear' } };
  const body = { toggleAttribute: (n, on) => (on ? attrs.add(n) : attrs.delete(n)), style: { getPropertyValue: () => '0.8' } };
  const document = { hidden, body, getElementById: (id) => (id === 'floor' ? floor : id === 'lifesky' ? sky : null) };
  floor.parentNode = body;
  class MutationObserver { constructor(f) { this.f = f; } observe(el, o) { watch.push({ el, o, f: this.f }); } disconnect() {} }
  vm.runInNewContext(read('src/daylight.js'), { document, MutationObserver, matchMedia: () => ({ matches: still }), parseFloat });
  const weather = (wx) => { sky.dataset.wx = wx; watch.filter((w) => w.el === sky).forEach((w) => w.f([])); };
  const redraw = (map) => { shown = Object.entries(map).map(([id, l]) => lamp(id, l)); watch.filter((w) => w.el === floor).forEach((w) => w.f([])); };
  return { attrs, animated, weather, redraw };
}
test('shadows are soft in cloud, rain and fog, not under a clear sky', () => {
  const p = page();
  for (const wx of ['cloudy', 'rain', 'heavy', 'storm', 'snow', 'fog']) { p.weather(wx); assert.ok(p.attrs.has('data-soft'), wx); p.weather('clear'); assert.ok(!p.attrs.has('data-soft'), wx + ' then clear'); }
  for (const wx of ['partly', 'plain']) { p.weather(wx); assert.ok(!p.attrs.has('data-soft'), wx); }
  const f = office(['working']);
  assert.match(f.css, /body\[data-soft\] #scene \.cast\{/); assert.match(f.css, /body\[data-soft\] #scene #wsh0\{/);
});
test('a lamp fades in and out after a redraw and never at the first drawing', () => {
  const p = page();
  p.redraw({ a: 1, b: 0 }); assert.equal(p.animated.length, 0);
  p.redraw({ a: 0, b: 1 });
  assert.deepEqual(p.animated.map((x) => [x.id, x.from, x.to]), [['a', 0.8, 0], ['b', 0, 0.8]]);
  p.redraw({ a: 0, b: 1 }); assert.equal(p.animated.length, 2);
});
test('no fading for less motion or a hidden page', () => {
  for (const o of [{ still: true }, { hidden: true }]) { const p = page(o); p.redraw({ a: 0 }); p.redraw({ a: 1 }); assert.equal(p.animated.length, 0); }
});
test('changes are slow, in few steps, and not at all for less motion', () => {
  const { css } = office(['working']);
  assert.match(css, /transition:[^;}]*8s steps\(16/);
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[^}]*transition:none/);
});

test('a shadow of a desk or a person stays on its own floor', () => {
  const { svg } = office(['working', 'idle']);
  const casts = svg.match(/<ellipse class="cast"[^>]*style="--r:34"/g) || [], clipped = svg.match(/<g clip-path="url\(#wclip\d+\)"><ellipse class="cast"[^>]*style="--r:34"/g) || [];
  assert.ok(casts.length > 0);
  assert.equal(clipped.length, casts.length);
});
