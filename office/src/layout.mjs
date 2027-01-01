// Where each office stands, for any number of them: one office for each kind of agent. Only numbers, no drawing.
// Offices stand on a square grid with the front desk at 0,0. Every kind takes the first free place of one fixed row of
// places, so a kind added at the end of the list moves nobody.
//   up to 9     the eight places round the desk, and one raised in a corner
//   up to 24    a ring round those; the raised ones stand in its four corners, each with a stair and a free place beside it
//   up to 64    four wings, each a hall with offices on both sides
//   more        another floor like it for every further 64
const DS = 2.4; // one desk's place, in floor tiles
export const gridOf = (people) => { const c = Math.max(1, Math.ceil(Math.sqrt(people))), r = Math.max(1, Math.ceil(people / c)); return { c, r, N: Math.max(5.5, Math.ceil(Math.max(c * DS + 1.4, r * DS + 1.4) * 2) / 2) }; };
export const sizeOf = (people) => gridOf(people).N;

const INNER = [[-1, 0], [0, -1], [1, 0], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]];
const SIDES = [[-2, 0], [0, -2], [2, 0], [0, 2], [-2, -1], [1, -2], [2, 1], [-1, 2], [-2, 1], [-1, -2], [2, -1], [1, 2]];
const CORNERS = [[-2, -2], [2, -2], [-2, 2], [2, 2]];
// the place beside each corner that is left empty, so that the raised office's stair has a side to come down
const BESIDE = [[-2, -1], [1, -2], [-1, 2], [2, 1]];
const WINGS = [];
for (let d = 3; d <= 7; d++) for (const s of [-1, 1]) WINGS.push([s, -d], [d, s], [-s, d], [-d, -s]);
const GROUND = [...INNER, ...SIDES, ...CORNERS, ...WINGS];
export const PER_FLOOR = GROUND.length;
const key = (p) => `${p[0]},${p[1]}`;
export const sectionOf = (x, y) => (Math.abs(x) <= 2 && Math.abs(y) <= 2 ? 'centre' : Math.abs(x) > Math.abs(y) ? (x > 0 ? 'east' : 'west') : y > 0 ? 'south' : 'north');

// one step from a place towards the desk: out of a wing to its hall, then along it
function step([x, y]) {
  const wing = sectionOf(x, y);
  if (wing === 'north' || wing === 'south') return x ? [x - Math.sign(x), y] : [x, y - Math.sign(y)];
  if (wing === 'east' || wing === 'west') return y ? [x, y - Math.sign(y)] : [x - Math.sign(x), y];
  return Math.abs(x) >= Math.abs(y) ? [x - Math.sign(x), y] : [x, y - Math.sign(y)];
}

// kinds: [{ id, people, raised, home }] in the order they came; home is the place a kind likes, if it is free
export function layout(kinds) {
  const taken = [], spot = new Map();
  const free = (f, p) => !taken[f]?.has(key(p));
  const take = (f, p) => (taken[f] ||= new Set()).add(key(p));
  // the raised ones first, four to a floor in its corners, each keeping one place beside it free
  let up = 0;
  for (const k of kinds) {
    if (!k.raised) continue;
    const f = Math.floor(up / CORNERS.length), i = up++ % CORNERS.length;
    take(f, CORNERS[i]); take(f, BESIDE[i]); spot.set(k, [f, CORNERS[i]]);
  }
  for (const k of kinds) {
    if (k.raised) continue;
    for (let f = 0; ; f++) {
      const at = k.home && INNER.some((p) => key(p) === key(k.home)) && free(f, k.home) ? k.home : GROUND.find((p) => free(f, p));
      if (!at) continue;
      take(f, at); spot.set(k, [f, at]);
      break;
    }
  }
  const offices = kinds.map((k) => { const [f, at] = spot.get(k); return { ...k, floor: f, gx: at[0], gy: at[1], raised: !!k.raised, size: sizeOf(k.people || 1), section: sectionOf(at[0], at[1]) }; });
  const floors = Array.from({ length: Math.max(1, taken.length) }, (_, f) => {
    const here = offices.filter((o) => o.floor === f), paths = new Map(), stairs = [];
    const starts = here.map((o) => {
      if (!o.raised) return [o.gx, o.gy];
      const to = [o.gx - Math.sign(o.gx), o.gy - Math.sign(o.gy)]; stairs.push({ id: o.id, from: [o.gx, o.gy], to }); return to;
    });
    // how many ways lead through each place, so a hall is not built out to an empty place for one office alone
    const through = new Map(), rooms = new Set(here.filter((o) => !o.raised).map((o) => key([o.gx, o.gy])));
    for (let at of starts) while (at[0] || at[1]) { through.set(key(at), (through.get(key(at)) || 0) + 1); at = step(at); }
    for (let at of starts) while (at[0] || at[1]) {
      let next = step(at);
      if (sectionOf(...next) !== 'centre' && !rooms.has(key(next)) && through.get(key(next)) === 1) {
        // the last office of a wing, alone in its row: straight on to the office before it
        const before = /north|south/.test(sectionOf(...at)) ? [at[0], at[1] - Math.sign(at[1])] : [at[0] - Math.sign(at[0]), at[1]];
        if (rooms.has(key(before))) next = before;
      }
      paths.set(`${key(at)}>${key(next)}`, [at, next]); at = next;
    }
    return { offices: here, paths: [...paths.values()], stairs, step: Math.max(7.5, Math.max(5.5, ...here.map((o) => o.size)) + 2) };
  });
  const n = offices.length;
  return { plan: floors.length > 1 ? 'floors' : n <= 9 ? 'ours' : offices.some((o) => o.section !== 'centre') ? 'wings' : 'ring', offices, floors };
}

// How much room each office has on a screen, seen from above: a computer shows a whole floor at once, a phone one part
// of it (the middle, or one wing). The heights of the screens' free space are assumed.
export function roomy(plan, screen) {
  const high = screen < 600 ? 640 : 800;
  return plan.floors.flatMap((f, i) => {
    const parts = screen < 600 ? [...new Set(f.offices.map((o) => o.section))].map((s) => [s, f.offices.filter((o) => o.section === s)]) : [['floor', f.offices]];
    return parts.filter(([, list]) => list.length).map(([name, list]) => {
      const span = (k) => { const v = list.map((o) => o[k]); if (name === 'centre' || name === 'floor') v.push(0); return Math.max(...v) - Math.min(...v) + 1; };
      return { floor: i, name, offices: list.length, cell: [Math.floor(screen / span('gx')), Math.floor(high / span('gy'))] };
    });
  });
}
