// Offices that grew into buildings, drawn in the floor's own style: the same projection, the same sun and shade
// (the lt- classes light.js paints), the same people. It draws only what it is handed. No sound, no state.
import { seated, HEADS } from './people.mjs';
import { FLOOR_HIGH } from './tower-room.mjs';

export const PER_FLOOR = 16; // four by four
export const HOUSE_MOST = 6; // floors a house can have
export const SKY_SHOWN = 7; // floors a skyscraper shows from outside, never more

/** What this many people need: an office, a house of 2 to 6 floors, or a skyscraper. */
export function shape(people) {
  const floors = Math.max(1, Math.ceil(people / PER_FLOOR));
  const kind = floors === 1 ? 'office' : floors <= HOUSE_MOST ? 'house' : 'skyscraper';
  return { kind, floors, shown: kind === 'skyscraper' ? SKY_SHOWN : floors };
}

/** How many glass lifts a building of this many floors has: a third at most, and none on a single floor. */
export const drawnLifts = (floors) => (floors >= 5 ? 3 : floors === 4 ? 2 : floors >= 2 ? 1 : 0);

const TW = 60, TH = 30;
const f1 = (n) => Math.round(n * 10) / 10;
export const proj = (x, y, z = 0) => [f1((x - y) * TW / 2), f1((x + y) * TH / 2 - z)];
const pts = (a) => a.map((p) => p.join(',')).join(' ');
const poly = (p, fill, extra = '') => `<polygon points="${pts(p)}" fill="${fill}"${extra}/>`;
const lt = (p, k) => `<polygon class="lt-${k}" points="${pts(p)}"/>`;
const face = (p, fill, k, extra = '') => poly(p, fill, extra) + lt(p, k);
const line = (a, b, col, w, extra = '') => `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${col}" stroke-width="${w}"${extra}/>`;
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
export const mix = (h, o, t) => '#' + hex(h).map((v, i) => Math.round(v * (1 - t) + hex(o)[i] * t).toString(16).padStart(2, '0')).join('');
const darken = (h, t) => mix(h, '#2a2118', t);
const lighten = (h, t) => mix(h, '#ffffff', t);
export const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\u2014/g, ', ');
export function box(x0, y0, x1, y1, z0, z1, top, left = darken(top, 0.12), right = darken(top, 0.24)) {
  const T = [proj(x0, y0, z1), proj(x1, y0, z1), proj(x1, y1, z1), proj(x0, y1, z1)];
  const L = [proj(x0, y1, z1), proj(x1, y1, z1), proj(x1, y1, z0), proj(x0, y1, z0)];
  const R = [proj(x1, y1, z1), proj(x1, y0, z1), proj(x1, y0, z0), proj(x1, y1, z0)];
  return face(L, left, 'l') + face(R, right, 'r') + face(T, top, 't');
}
/** The team's carpet under these desks ([u, v] each), on a floor whose back corner is (x, y, z). */
export function rug(desks, { x = 0, y = 0, z = 0, color, most = [99, 99] }) {
  if (!desks.length) return '';
  const us = desks.map((d) => d[0]), vs = desks.map((d) => d[1]);
  const r = [Math.max(0.2, Math.min(...us) - 1.1), Math.max(0.2, Math.min(...vs) - 1.3), Math.min(most[0], Math.max(...us) + 1.1), Math.min(most[1], Math.max(...vs) + 0.8)].map(f1);
  return poly(rugPoints(r, x, y, z), mix(color, '#ffffff', 0.3), ` class="rug" data-rug="${r.join(',')}" data-at="${x},${y},${z}" stroke="${mix(color, '#ffffff', 0.6)}" stroke-width="1.6"`);
}
export const rugPoints = ([u0, v0, u1, v1], x, y, z) => [proj(x + u0, y + v0, z), proj(x + u1, y + v0, z), proj(x + u1, y + v1, z), proj(x + u0, y + v1, z)];
// a flat panel on the front-left face (y fixed, running along x) or the front-right face (x fixed, running along y)
const onL = (y, a, b, z0, z1) => [proj(a, y, z1), proj(b, y, z1), proj(b, y, z0), proj(a, y, z0)];
const onR = (x, a, b, z0, z1) => [proj(x, a, z1), proj(x, b, z1), proj(x, b, z0), proj(x, a, z0)];

