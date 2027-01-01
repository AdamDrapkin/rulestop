// Offices that grew into buildings, on the floor. No browser: only the drawing is read. Every name is made up.
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { drawFloor as plain } from '../src/floor.mjs';
import { drawFloor, reset, GREW } from '../src/towers.mjs';

beforeEach(reset);
const HOUR = 3600000, T0 = 1_800_000_000_000;
const member = (id, i) => ({ key: `${id}-${i}`, who: `Agent ${i}`, says: 'Writing', state: i % 2 ? 'idle' : 'working', tag: 'Page', ...(i === 3 ? { sign: 'need' } : {}) });
const room = (id, n, gx, gy, more = {}) => ({ id, kind: id === 'lead' ? 'lead' : 'building', name: id[0].toUpperCase() + id.slice(1), color: '#4a7fb5', gx, gy, raised: false, stuck: false, members: Array.from({ length: n }, (_, i) => member(id, i)), ...more });
const draw = (rooms, at = T0, more = {}) => drawFloor({ rooms, built: at, ...more });
const towerTags = (svg) => [...svg.matchAll(/<g class="tower" [^>]*>/g)].map((m) => m[0]);
const attr = (tag, name) => tag.match(new RegExp(` ${name}="([^"]*)"`))?.[1];
const floorsOf = (svg) => Number(attr(towerTags(svg)[0], 'data-floors'));
const shown = (svg) => (svg.match(/class="storey[ "]/g) || []).length;
const small = () => [room('lead', 2, -1, 0), room('site', 5, 1, 0), room('money', 3, 0, -1), room('vault', 2, -2, -2, { raised: true })];

test('with no room over 16 the drawing is exactly the floor plan', () => {
  for (const paths of [undefined, [[[-1, 0], [0, 0]], [[1, 0], [0, 0]]]]) {
    const args = { rooms: [...small(), room('forms', 16, 0, 1)], built: T0, paths, asks: 2 };
    assert.deepEqual(drawFloor(args), plain(args));
    reset();
  }
});

test('17 is two floors, 33 three, 96 six, 97 and more a skyscraper showing seven', () => {
  for (const [n, floors, kind, see] of [[17, 2, 'house', 2], [33, 3, 'house', 3], [96, 6, 'house', 6], [97, 7, 'skyscraper', 7], [150, 10, 'skyscraper', 7], [1000, 63, 'skyscraper', 7]]) {
    reset();
    const { svg } = draw([...small(), room('forms', n, 0, 1)]);
    assert.equal(towerTags(svg).length, 1, `${n}`);
    assert.equal(floorsOf(svg), floors, `${n}`);
    assert.equal(attr(towerTags(svg)[0], 'data-kind'), kind);
    assert.equal(shown(svg), see, `${n}`);
    assert.ok(!svg.includes('data-plate="forms"'));
  }
});

test('it draws when every room is a building, when the lead room is one, with and without paths', () => {
  const sets = [[room('lead', 20, -1, 0), room('site', 40, 1, 0)], [room('lead', 20, -1, 0), room('vault', 3, -2, -2, { raised: true })], [room('lead', 3, -1, 0), room('vault', 120, -2, -2, { raised: true })]];
  for (const rooms of sets) for (const paths of [undefined, [[[-1, 0], [0, 0]], [[1, 0], [0, 0]]]]) {
    reset();
    const out = draw(rooms, T0, { paths });
    assert.ok(out.svg.endsWith('</g></svg>'));
    assert.ok(!/NaN|undefined|Infinity/.test(out.svg));
  }
});

test('a floor is taken back only after a quiet hour', () => {
  const at = (n, t) => draw([...small(), room('forms', n, 0, 1)], t).svg;
  at(40, T0);
  assert.equal(floorsOf(at(20, T0 + 1000)), 3);
  assert.equal(floorsOf(at(20, T0 + 999 + HOUR)), 3);
  assert.equal(floorsOf(at(20, T0 + 1000 + HOUR)), 2);
  // a break in the quiet starts the hour again
  at(40, T0 + 2 * HOUR);
  at(20, T0 + 2 * HOUR + 1000);
  at(40, T0 + 2 * HOUR + 2000);
  assert.equal(floorsOf(at(20, T0 + 3 * HOUR + 1000)), 3);
  // kept even at 16 or fewer, then back on the plan
  assert.equal(floorsOf(at(4, T0 + 3 * HOUR + 2000)), 3);
  assert.equal(shown(at(4, T0 + 3 * HOUR + 3000)), 3);
  assert.match(at(4, T0 + 4 * HOUR + 2000), /class="tower-away"/); // the last floor lifts off first
  assert.ok(at(4, T0 + 4 * HOUR + 4500).includes('data-plate="forms"'));
});

