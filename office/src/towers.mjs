// The floor with buildings on it. An office of up to 16 is drawn by floor.mjs as it always was; a bigger one stands on
// the same square as a building (tower.mjs). It remembers floors, so a building does not shrink and grow all day.
// Same arguments and same answer as floor.mjs.
import { drawFloor as drawPlan } from './floor.mjs';
import { HEADS } from './people.mjs';
import { SQUARE, BACK, FLOOR_HIGH } from './tower-room.mjs';
import { shape, building, signSvg, signTag, DEFS, PER_FLOOR, esc } from './tower.mjs';

export const GREW = 'office:grew'; // the one event page code raises for a data-grew it has not seen
const HOUR = 3600000, FRESH = 2500;
const memory = new Map(); // room id -> { floors, lowSince, grewAt, from, shrankAt, was, seen }
const recent = (at, now) => at != null && now - at >= 0 && now - at < FRESH;
export const reset = () => memory.clear();

function remember(r, now) {
  const need = shape(r.members.length).floors;
  let m = memory.get(r.id);
  if (!m) memory.set(r.id, m = { floors: need, lowSince: null, grewAt: null, from: 0, shrankAt: null, was: 0, seen: now });
  else if (need > m.floors) {
    m.from = shape((m.floors - 1) * PER_FLOOR + 1).shown; // floors that were already showing
    m.grewAt = now; m.floors = need; m.lowSince = null; m.shrankAt = null;
  } else if (need < m.floors) {
    if (m.lowSince === null) m.lowSince = now;
    else if (now - m.lowSince >= HOUR) { m.was = m.floors; m.shrankAt = now; m.floors = need; m.lowSince = null; m.grewAt = null; }
  } else m.lowSince = null;
  m.seen = now;
  return m;
}

const CSS = `#scene .tower{cursor:pointer}#scene .tower:focus{outline:none}#scene .tower:focus-visible{outline:3px solid #F6BD4B;outline-offset:6px}
#tags .tag.tw{margin-top:6px}html.floor #tags .tag.tw{margin-top:4px}
#scene .tower-drop{animation-name:tower-drop!important;animation-duration:1.4s!important;animation-timing-function:cubic-bezier(.3,.7,.4,1)!important;animation-delay:var(--d,0s)!important;animation-fill-mode:both!important}
#scene .tower-dust{opacity:0;pointer-events:none;transform-box:fill-box;transform-origin:center;animation-name:tower-dust!important;animation-duration:1.3s!important;animation-timing-function:ease-out!important;animation-delay:var(--d,0s)!important;animation-fill-mode:both!important}
@keyframes tower-drop{0%{opacity:0;transform:translateY(-260px)}20%{opacity:1}65%{transform:translateY(0)}80%{transform:translateY(-9px)}100%{opacity:1;transform:translateY(0)}}
#scene .tower-away{pointer-events:none;animation-name:tower-away!important;animation-duration:1.6s!important;animation-timing-function:ease-in!important;animation-delay:var(--d,0s)!important;animation-fill-mode:both!important}
#scene .tower-crown{animation-name:tower-crown!important;animation-duration:.8s!important;animation-timing-function:cubic-bezier(.3,.8,.4,1)!important;animation-delay:var(--d,0s)!important;animation-fill-mode:both!important}
#scene .tower-mast{transform-box:fill-box;transform-origin:50% 100%;animation-name:tower-mast!important;animation-duration:.6s!important;animation-timing-function:ease-out!important;animation-delay:var(--d,0s)!important;animation-fill-mode:both!important}
@keyframes tower-away{0%{opacity:1;transform:translateY(0)}20%{opacity:1;transform:translateY(8px)}100%{opacity:0;transform:translateY(-190px)}}
@keyframes tower-crown{0%{opacity:0;transform:translateY(46px)}30%{opacity:1}100%{opacity:1;transform:translateY(0)}}
@keyframes tower-mast{0%{opacity:0;transform:scaleY(0)}30%{opacity:1}100%{opacity:1;transform:scaleY(1)}}
@keyframes tower-dust{0%{opacity:0;transform:scale(.3)}30%{opacity:.85}100%{opacity:0;transform:scale(1.8)}}
@media (prefers-reduced-motion:reduce){#scene .tower-drop,#scene .tower-dust{animation-name:none!important}#scene .tower-dust{display:none}}
@media (prefers-reduced-motion:reduce){#scene .tower-crown,#scene .tower-mast{animation-name:none!important}#scene .tower-away{display:none}}`;