// The sky in a window or a glass front: the page's own colours (light.js) and its weather (data-wx on #lifesky,
// sky-draw.js), followed by the style sheet alone, so a change reaches every pane that is open.
const WX = (kinds, what) => kinds.split(' ').map((k) => `:root:has(#lifesky[data-wx=${k}]) .skypane ${what}`).join(',');
const SKY_CSS = `.skypane :is(.wxveil,.wxcloud,.wxfog,.wxrain,.wxsnow,.wxbolt){display:none}
${WX('partly cloudy rain heavy storm snow', '.wxcloud')},${WX('cloudy rain heavy storm snow', '.wxveil')},${WX('fog', '.wxfog')},${WX('rain heavy storm', '.wxrain')},${WX('snow', '.wxsnow')},${WX('storm', '.wxbolt')}{display:inline}
.skypane .wxveil{fill:#6c7492;opacity:.55}.skypane .wxcloud{fill:#e2e6f2;opacity:.75}body[data-tod=night] .skypane .wxcloud{fill:#8088b8}
${WX('rain', '.wxveil')}{fill:#465070}${WX('heavy', '.wxveil')}{fill:#465070;opacity:.7}${WX('storm', '.wxveil')}{fill:#1e1c36;opacity:.8}
${WX('rain heavy storm', '.wxcloud')}{fill:#8c96b4}
.skypane .wxfog{fill:#c4c8d6;opacity:.75}body[data-tod=night] .skypane .wxfog{fill:#8a90ae}
.skypane .wxrain{stroke:#d6e2ff;stroke-width:1.2;opacity:.8;animation:pane-fall .5s linear infinite}${WX('heavy storm', '.wxrain')}{stroke-width:1.9;animation-duration:.35s}
.skypane .wxsnow{fill:#fff;animation:pane-fall 2.4s linear infinite}.skypane .wxbolt{fill:none;stroke:#f4f1ff;stroke-width:1.6;opacity:0;animation:pane-flash 9s linear infinite}
@keyframes pane-fall{from{transform:translateY(0)}to{transform:translateY(20px)}}@keyframes pane-flash{0%,5%,100%{opacity:0}1%,3%{opacity:1}2%{opacity:.25}}
:root:has(#lifesky.still) .skypane *{animation-play-state:paused}
@media (prefers-reduced-motion:reduce){.skypane *{animation:none!important}}`;
/** The weather in one pane w by h whose top left is at [x, y] and whose top edge drops by slope; clipped to it. */
export function skyPane([x, y], w, h, slope) {
  let rain = '', snow = '';
  // the same drops every 20 down, so the slide joins up unseen
  for (let i = 0; i < w / 9; i++) for (let v = (i * 7) % 20 - 20; v < h; v += 20) {
    rain += `M${f1(i * 9 + 4)},${v}l-2,8`;
    snow += `<circle cx="${f1(i * 9 + 3 + (i % 3) * 2)}" cy="${v + 4}" r="${i % 2 ? 1.1 : 1.8}"/>`;
  }
  const cloud = (cx, cy, r) => `<ellipse cx="${f1(cx)}" cy="${f1(cy)}" rx="${r}" ry="${f1(r * 0.36)}"/><ellipse cx="${f1(cx + r * 0.1)}" cy="${f1(cy - r * 0.24)}" rx="${f1(r * 0.55)}" ry="${f1(r * 0.34)}"/>`;
  return `<g class="skypane" transform="matrix(1,${slope},0,1,${x},${y})" pointer-events="none"><svg width="${f1(w)}" height="${f1(h)}" overflow="hidden"><rect class="wxveil" width="100%" height="100%"/><g class="wxcloud">${cloud(w * 0.24, h * 0.3, 17)}${cloud(w * 0.76, h * 0.22, 21)}</g><rect class="wxfog" width="100%" height="100%"/><path class="wxrain" d="${rain}"/><g class="wxsnow">${snow}</g><polyline class="wxbolt" points="${f1(w * 0.6)},0 ${f1(w * 0.52)},${f1(h * 0.3)} ${f1(w * 0.63)},${f1(h * 0.36)} ${f1(w * 0.5)},${f1(h * 0.7)}"/></svg></g>`;
}

