// The inside of a building: one floor as a slice of the office, four by four, with its number, the people and the lift.
// Same projection, light classes and people as the floor. It draws only what it is handed.
import { seated, HEADS } from './people.mjs';
import { PER_FLOOR, proj, box, rug, esc, mix, skyPane } from './tower.mjs';

const pts = (a) => a.map((p) => p.join(',')).join(' ');
const poly = (p, fill, extra = '') => `<polygon points="${pts(p)}" fill="${fill}"${extra}/>`;
const face = (p, fill, k) => poly(p, fill) + `<polygon class="lt-${k}" points="${pts(p)}"/>`;
const line = (a, b, col, w, extra = '') => `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${col}" stroke-width="${w}"${extra}/>`;

export const PLATE = 13; // tiles a side: four desks of 2.2 and, beside them, the lift
// where the lift is, on every floor alike and on the same side as outside: [from u, to u, back v, front v]
// at the back right corner: its height would else be drawn over the carpet
export const SHAFT = [11.3, 12.8, 0.3, 2.3];
/** Where the i-th shaft stands; the further ones follow along the right wall. */
export const shaftAt = (i) => [SHAFT[0], SHAFT[1], f1(SHAFT[2] + i * 2.3), f1(SHAFT[3] + i * 2.3)];
const WALL = 84;
const SIGN = { need: ['#FFD27A', '#3a2b05', 'needs you'], error: ['#FF8D7A', '#3d0f08', 'error'], stopped: ['#DDE0E8', '#1E1B16', 'stopped'], silent: ['#F7B27A', '#3a1d05', 'silent'], done: ['#B4ECC9', '#0f3320', 'done'] };
/** How tall one floor is on the screen, from its number to the front corner of its slab. */
export const FLOOR_PITCH = PLATE * 30 + WALL + 76;

const f1 = (n) => Math.round(n * 10) / 10;
const flat = (u0, v0, u1, v1, z) => [proj(u0, v0, z), proj(u1, v0, z), proj(u1, v1, z), proj(u0, v1, z)];
// the car and whoever owns the office in it, standing on its floor; used by each floor and by the ride
function carOf(figure, shaft = SHAFT) {
  const [u0, u1, v0, v1] = shaft, [x, y] = proj((u0 + u1) / 2, (v0 + v1) / 2 + 0.2, 6);
  return box(u0 + 0.12, v0 + 0.12, u1 - 0.12, v1 - 0.12, 0, 6, '#F4EFE6') + poly([proj(u0 + 0.12, v0 + 0.12, 74), proj(u1 - 0.12, v0 + 0.12, 74), proj(u1 - 0.12, v0 + 0.12, 6), proj(u0 + 0.12, v0 + 0.12, 6)], '#F6DDA6')
    + poly([proj(u0 + 0.12, v0 + 0.12, 74), proj(u0 + 0.12, v1 - 0.12, 74), proj(u0 + 0.12, v1 - 0.12, 6), proj(u0 + 0.12, v0 + 0.12, 6)], '#EBCB8C')
    + (figure ? `<g transform="translate(${x},${y})">${figure}</g>` : '') + poly(flat(u0 + 0.12, v0 + 0.12, u1 - 0.12, v1 - 0.12, 80), '#F6BD4B', ' fill-opacity=".22" stroke="#F6BD4B" stroke-width="3"');
}
/** Where the shaft stands in one floor's drawing: [x, y, wide, tall], in drawing units. */
export function shaftBox() {
  const [u0, u1, v0, v1] = SHAFT, at = [0, 90].flatMap((z) => flat(u0, v0, u1, v1, z)), xs = at.map((p) => p[0]), ys = at.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
}
/** The car alone with its glass, for the ride between floors. */
export function ridingCar(figure) {
  const [u0, u1, v0, v1] = SHAFT;
  const glass = [[proj(u1, v0, 82), proj(u1, v1, 82), proj(u1, v1, 0), proj(u1, v0, 0)], [proj(u0, v1, 82), proj(u1, v1, 82), proj(u1, v1, 0), proj(u0, v1, 0)]]
    .map((f) => poly(f, '#cfe6ff', ' fill-opacity=".18" stroke="#e6e9f2" stroke-width="2"')).join('');
  return `<g class="car">${carOf(figure)}</g>${glass}`;
}