test('a room that is gone is forgotten after an hour, not before', () => {
  draw([...small(), room('forms', 40, 0, 1)]);
  draw(small(), T0 + 1000);
  assert.equal(floorsOf(draw([...small(), room('forms', 20, 0, 1)], T0 + 2000).svg), 3);
  draw(small(), T0 + 3000);
  assert.equal(floorsOf(draw([...small(), room('forms', 20, 0, 1)], T0 + 2000 + HOUR).svg), 2);
});

test('new floors drop for 2.5 seconds, and the first sight of a room is not growth', () => {
  const at = (n, t) => draw([...small(), room('forms', n, 0, 1)], t);
  assert.ok(!at(20, T0).svg.includes('data-grew'));
  const grown = at(40, T0 + 10000);
  assert.equal(attr(towerTags(grown.svg)[0], 'data-grew'), String(T0 + 10000));
  assert.match(grown.svg, /class="storey tower-drop" data-floor="3" style="--d:0s"/);
  assert.ok(!/class="storey tower-drop" data-floor="[12]"/.test(grown.svg));
  assert.match(grown.svg, /class="tower-dust"/);
  assert.ok(!grown.svg.includes('animation-delay'));
  assert.match(at(40, T0 + 12000).svg, /data-grew/);
  assert.ok(!/data-grew|tower-drop|tower-dust/.test(at(40, T0 + 12500).svg));
  assert.match(grown.css, /#scene \.tower-drop\{animation-name:tower-drop!important/);
  assert.match(grown.css, /prefers-reduced-motion:reduce\)\{#scene \.tower-drop,#scene \.tower-dust\{animation-name:none!important\}#scene \.tower-dust\{display:none\}/);
  assert.match(grown.css, /#scene \.tower\{cursor:pointer\}/);
  assert.match(grown.css, /focus-visible\{outline/);
  assert.equal(GREW, 'office:grew');
});

test('an office that becomes a building grows its second floor', () => {
  draw([...small(), room('forms', 10, 0, 1)]);
  const { svg } = draw([...small(), room('forms', 17, 0, 1)], T0 + 5000);
  assert.match(svg, /data-grew/);
  assert.match(svg, /class="storey tower-drop" data-floor="2"/);
  assert.ok(!svg.includes('class="storey tower-drop" data-floor="1"'));
});

test('a full skyscraper gains a floor with dust only', () => {
  draw([room('forms', 112, 0, 1)]);
  const { svg } = draw([room('forms', 113, 0, 1)], T0 + 5000);
  assert.match(svg, /data-grew/);
  assert.match(svg, /tower-dust/);
  assert.ok(!svg.includes('tower-drop'));
});

// the figures are drawn round 0,0 and moved into place, so groups that are moved are left out of a building's box
function unmoved(markup) {
  let out = '', from = 0, depth = 0, cut = null;
  for (const m of markup.matchAll(/<g(?=[ >])[^>]*>|<\/g>/g)) {
    const open = m[0] !== '</g>';
    if (cut === null && open && m[0].includes(' transform=')) { out += markup.slice(from, m.index); cut = depth; }
    depth += open ? 1 : -1;
    if (cut !== null && !open && depth === cut) { from = m.index + 4; cut = null; }
  }
  return out + markup.slice(from);
}
// shapes on the screen worked out here from the drawn points, not from what towers.mjs says about itself
const points = (markup, dy = 0) => {
  markup = markup.replace(/<polygon class="wshade"[^>]*>/g, ''); // a unit square the style sheet stretches
  const xy = [...markup.matchAll(/points="([^"]*)"/g)].flatMap((m) => m[1].split(' ').map((p) => p.split(',').map(Number)));
  for (const m of markup.matchAll(/<line x1="([^"]*)" y1="([^"]*)" x2="([^"]*)" y2="([^"]*)"/g)) xy.push([+m[1], +m[2]], [+m[3], +m[4]]);
  return xy.map(([x, y]) => [x, y + dy]);
};
const hull = (p) => {
  p = [...p].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (l) => { const h = []; for (const q of l) { while (h.length > 1 && turn(h.at(-2), h.at(-1), q) <= 0) h.pop(); h.push(q); } return h.slice(0, -1); };
  return [...half(p), ...half([...p].reverse())];
};
const meet = (a, b) => {
  for (const p of [a, b]) for (let i = 0; i < p.length; i++) {
    const [x1, y1] = p[i], [x2, y2] = p[(i + 1) % p.length], on = (s) => s.map(([x, y]) => x * (y2 - y1) - y * (x2 - x1)), u = on(a), v = on(b);
    if (Math.max(...u) <= Math.min(...v) + 1 || Math.max(...v) <= Math.min(...u) + 1) return false;
  }
  return true;
};
const groupAt = (world, index) => {
  let depth = 0;
  for (const m of world.slice(index).matchAll(/<g(?=[ >])|<\/g>/g)) { depth += m[0] === '</g>' ? -1 : 1; if (!depth) return world.slice(index, index + m.index); }
  throw new Error('a group that does not close');
};
const groups = (world, start) => [...world.matchAll(start)].map(({ index }) => groupAt(world, index));
function shapes(svg) {
  const world = svg.slice(svg.indexOf('<g id="world">'));
  // an office is everything drawn in its plate, raised as the plate is
  const offices = groups(world, /<g class="plate"/g).map((plate) => hull(points(unmoved(plate.replace(/ transform="translate\(0,[^"]*"/, '')), Number(plate.match(/transform="translate\(0,(-?[\d.]+)\)"/)[1]))));
  const corridors = [...world.matchAll(/<polygon points="[^"]*" fill="#5A5F8F"\/>(?!<polygon points="[^"]*" fill="none")/g)].map((m) => hull(points(m[0])));
  const signs = [...world.matchAll(/<g class="towersign" transform="translate\(([^,]+),([^)]+)\)"[^>]*><rect x="([^"]+)" y="-32" width="([^"]+)"/g)]
    .map(([, x, y, dx, w]) => [[+x + +dx, +y - 32], [+x + +dx + +w, +y - 32], [+x + +dx + +w, +y], [+x + +dx, +y]]);
  // a building without its paved square and its soft shadow
  const towers = groups(world, /<g class="tower" /g).map((g) => hull(points(unmoved(groups(g, /<g class="plaza"/g).reduce((s, plaza) => s.replace(plaza, ''), g)))));
  return { offices, corridors, signs, towers };
}

test('no building or sign covers an office or another building', () => {
  const paths = [[[-1, 0], [0, 0]], [[1, 0], [0, 0]], [[0, -1], [0, 0]], [[0, 1], [0, 0]], [[-2, 0], [-1, 0]]];
  const layouts = [
    [...small(), room('forms', 17, 0, 1)],
    [...small(), room('forms', 150, 0, 1), room('maps', 40, -1, -1), room('mail', 97, 1, 1), room('menus', 20, 1, -1)],
    [room('lead', 4, -1, 0), room('site', 12, 1, 0), room('big', 500, -2, -2, { raised: true }), room('huge', 60, 2, -2, { raised: true }), room('money', 6, 0, -1), room('safe', 4, 2, 2, { raised: true })],
    [room('lead', 30, -1, 0), room('site', 40, 1, 0), room('money', 120, 0, -1)],
  ];
  for (const [i, rooms] of layouts.entries()) for (const p of [undefined, paths]) {
    reset();
    const { svg } = draw(rooms, T0, { paths: p });
    const b = shapes(svg), big = rooms.filter((r) => r.members.length > 16).length;
    assert.equal(b.towers.length, big);
    assert.equal(b.signs.length, big);
    assert.equal(b.offices.length, rooms.length - big);
    const where = `layout ${i}${p ? ' with paths' : ''}`;
    for (const m of [...b.towers, ...b.signs]) for (const o of b.offices) assert.ok(!meet(m, o), `${where}: an office is covered`);
    for (let a = 0; a < big; a++) for (let c = 0; c < big; c++) if (a !== c) {
      assert.ok(!meet(b.towers[a], b.towers[c]), `${where}: buildings ${a} and ${c}`);
      assert.ok(!meet(b.signs[a], b.signs[c]), `${where}: signs ${a} and ${c}`);
    }
    // the view and the home view hold them all
    const [x, y, w, h] = svg.match(/data-home="([^"]*)"/)[1].split(' ').map(Number);
    assert.equal(svg.match(/viewBox="([^"]*)"/)[1], `${x} ${y} ${w} ${h}`);
    for (const [mx, my] of [...b.towers, ...b.signs].flat()) assert.ok(mx >= x && mx <= x + w && my >= y && my <= y + h, `${where}: outside the view`);
  }
});

const onGround = ([x, y]) => [(x / 30 + y / 15) / 2, (y / 15 - x / 30) / 2];
const squares = (svg) => [...svg.matchAll(/<g class="plaza" data-square="([^"]*)"/g)].map((m) => m[1].split(',').map(Number));

test('a building stands on the square of its own office, paved like the walkways', () => {
  const args = (n) => [room('forms', n, -1, 0), room('site', 5, 1, 0), room('money', 3, 0, 1)];
  const before = plain({ rooms: args(16), built: T0 }).svg, { svg } = draw(args(17));
  // nothing stands behind it, so nothing has to move: the square is where the office was
  const [ax, ay] = before.match(/data-plate="forms"[^>]*? data-tag="([^"]+)"/)[1].split(',').map(Number);
  const [[sx, sy]] = squares(svg);
  assert.equal(sx, ax);
  assert.ok(sy > ay && sy < ay + 400, `${sy} against ${ay}`);
  assert.deepEqual([sx, sy], [-390, -195]);
  assert.match(svg, /<g class="plaza"[^>]*><polygon points="[^"]*" fill="#5A5F8F"/);
});

test('every building from two floors up has the glass lift and no stairs, its door on the walkway', () => {
  for (const n of [17, 40, 96, 150]) {
    reset();
    const { svg } = draw([room('forms', n, -1, 0), room('site', 5, 1, 0)]);
    const world = svg.slice(svg.indexOf('<g id="world">')), [tower] = groups(world, /<g class="tower" /g);
    const lifts = { 17: 1, 40: 1, 96: 3, 150: 3 }[n]; // by the true number of floors: 2, 3, 6 and 10
    assert.equal((tower.match(/<g class="lift" /g) || []).length, lifts, `${n}`);
    assert.equal((tower.match(/<g class="car">/g) || []).length, lifts, `${n}`);
    assert.doesNotMatch(tower, /class="(outstairs|step|wayout|walker|stairrail)"/, `${n}`);
    // the sill of the door lies on the paving, at ground level, inside the square
    const [[sx, sy]] = squares(svg).map(onGround);
    for (const [u, v] of points(tower.match(/<polygon class="liftsill"[^>]*>/)[0]).map(onGround)) assert.ok(Math.abs(u - sx) <= 5.5 && v > sy && v <= sy + 5.5, `${n}: sill at ${u},${v}`);
  }
});

test('no building covers the stairs up to a raised office', () => {
  const rooms = [room('lead', 2, -1, -1), room('plans', 49, 0, -1), room('money', 1, -1, 0), room('site', 97, 1, -1), room('check', 17, 1, 0), room('audit', 1, -2, -2, { raised: true })];
  const { svg } = draw(rooms);
  const world = svg.slice(svg.indexOf('<g id="world">')), towers = shapes(svg).towers;
  const treads = [...world.matchAll(/<polygon class="walk" points="[^"]*"\/>/g)].map((m) => hull(points(m[0])));
  assert.ok(treads.length > 20 && towers.length === 3);
  for (const m of towers) assert.equal(treads.filter((s) => meet(m, s)).length, 0, 'a stair is covered');
});

test('a raised office that grew into a building still has a walkway to it', () => {
  const corridors = (svg) => (svg.match(/fill="#5A5F8F"\/><line/g) || []).length;
  const rooms = (n) => [room('lead', 2, -1, -1), room('money', 3, -1, 0), room('audit', n, -2, -2, { raised: true })];
  const before = corridors(draw(rooms(3)).svg);
  reset();
  assert.equal(corridors(draw(rooms(20)).svg), before + 2);
});

test('the people for the inside view travel whole, and no name breaks out', () => {
  const bad = `"'><script>&$& $1`;
  const r = room('forms', 20, 0, 1, { name: bad });
  r.members[0] = { ...r.members[0], who: bad, says: bad };
  const { svg } = draw([...small(), r]);
  assert.ok(!svg.includes('<script>'));
  const tag = towerTags(svg)[0];
  const data = JSON.parse(attr(tag, 'data-inside').replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
  assert.equal(data.name, bad);
  assert.equal(data.floors, 2);
  assert.equal(data.members.length, 20);
  assert.equal(data.members[0].who, bad);
  assert.equal(data.members[3].sign, 'need');
  assert.deepEqual([data.id, data.color, data.night], ['forms', '#4a7fb5', false]);
});

test('time to draw', (t) => {
  for (const n of [16, 97, 150, 1000]) {
    reset();
    const args = { rooms: [...small(), room('forms', n, 0, 1)], built: T0 };
    drawFloor(args);
    const from = performance.now();
    for (let i = 0; i < 5; i++) drawFloor(args);
    t.diagnostic(`${n} people: ${((performance.now() - from) / 5).toFixed(1)} ms`);
  }
});

test('nobody walks inside a building: its square is no room of the walk map', () => {
  const { svg } = draw([...small(), room('forms', 20, 0, 1)]);
  const map = JSON.parse(svg.match(/<g id="walkers" data-map="([^"]*)"/)[1].replace(/&quot;/g, '"'));
  const ids = map.r.map((r) => r[0]);
  assert.ok(ids.includes('site') && !ids.includes('forms'), ids.join());
});