export const DEFS = `<style>${SKY_CSS}</style>
<linearGradient id="towersky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--sky0,#bfe0fb)"/><stop offset="1" style="stop-color:var(--sky1,#e8f4ff)"/></linearGradient>
<radialGradient id="towershadow"><stop offset="0" stop-color="#14102a" stop-opacity=".55"/><stop offset=".65" stop-color="#14102a" stop-opacity=".3"/><stop offset="1" stop-color="#14102a" stop-opacity="0"/></radialGradient>
<linearGradient id="towerglass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d8efff" stop-opacity=".16"/><stop offset="1" stop-color="#7fb0e0" stop-opacity=".03"/></linearGradient>`;

// one person at a desk right behind the glass, small enough to fit under the slab above
function worker(x, y, z, a, s, n) {
  const [PX, PY] = proj(x, y - 0.42, z), working = a.state === 'working';
  const hands = working ? [proj(x + 0.12, y - 0.12, z + 15), proj(x + 0.34, y - 0.1, z + 15)] : [proj(x - 0.1, y - 0.12, z + 14)];
  const fig = seated(PX, PY, a.look || HEADS.building, { working, hands, mug: true, n });
  const [ox, oy] = proj(x, y, z), small = (g) => `<g transform="translate(${ox},${oy}) scale(${s}) translate(${-ox},${-oy})">${g}</g>`;
  const screen = poly(onL(y + 0.16, x - 0.6, x - 0.16, z + 16, z + 27), a.sign ? MARK[a.sign] : '#3a3d4d')
    + (working && !a.sign ? line(proj(x - 0.55, y + 0.16, z + 29), proj(x - 0.08, y + 0.16, z + 29), '#FFE7A0', 2.4) : '');
  // whoever wants the owner has a mark over their head that the glass does not dim
  const [mx, my] = proj(x, y - 0.42, z + 50), mark = a.sign ? `<circle cx="${mx}" cy="${my - 10}" r="9" fill="${MARK[a.sign]}" stroke="#1E1B16" stroke-width="2"/>` : '';
  // whoever is done has left the desk: they are on their way to the front desk
  if (a.sign === 'done') return box(x - 0.55, y - 0.2, x + 0.5, y + 0.28, z, z + 13, '#DDB374') + screen + mark;
  return small(fig.body) + box(x - 0.55, y - 0.2, x + 0.5, y + 0.28, z, z + 13, '#DDB374') + screen + small(fig.arms.replace(/<g class="badge"[\s\S]*?<\/g>/, '')) + mark;
}

const MARK = { need: '#FFD27A', error: '#FF8D7A', stopped: '#DDE0E8', silent: '#F7B27A', done: '#B4ECC9' };
const FH = FLOOR_HIGH, SLAB = 7;
// the seven windows of a floor, as shares of the footprint: four on the left front, three on the right
const WINDOWS = [[0.125, 1], [0.375, 1], [0.625, 1], [0.875, 1], [1, 0.625], [1, 0.375], [1, 0.125]];