// a glass lift: the same shaft on every floor, with doors to the front; the car is shown where it stands
function liftShaft(i, figure, lifts) {
  const shaft = shaftAt(i), [u0, u1, v0, v1] = shaft, H = 90;
  const glass = (p) => poly(p, '#cfe6ff', ' fill-opacity=".16" stroke="#e6e9f2" stroke-width="2"');
  const side = [proj(u1, v0, H), proj(u1, v1, H), proj(u1, v1, 0), proj(u1, v0, 0)], face_ = [proj(u0, v1, H), proj(u1, v1, H), proj(u1, v1, 0), proj(u0, v1, 0)];
  const car = carOf(i ? '' : figure, shaft);
  const door = (from, to) => `<polygon class="liftdoor" points="${pts([proj(from, v1, 72), proj(to, v1, 72), proj(to, v1, 2), proj(from, v1, 2)])}" fill="#c9ccd6" fill-opacity=".34" stroke="#6b6f86" stroke-width="1.5"/>`;
  const mid = (u0 + u1) / 2;
  let o = poly(flat(u0, v0, u1, v1, 0), '#3b3f55') + `<g class="car">${car}</g>` + glass(side) + glass(face_)
    + `<g class="doors shut">${door(u0 + 0.1, mid)}${door(mid, u1 - 0.1)}</g><g class="doors open">${door(u0 + 0.1, u0 + 0.3)}${door(u1 - 0.3, u1 - 0.1)}</g>`;
  for (const [a, b] of [[u0, v1], [u1, v1], [u1, v0], [u0, v0]]) o += line(proj(a, b, 0), proj(a, b, H), '#e6e9f2', 2.6);
  o += poly(flat(u0, v0, u1, v1, H), '#cfe6ff', ' fill-opacity=".2" stroke="#e6e9f2" stroke-width="2.6"');
  // whoever rode steps out of the door; the page shows them while they do
  // (beside the shaft where another stands in front of it)
  const [rx, ry] = lifts > 1 ? proj(u0 - 0.45, (v0 + v1) / 2, 0) : proj(mid, v1 + 0.5, 0);
  if (!i) o += `<g transform="translate(${rx},${ry}) scale(1.05)"><g class="rider"><path d="M-3,-15 V-1 M3,-15 V-1" stroke="#2F3350" stroke-width="5" stroke-linecap="round"/><path d="M-8,-31 Q-8,-36 -3,-36 H3 Q8,-36 8,-31 L6.5,-15 H-6.5 Z" fill="#4f7fb0"/><ellipse cx="0" cy="-45" rx="7.5" ry="8" fill="#c68a5e"/><path d="M-8,-45 Q-9,-55 0,-54 Q9,-55 8,-45 L5,-50 H-5 Z" fill="#3a3436"/></g></g>`;
  return `<g class="liftshaft" data-at="${u0},${v0}" data-lift="${i}">${o}</g>`;
}

