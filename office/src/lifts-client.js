// In the browser: who takes the elevator. Whoever is done on a floor of a building calls it, rides down and walks to
// the front desk; whoever is new walks in and rides up. It is only a picture: the list of who works is the page's own.
// With less motion, and in a tab that was in the background, nobody rides: people are simply where they belong.
import { bank, drawnLifts } from './lifts.mjs';
import { PER_FLOOR, SKY_SHOWN } from './tower.mjs';
import { FLOOR_HIGH } from './tower-room.mjs';
import { HEADS } from './people.mjs';

export const MOST_WALKING = 24;
const SPEED = 2.5, IN_CAR = 4; // tiles a second; figures drawn in one car
const NS = 'http://www.w3.org/2000/svg';

export const figure = (own) => { const look = own || HEADS.building; return `<path d="M-3,-15 V-1 M3,-15 V-1" stroke="#2F3350" stroke-width="5" stroke-linecap="round"/><path d="M-8,-31 Q-8,-36 -3,-36 H3 Q8,-36 8,-31 L6.5,-15 H-6.5 Z" fill="${look.shirt}"/><ellipse cx="0" cy="-45" rx="7.5" ry="8" fill="${look.skin}"/><path d="M-8,-45 Q-9,-55 0,-54 Q9,-55 8,-45 L5,-50 H-5 Z" fill="${look.hair}"/>`; };