/** One floor: the room, the people at its windows, and the glass in front. Whoever wants the owner sits at a window. */
function storey({ x0, y0, N, z, people, color, night, first }) {
  const x1 = x0 + N, y1 = y0 + N, top = z + FH;
  const lit = people.some((a) => a.state === 'working');
  const wall = lit ? (night ? '#F4CF86' : '#575275') : (night ? '#34335a' : '#6f6c86');
  let o = face([proj(x0, y0, z), proj(x1, y0, z), proj(x1, y1, z), proj(x0, y1, z)], lit && night ? '#D9A966' : '#A88F6C', 't');
  o += poly(onL(y1 - 1.5, x0, x1, z, top), darken(wall, 0.1)) + poly(onR(x1 - 1.5, y0, y1, z, top), darken(wall, 0.2));
  const seats = [...people.keys()].sort((p, q) => Number(!!people[q].sign) - Number(!!people[p].sign) || p - q).slice(0, WINDOWS.length)
    .map((i, w) => ({ w: WINDOWS[w], a: people[i], n: first + i })).sort((p, q) => (p.w[0] + p.w[1]) - (q.w[0] + q.w[1]));
  // the carpet under the desks, growing with the number on this floor
  o += rug(seats.map((p) => [N * p.w[0] - (p.w[0] === 1 ? 0.7 : 0), N * p.w[1] - (p.w[1] === 1 ? 0.6 : 0)]), { x: x0, y: y0, z, color, most: [N - 0.1, N - 0.1] });
  // a lamp over every window where someone works
  for (const p of seats) if (p.a.state === 'working') { const [lx, ly] = proj(x0 + N * p.w[0] - (p.w[0] === 1 ? 0.7 : 0), y0 + N * p.w[1] - (p.w[1] === 1 ? 0.7 : 0), z + 40); o += `<circle cx="${lx}" cy="${ly}" r="24" fill="url(#glow)" opacity="${night ? 0.95 : 0.6}"/>`; }
  for (const p of seats) o += worker(x0 + N * p.w[0] - (p.w[0] === 1 ? 0.7 : 0), y0 + N * p.w[1] - (p.w[1] === 1 ? 0.6 : 0), z, p.a, 0.8, p.n);
  // glass, reflections, frames
  // the glass mirrors the sky, thin enough that the people behind it are seen
  for (const [panel, left, slope] of [[onL(y1, x0, x1, z, top), 0, 0.5], [onR(x1, y0, y1, z, top), 1, -0.5]]) o += poly(panel, 'url(#towersky)', ' opacity=".3"') + `<g opacity=".55">${skyPane(panel[left], N * TW / 2, FH, slope)}</g>` + poly(panel, 'url(#towerglass)');
  o += poly([proj(x0 + N * 0.1, y1, z), proj(x0 + N * 0.16, y1, z), proj(x0 + N * 0.36, y1, top), proj(x0 + N * 0.3, y1, top)], '#fff', ' opacity=".13"')
    + poly([proj(x1, y1 - N * 0.56, z), proj(x1, y1 - N * 0.62, z), proj(x1, y1 - N * 0.82, top), proj(x1, y1 - N * 0.76, top)], '#fff', ' opacity=".11"');
  for (let i = 1; i < 4; i++) o += line(proj(x0 + N * i / 4, y1, z), proj(x0 + N * i / 4, y1, top), '#f4efe6', 2) + line(proj(x1, y0 + N * i / 4, z), proj(x1, y0 + N * i / 4, top), '#d9d3c6', 2);
  // the slab above, with the office's colour along it
  o += '<g class="slab">' + face(onL(y1, x0, x1, top - SLAB, top), '#F4EFE6', 'l') + face(onR(x1, y0, y1, top - SLAB, top), '#D9D2C4', 'r');
  o += poly(onL(y1, x0, x1, top - SLAB, top - SLAB + 3), color) + poly(onR(x1, y0, y1, top - SLAB, top - SLAB + 3), darken(color, 0.2)) + '</g>';
  return o;
}