/** One floor, with the back corner of its slab at 0,0. people: up to 16; first: the number of the first. */
export function floorPlate({ number, people, first, color, night = false, figure = '', head = HEADS.building, lifts = 1 }) {
  const N = PLATE, lit = people.some((a) => a.state === 'working');
  const at = (u, v, z = 0) => proj(u, v, z);
  let o = `<ellipse cx="0" cy="${N * 15 + 34}" rx="${N * 31}" ry="${N * 15}" fill="url(#towershadow)" opacity=".7"/>`;
  o += box(0, 0, N, N, -16, 0, '#DDBE8E', '#CFC7B8', '#B4AB9B') + poly([at(0, 0), at(N, 0), at(N, N), at(0, N)], 'url(#p-oak)');
  o += poly([at(0, N, -5), at(N, N, -5), at(N, N, -10), at(0, N, -10)], color) + poly([at(N, N, -5), at(N, 0, -5), at(N, 0, -10), at(N, N, -10)], mix(color, '#2a2118', 0.2));
  const lf = mix(color, '#ffffff', 0.42), rf = mix(color, '#ffffff', 0.54);
  o += face([at(0, 0, WALL), at(0, N, WALL), at(0, N, 0), at(0, 0, 0)], lf, 'r') + face([at(0, 0, WALL), at(N, 0, WALL), at(N, 0, 0), at(0, 0, 0)], rf, 'l');
  o += line(at(0, N, WALL), at(0, 0, WALL), '#F4EFE6', 6) + line(at(0, 0, WALL), at(N, 0, WALL), '#F4EFE6', 6);
  // windows to the sky on the left wall
  for (const a of [1.2, 4.4, 7.6]) {
    const w = [at(0.02, a, 66), at(0.02, a + 2.2, 66), at(0.02, a + 2.2, 26), at(0.02, a, 26)];
    o += poly(w, 'url(#towersky)') + skyPane(at(0.02, a + 2.2, 66), 66, 40, -0.5) + poly(w, 'none', ' stroke="#F4EFE6" stroke-width="3"') + line(at(0.02, a + 1.1, 66), at(0.02, a + 1.1, 26), '#F4EFE6', 2);
  }
  if (lit) o += `<ellipse cx="0" cy="${N * 17}" rx="${N * 21}" ry="${N * 10}" fill="url(#pool)" opacity="${night ? 0.8 : 0.3}"/>`;
  // four by four, back to front; the first of the floor sits back left
  // with more than one lift the desks close up to the left: the further shafts would be drawn over them and the carpet
  const [left, apart, edge] = lifts > 1 ? [1.1, 2, SHAFT[0] - 3.1] : [1.7, 2.2, SHAFT[0] - 0.4];
  const desks = people.slice(0, PER_FLOOR).map((a, i) => ({ a, u: f1(left + (i % 4) * apart), v: 2.4 + Math.floor(i / 4) * 2.4, n: first + i }));
  o += rug(desks.map((p) => [p.u, p.v]), { color, most: [edge, N - 0.2] });
  const seats = desks.sort((p, q) => (p.u + p.v) - (q.u + q.v));
  const signs = [];
  for (const p of seats) {
    const { a, u, v } = p, working = a.state === 'working';
    const [PX, PY] = at(u, v - 0.62);
    const hands = working ? [at(u + 0.14, v - 0.22, 16.4), at(u + 0.42, v - 0.2, 16.4)] : [at(u - 0.12, v - 0.22, 15)];
    const fig = seated(PX, PY, a.look || head, { working, hands, mug: true, n: p.n });
    const away = a.sign === 'done';
    let g = (away ? '' : fig.body) + box(u - 0.8, v - 0.42, u + 0.8, v + 0.42, 0, 14, '#DDB374');
    g += line(at(u - 0.4, v + 0.22, 14), at(u - 0.4, v + 0.22, 21), '#3a3d4d', 3.4)
      + poly([at(u - 0.76, v + 0.22, 35), at(u - 0.06, v + 0.22, 35), at(u - 0.06, v + 0.22, 19), at(u - 0.76, v + 0.22, 19)], a.sign ? SIGN[a.sign][0] : '#4A4E5E')
      + (working && !a.sign ? line(at(u - 0.76, v + 0.22, 35), at(u - 0.06, v + 0.22, 35), '#FFE7A0', 2.4) : '') + (away ? '' : fig.arms);
    o += `<g class="agent ${a.state}" data-card="p:${esc(a.key)}" tabindex="0" role="button" aria-label="${esc(a.who)}, ${esc(a.says)}">${g}</g>`;
    if (a.sign) signs.push([PX, PY - 88, a]);
  }
  for (const [x, y, a] of signs) {
    const [fill, ink, words] = SIGN[a.sign], text = `${a.who}: ${words}`, w = Math.round(text.length * 7.4 + 20);
    o += `<g class="towerwant" transform="translate(${x},${y})"><rect x="${-w / 2}" y="-11" width="${w}" height="22" rx="11" fill="${fill}"/><text y="4.5" text-anchor="middle" font-family="var(--san)" font-weight="700" font-size="13" fill="${ink}">${esc(text)}</text><path d="M-5,11 H5 L0,17 Z" fill="${fill}"/></g>`;
  }
  for (let i = 0; i < lifts; i++) o += liftShaft(i, figure, lifts);
  // the floor's number, at the left corner
  const [nx, ny] = at(0, N, 34);
  o += `<g transform="translate(${nx - 46},${ny})"><circle r="26" fill="#FFFDF8" stroke="#2B2118" stroke-opacity=".2"/><text y="8" text-anchor="middle" font-family="var(--san)" font-weight="800" font-size="23" fill="#1E1B16">${number}</text></g>`;
  return `<g class="floorplate" data-floor="${number}">${o}</g>`;
}