// how the owner looks is kept in a file; the server hands the way to it in, as this module also runs in a browser
let owner = () => null;
export const ownerFrom = (f) => { owner = f; };
export function drawFloor(args) {
  const { rooms, night = false, built = 0 } = args, now = built || Date.now();
  for (const [id, m] of memory) if (now - m.seen >= HOUR && !rooms.some((r) => r.id === id)) memory.delete(id);
  const grown = new Map(rooms.map((r) => [r, remember(r, now)]));
  // a building that has just lost its last extra floor stays a building until that floor has lifted off
  const stands = (m) => m.floors > 1 || recent(m.shrankAt, now);
  if (![...grown.values()].some(stands)) return drawPlan(args);

  const signs = [], labels = [];
  const withTowers = rooms.map((r) => {
    const m = grown.get(r);
    if (!stands(m)) return r;
    const marks = r.members.map((a) => a.sign), needs = marks.filter((s) => s === 'need').length, stuck = marks.filter((s) => s === 'stopped' || s === 'silent').length;
    const s = shape(Math.max(r.members.length, (m.floors - 1) * PER_FLOOR + 1)), sky = s.kind === 'skyscraper';
    const sign = `${r.name}  ${r.members.length}`.length * 10.4 + 34 + (needs ? 118 : 0) + (stuck ? 104 : 0);
    const high = s.shown * FLOOR_HIGH + 5 + (sky ? 140 : 40);
    const draw = ({ cx, cy }) => {
      const fresh = recent(m.grewAt, now), lost = recent(m.shrankAt, now);
      const grow = fresh ? { from: m.from, ago: (now - m.grewAt) / 1000, sky: m.floors >= 7 && m.from < 7 } : undefined;
      const shrink = lost ? { lost: Math.max(1, shape((m.was - 1) * PER_FLOOR + 1).shown - s.shown), ago: (now - m.shrankAt) / 1000 } : undefined;
      // the team's own figure, as on the floor
      const head = r.head || HEADS[r.kind || r.id] || HEADS.building, people = r.members.map((a) => ({ ...a, look: a.look || head }));
      const b = building({ id: r.id, name: r.name, color: r.color, members: people, needs, stuck },
        { cx: cx - BACK, cy: cy - BACK, N: SQUARE - 3, square: [cx, cy, SQUARE], night, floors: m.floors, grow, shrink });
      let body = b.body;
      // a full skyscraper has no new floor to show, so its roof stays and only the dust comes
      if (grow && grow.from >= s.shown && m.floors > 6) body = body.replace('<g class="tower-drop" style=', () => '<g style=');
      // floor.mjs stops all animation with !important, delay too: the delay goes through a variable
      body = body.replace(/style="animation-delay:([-\d.]+)s"/g, 'style="--d:$1s"');
      const inside = { id: r.id, name: r.name, color: r.color, night, floors: m.floors, head, owner: owner(), members: r.members.map(({ key, who, says, state, sign, look }) => ({ key, who, says, state, sign, look })) };
      const extra = `${fresh ? `data-grew="${m.grewAt}" ` : ''}${lost ? `data-shrank="${m.shrankAt}" ` : ''}data-inside="${esc(JSON.stringify(inside))}" data-tower="`;
      signs.push(signSvg(b.tag));
      labels.push(signTag(b.tag, r.id));
      const x = (cx - cy) * 30, y = (cx + cy) * 15, half = Math.max(SQUARE * 30, sign / 2);
      return { markup: body.replace('data-tower="', () => extra), high: high + 124, bounds: [[x - half, y - high - 200], [x + Math.max(half, 340), y + SQUARE * 15 + 10]] };
    };
    return { ...r, tower: { shown: s.shown, sky, sign, draw } };
  });
  const plan = drawPlan({ ...args, rooms: withTowers });
  const svg = plan.svg
    .replace('<defs>', () => '<defs>' + DEFS)
    .replace(/<\/g><\/svg>$/, () => signs.join('') + '</g></svg>');
  return { ...plan, svg, tags: plan.tags + labels.join(''), css: plan.css + CSS };
}