export function startLifts({ floorBox, calm, held, inside }) {
  const offices = new Map(); // tower id -> { floors, bank, was, looks, cars, gone }
  const walkers = []; // { id, path, t0, len, then }
  const count = { walking: 0, over: 0, desk: 0, up: 0 };
  let frame = 0, quietUntil = 0, moving = false, map = null;
  window.officeLifts = count;

  const tell = (phase) => document.dispatchEvent(new CustomEvent('office:lift', { detail: { phase } }));
  const off = () => calm.matches || document.hidden;
  const towerOf = (id) => floorBox.querySelector(`.tower[data-tower="${CSS.escape(id)}"]`);
  // which true floors are seen from outside, the lowest first
  const seen = (floors) => Array.from({ length: Math.min(floors, floors > 6 ? SKY_SHOWN : floors) }, (_, i) => (floors > 6 ? Math.round(i * (floors - 1) / (SKY_SHOWN - 1)) : i));
  // the window a true floor is seen at; one that is not seen from outside is the top one
  const height = (floors, f) => { const at = seen(floors).indexOf(f); return at < 0 ? seen(floors).length - 1 : at; };
  const length = (p) => p.reduce((n, q, i) => (i ? n + Math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) : 0), 0);

  // the way between a door and a place on the floor, on the floor's own routes: the main session's desk, or the front desk
  function way(id, lift, front) {
    const door = towerOf(id)?.querySelector(`.lift[data-lift="${lift}"]`)?.dataset.door || towerOf(id)?.querySelector('.lift[data-door]')?.dataset.door;
    if (!door || !map) return null;
    const [x, y] = door.split(',').map(Number), desk = (!front && map.s[':main']) || map.front;
    const path = window.OfficeWalk?.route(map, [x, y, 0, 0], [desk[0], desk[1], 0]);
    return path && path.length > 1 ? path : [[x, y, 0, 0], [desk[0], desk[1], 0, 0]];
  }
  function walk(who, path, look, then) {
    if (!path) return then();
    if (walkers.length >= MOST_WALKING) { count.over++; return then(); }
    const el = document.createElementNS(NS, 'g');
    el.setAttribute('class', 'liftwalker');
    el.setAttribute('pointer-events', 'none');
    el.dataset.who = who;
    el.innerHTML = `<g transform="scale(1.1)">${figure(look)}</g>`;
    walkers.push({ el, path, len: length(path), t0: performance.now(), then });
  }

  function drop() {
    for (const w of walkers) w.el.remove();
    walkers.length = 0;
    for (const o of offices.values()) { o.bank = bank(o.floors); o.cars = []; o.gone.clear(); }
    count.over = 0;
    if (moving) tell('stop');
    moving = false;
    cancelAnimationFrame(frame);
    frame = 0;
    paint(performance.now());
  }

  // one look at a building that was just drawn
  function look(id, floors, members) {
    let o = offices.get(id);
    const now = Object.fromEntries(members.map((a, i) => [a.key, { state: a.state, sign: a.sign || '', floor: Math.floor(i / PER_FLOOR) }]));
    for (const a of members) if (a.look) o?.looks.set(a.key, a.look);
    if (!o) {
      offices.set(id, o = { floors, bank: bank(floors), was: now, looks: new Map(members.map((a) => [a.key, a.look])), cars: [], gone: new Set() });
      return;
    }
    const was = o.was;
    o.was = now;
    if (o.floors !== floors) { o.floors = floors; o.bank = bank(floors); o.cars = []; o.gone.clear(); }
    if (off() || performance.now() < quietUntil || !window.OfficeWalk) return;
    const t = performance.now(), moved = window.OfficeWalk.events(was, { ...now, ':main': {} }).filter((e) => e.to !== 'front');
    const down = new Map(), up = new Map();
    const put = (into, floor, key) => into.set(floor, [...(into.get(floor) || []), key]);
    for (const e of moved) if (e.to === ':main' && now[e.who]) put(down, now[e.who].floor, e.who);
    const fresh = new Set([...Object.keys(now).filter((k) => !was[k]), ...moved.filter((e) => e.who === ':main' && was[e.to]?.state === 'done').map((e) => e.to)]);
    for (const k of fresh) put(up, now[k].floor, k);
    for (const [floor, ids] of down) if (floor > 0) o.bank.call(floor, ids, t);
    // whoever is already on the ground floor just walks
    for (const k of down.get(0) || []) walk(k, way(id, 0, true), o.looks.get(k), () => count.desk++);
    for (const [floor, ids] of up) {
      for (const k of ids) o.gone.add(k);
      let left = ids.length;
      const arrived = () => { if (--left) return; if (floor) o.bank.up(floor, ids, performance.now()); else for (const k of ids) o.gone.delete(k); go(); };
      const path = way(id, 0)?.slice().reverse();
      for (const k of ids) walk(k, path, o.looks.get(k), arrived);
    }
    go();
  }

  // the cars, the people in them and the walkers, where they are now
  function paint(t) {
    const world = floorBox.querySelector('#walkers');
    for (const [id, o] of offices) {
      const tower = towerOf(id);
      const cars = o.cars = o.bank.cars(t);
      if (tower) for (const c of cars) {
        if (!c.drawn) continue;
        const car = tower.querySelector(`.lift[data-lift="${c.i}"] .car`);
        if (!car) continue;
        const low = Math.floor(c.floor), a = height(o.floors, low), b = height(o.floors, Math.min(o.floors - 1, low + 1));
        car.setAttribute('transform', `translate(0 ${-Math.round((a + (b - a) * (c.floor - low)) * FLOOR_HIGH)})`);
        let riders = car.querySelector('.riders');
        if (!riders) { riders = document.createElementNS(NS, 'g'); riders.setAttribute('class', 'riders'); car.append(riders); }
        const who = c.ids.join();
        if (riders.dataset.who !== who) {
          const sill = tower.querySelector(`.lift[data-lift="${c.i}"] .liftsill`)?.getBBox();
          riders.dataset.who = who;
          riders.innerHTML = sill ? c.ids.slice(0, IN_CAR).map((k, n) => `<g transform="translate(${sill.x + sill.width / 2 + (n - (Math.min(IN_CAR, c.ids.length) - 1) / 2) * 7},${sill.y - 4}) scale(.55)">${figure(o.looks.get(k))}</g>`).join('') : '';
        }
      }
      inside(id, cars, o);
    }
    if (world) for (const w of walkers) {
      let d = (t - w.t0) / 1000 * SPEED, i = 1;
      for (; i < w.path.length - 1; i++) { const l = Math.hypot(w.path[i][0] - w.path[i - 1][0], w.path[i][1] - w.path[i - 1][1]); if (d <= l) break; d -= l; }
      const a = w.path[i - 1], b = w.path[i], q = Math.min(1, Math.max(0, d / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1))), x = a[0] + (b[0] - a[0]) * q, y = a[1] + (b[1] - a[1]) * q;
      w.el.setAttribute('transform', `translate(${Math.round((x - y) * 300) / 10},${Math.round((x + y) * 150) / 10})`);
      if (w.el.parentNode !== world) world.append(w.el);
    }
    // more leaving than are drawn: the rest is a number at the front desk
    let more = world?.querySelector('.liftmore');
    if (world && count.over && walkers.length && map) {
      const desk = map.front;
      if (!more) { more = document.createElementNS(NS, 'text'); more.setAttribute('class', 'liftmore'); more.setAttribute('text-anchor', 'middle'); more.setAttribute('font-weight', '800'); more.setAttribute('font-size', '22'); more.setAttribute('fill', '#FFD27A'); world.append(more); }
      more.setAttribute('x', (desk[0] - desk[1]) * 30);
      more.setAttribute('y', (desk[0] + desk[1]) * 15 - 80);
      more.textContent = `+${count.over}`;
    } else more?.remove();
    count.walking = walkers.length;
  }

  function step(t) {
    frame = 0;
    if (off()) return drop();
    for (const [id, o] of offices) {
      o.bank.hold(held(id), t);
      for (const e of o.bank.step(t)) {
        if (e.type === 'called') tell('call');
        if (e.type !== 'land') continue;
        if (e.floor) for (const k of e.ids) { o.gone.delete(k); count.up++; }
        else for (const k of e.ids) walk(k, way(id, o.bank.cars(t)[e.car]?.drawn ? e.car : 0, true), o.looks.get(k), () => count.desk++);
      }
    }
    for (let i = walkers.length - 1; i >= 0; i--) {
      const w = walkers[i];
      if ((t - w.t0) / 1000 * SPEED < w.len) continue;
      walkers.splice(i, 1);
      w.el.remove();
      w.then();
    }
    if (!walkers.length) count.over = 0;
    paint(t);
    // however many cars there are, they are heard as one ride
    const rides = [...offices.values()].some((o) => o.cars.some((c) => c.busy));
    if (rides !== moving) { moving = rides; tell(rides ? 'start' : 'arrive'); }
    if (walkers.length || [...offices.values()].some((o) => !o.bank.idle)) go();
  }
  function go() { frame ||= requestAnimationFrame(step); }

  document.addEventListener('visibilitychange', () => { quietUntil = performance.now() + 2500; drop(); });
  calm.addEventListener('change', drop);

  return {
    // after the floor was drawn anew: towers are what the page now shows
    drawn(towers) {
      const g = floorBox.querySelector('#walkers');
      try { map = JSON.parse(g.getAttribute('data-map')); } catch { map = null; }
      for (const t of towers) look(t.id, t.floors, t.members);
      paint(performance.now());
      if (walkers.length || [...offices.values()].some((o) => !o.bank.idle)) go();
    },
    repaint: () => paint(performance.now()),
  };
}