// a glass lift on the right face: rails the whole height, one car that moves, its door at the bottom on the walkway.
// The i-th stands behind the one before, far enough that its door has paving in front of it.
const LIFT_STEP = 1.3, NARROW = 1.15; // several share the face, so each is narrower: every door stays on the walkway
function lift({ i, x, y, wide = 1.9, floors, car = 0, look, color }) {
  // glass, car and lid in the building's own colour; the glass stays light, so the people behind it are seen
  const back = mix(color, '#2F3350', 0.25), pane = (q, k) => poly(q, k, ' fill-opacity=".10"');
  const x1 = x + 1.5, y1 = y + wide, H = floors * FH, z = car * FH;
  let o = poly(onL(y, x, x1, 0, H), back, ' opacity=".24"') + poly(onR(x, y, y1, 0, H), darken(back, 0.12), ' opacity=".24"');
  for (const v of [y + wide * 0.24, y1 - wide * 0.24]) o += line(proj(x + 0.2, v, 0), proj(x + 0.2, v, H), '#c9ccd6', 2.4);
  let c = box(x + 0.15, y + 0.15, x1 - 0.15, y1 - 0.15, z, z + 5, '#F4EFE6');
  c += poly(onL(y + 0.15, x + 0.15, x1 - 0.15, z + 5, z + 46), mix(color, '#ffffff', 0.62)) + poly(onR(x + 0.15, y + 0.15, y1 - 0.15, z + 5, z + 46), mix(color, '#ffffff', 0.48));
  const [px, py] = proj(x + 0.8, y + wide / 2, z + 6), L = look;
  if (L) c += `<g transform="translate(${px},${py}) scale(.72)"><path d="M-3,-15 V-1 M3,-15 V-1" stroke="#2F3350" stroke-width="5" stroke-linecap="round"/><path d="M-8,-31 Q-8,-36 -3,-36 H3 Q8,-36 8,-31 L6.5,-15 H-6.5 Z" fill="${L.shirt}"/><ellipse cx="0" cy="-45" rx="7.5" ry="8" fill="${L.skin}"/><path d="M-8,-45 Q-9,-55 0,-54 Q9,-55 8,-45 L5,-50 H-5 Z" fill="${L.hair}"/></g>`;
  c += poly(onL(y1 - 0.15, x + 0.15, x1 - 0.15, z + 5, z + 46), 'url(#towerglass)', ' stroke="#F4EFE6" stroke-width="2"') + poly(onR(x1 - 0.15, y + 0.15, y1 - 0.15, z + 5, z + 46), 'url(#towerglass)', ' stroke="#d9d3c6" stroke-width="2"');
  o += `<g class="car">${c}${box(x + 0.15, y + 0.15, x1 - 0.15, y1 - 0.15, z + 46, z + 52, color)}</g>`;
  o += pane(onL(y1, x, x1, 0, H), color) + pane(onR(x1, y, y1, 0, H), darken(color, 0.12));
  for (const [a, b] of [[x, y1], [x1, y1], [x1, y]]) o += line(proj(a, b, 0), proj(a, b, H), '#e6e9f2', 2.6);
  for (let k = 0; k <= floors; k++) o += line(proj(x, y1, k * FH), proj(x1, y1, k * FH), '#e6e9f2', 1.6, ' opacity=".7"') + line(proj(x1, y1, k * FH), proj(x1, y, k * FH), '#c9ccd6', 1.6, ' opacity=".7"');
  o += box(x - 0.1, y - 0.1, x1 + 0.1, y1 + 0.1, H, H + 8, mix(color, '#ffffff', 0.45));
  // the door, open, facing the front: its sill lies on the paving, so one walks from the walkway into the car
  o += `<polygon class="liftsill" points="${pts([proj(x + 0.1, y1, 0), proj(x1 - 0.1, y1, 0), proj(x1 - 0.1, y1 + 0.7, 0), proj(x + 0.1, y1 + 0.7, 0)])}" fill="#D6D0C6"/>`;
  for (const [a, b] of [[x + 0.1, x + 0.35], [x1 - 0.35, x1 - 0.1]]) o += poly(onL(y1, a, b, 0, 50), '#c9ccd6', ' stroke="#6b6f86" stroke-width="1.5"');
  o += poly(onL(y1, x + 0.05, x1 - 0.05, 50, 56), '#F4EFE6');
  return `<g class="lift" data-lift="${i}" data-door="${(x + 0.75).toFixed(2)},${(y1 + 0.35).toFixed(2)}">${o}</g>`;
}

/** How far above its floor point the building's sign ends, in drawing units: the floor plan leaves this much free. */
export const heightOf = (people, N = 8) => { const s = shape(people); return s.shown * FH + N * TH / 2 + (s.kind === 'skyscraper' ? 150 : 70); };

/**
 * One building seen from outside, standing on the square of side N round (cx, cy).
 * b: { id, name, color, members: [{ state, look, sign }], needs, stuck }. Returns { body, tag } (the tag is its sign).
 */
// grow: { from, ago } when floors from index `from` came `ago` seconds ago: they drop into place with a little dust.
export function building(b, { cx, cy, N = 8, square, night = false, car, floors, grow, shrink }) {
  const s = shape(Math.max(b.members.length, ((floors || 1) - 1) * PER_FLOOR + 1)), x0 = cx - N / 2, y0 = cy - N / 2, x1 = cx + N / 2, y1 = cy + N / 2, color = b.color;
  const [gx, gy] = proj(cx + 0.8, cy + 0.8, 0);
  // its square is paved like the walkways, so whoever comes along one walks straight on into the lift
  let o = '';
  if (square) {
    const [sx, sy, side] = square, r = side / 2, quad = (k) => [proj(sx - r + k, sy - r + k), proj(sx + r - k, sy - r + k), proj(sx + r - k, sy + r - k), proj(sx - r + k, sy + r - k)];
    o += `<g class="plaza" data-square="${f1(proj(sx, sy)[0])},${f1(proj(sx, sy)[1])}">${poly(quad(0), '#5A5F8F')}${poly(quad(0.3), 'none', ' stroke="#8d8fb8" stroke-width="1.5"')}</g>`;
  }
  o += `<ellipse cx="${gx + 30}" cy="${gy + 18}" rx="${N * 38}" ry="${N * 19}" fill="url(#towershadow)"/>`;
  o += box(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5, 0, 5, '#D6D0C6');
  // a skyscraper shows the ground floor, five from the middle and the top: seven, whatever it holds
  const picks = s.kind === 'skyscraper' ? Array.from({ length: SKY_SHOWN }, (_, i) => Math.round(i * (s.floors - 1) / (SKY_SHOWN - 1))) : Array.from({ length: s.floors }, (_, i) => i);
  // however many come at once, the last one starts half a second after the first
  const gap = grow ? Math.min(0.18, 0.5 / Math.max(1, s.shown - grow.from)) : 0.18, at = (seconds) => ` style="animation-delay:${Math.round((seconds - grow.ago) * 100) / 100}s"`;
  const fresh = (i) => (grow && i >= grow.from ? ' tower-drop' : ''), delay = (i) => (fresh(i) ? at((i - grow.from) * gap) : '');
  picks.forEach((floor, i) => {
    o += `<g class="storey${fresh(i)}" data-floor="${floor + 1}"${delay(i)}>${storey({ x0, y0, N, z: i * FH + 5, people: b.members.slice(floor * PER_FLOOR, (floor + 1) * PER_FLOOR), color, night, first: floor * PER_FLOOR + 1 })}</g>`;
  });
  const H = s.shown * FH + 5;
  for (const [a, c] of [[x0, y1], [x1, y1], [x1, y0]]) o += line(proj(a, c, 0), proj(a, c, H), '#F4EFE6', 4);
  // the door, on the ground floor
  o += poly(onL(y1, cx - 0.9, cx + 0.9, 5, 44), mix(color, '#2F3350', 0.55), ' stroke="#F4EFE6" stroke-width="2.4"') + line(proj(cx, y1, 5), proj(cx, y1, 44), '#F4EFE6', 1.6)
    + box(cx - 1.3, y1, cx + 1.3, y1 + 0.8, 46, 50, color);
  // the roof comes down after the last new floor
  if (grow) o += `<g class="tower-drop"${at((s.shown - Math.min(grow.from, s.shown - 1)) * gap)}>`;
  o += `<g class="slab">${box(x0 - 0.25, y0 - 0.25, x1 + 0.25, y1 + 0.25, H, H + 10, '#F4EFE6')}</g>`;
  o += box(x0 + 0.3, y0 + 0.3, x1 - 0.3, y1 - 0.3, H + 10, H + 11, mix(color, '#cfc8ba', 0.6));
  if (s.kind === 'skyscraper') {
    // the first time, the crown rises out of the roof and then the mast grows out of the crown
    if (grow?.sky) o += `<g class="tower-crown"${at(0.9)}>`;
    o += box(x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2, H + 10, H + 44, mix(color, '#ffffff', 0.55), mix(color, '#ffffff', 0.15), darken(color, 0.1));
    o += poly(onL(y1 - 1.4, x0 + 1.4, x1 - 1.4, H + 30, H + 36), '#F4EFE6') + poly(onR(x1 - 1.4, y0 + 1.4, y1 - 1.4, H + 30, H + 36), '#D9D2C4');
    if (grow?.sky) o += `</g><g class="tower-mast"${at(1.4)}>`;
    o += box(cx - 0.9, cy - 0.9, cx + 0.9, cy + 0.9, H + 44, H + 58, '#F4EFE6') + line(proj(cx, cy, H + 58), proj(cx, cy, H + 122), '#1E1B3a', 4);
    const [ax, ay] = proj(cx, cy, H + 124); o += `<circle cx="${ax}" cy="${ay}" r="4.5" fill="#FF9A8A"/><circle cx="${ax}" cy="${ay}" r="13" fill="url(#glow)" opacity="${night ? 1 : 0.3}"/>`;
    if (grow?.sky) o += '</g>';
  } else {
    // a roof garden
    for (const [u, v] of [[0.2, 0.2], [0.34, 0.16], [0.16, 0.36]]) { const a = x0 + N * u, c = y0 + N * v; o += box(a - 0.35, c - 0.35, a + 0.35, c + 0.35, H + 11, H + 21, '#b98d5a'); const [px, py] = proj(a, c, H + 30); o += `<circle cx="${px}" cy="${py}" r="11" fill="#6f9a6b"/><circle cx="${px - 3}" cy="${py - 4}" r="7" fill="#86b381"/>`; }
    o += box(x0 + N * 0.6, y0 + N * 0.22, x0 + N * 0.8, y0 + N * 0.4, H + 11, H + 25, '#c9ccd6');
  }
  // the floors taken away, with a lid of their own, lift off the roof and fade
  if (shrink) {
    o += `<g class="tower-away" style="animation-delay:${Math.round(-shrink.ago * 100) / 100}s">`;
    for (let i = 0; i < shrink.lost; i++) o += `<g class="floor-gone">${storey({ x0, y0, N, z: H + 10 + i * FH, people: [], color, night, first: 0 })}</g>`;
    const top = H + 10 + shrink.lost * FH;
    o += box(x0 - 0.25, y0 - 0.25, x1 + 0.25, y1 + 0.25, top, top + 10, '#F4EFE6') + '</g>';
  }
  // the back ones first, so each stands in front of those behind it
  const n = drawnLifts(s.floors) || 1, wide = n > 1 ? NARROW : 1.9;
  for (let i = n - 1; i >= 0; i--) o += lift({ color, i, x: x1, y: y1 - 0.7 - wide - i * LIFT_STEP, wide, floors: s.shown, car });
  if (grow) { o += '</g>'; const [dx, dy] = proj(cx, y1, 5); for (const [k, r] of [[-150, 18], [-90, 26], [0, 22], [95, 28], [160, 16]]) o += `<ellipse class="tower-dust" cx="${dx + k}" cy="${dy - Math.abs(k) * 0.4}" rx="${r}" ry="${r * 0.55}" fill="#e9e0cf" style="animation-delay:${f1(0.5 - grow.ago)}s"/>`; }
  const [tx, ty] = proj(x0, y0, H + (s.kind === 'skyscraper' ? 84 : 34));
  const tag = { x: tx, y: ty, name: b.name, people: b.members.length, needs: b.needs || 0, stuck: b.stuck || 0, color };
  return { body: `<g class="tower" data-tower="${esc(b.id)}" data-kind="${s.kind}" data-floors="${s.floors}" tabindex="0" role="button" aria-label="${esc(b.name)}: ${b.members.length} people on ${s.floors} floors. Opens the building">${o}</g>`, tag };
}

/** The room a building's label needs, in drawing units: not drawn, the plan leaves it free. The label itself is the page's. */
export function signSvg({ x, y, name, people, needs, stuck }) {
  const w = Math.round(`${name}  ${people}`.length * 10.4 + 34) + (needs ? 118 : 0) + (stuck ? 104 : 0);
  return `<g class="towersign" transform="translate(${x},${y})" visibility="hidden"><rect x="${-w / 2}" y="-32" width="${w}" height="32" rx="16"/></g>`;
}
/** The label over a building, in the same glass as the label of any office. */
export function signTag({ x, y, name, people, needs, stuck }, id) {
  const state = needs ? 'need' : stuck ? 'stuck' : '';
  return `<span class="tag rt tw" data-room="${esc(id)}" data-x="${f1(x)}" data-y="${f1(y)}">${state ? `<span class="s ${state}" role="img" aria-label="${needs ? 'Needs you' : 'Silent'}"></span>` : ''}${esc(name)} · ${people} seated`
    + `${needs ? ` · ${needs} need${needs === 1 ? 's' : ''} you` : ''}${stuck ? ` · ${stuck} stopped or silent` : ''}</span>`;
}
