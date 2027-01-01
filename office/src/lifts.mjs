// The lifts of a tall office: who is sent where, and when they land. Time is handed in as milliseconds.
// No DOM, no clock: the same calls give the same events in a browser and in node.

import { drawnLifts } from './tower.mjs';

const DOORS = 300;
const CAP = 4000; // the longest anyone rides, and the longest a free car takes from call to landing
const travel = (floors) => Math.min(1500, 250 * Math.abs(floors));

export { drawnLifts };
export const hiddenLifts = (floors) => (floors < 7 ? 0 : 4 + Math.ceil((floors - 7) / 10));

export function bank(floors) {
  const drawn = drawnLifts(floors);
  const cars = Array.from({ length: drawn + hiddenLifts(floors) }, (_, i) => ({ i, drawn: i < drawn, floor: 0, from: 0, t0: 0, until: 0, phase: 'idle', riders: [], deadline: 0, target: null }));
  const waiting = new Map(); // floor -> { since, car, people: [{ id, to }] }; oldest call first
  let events = [];
  let held = false;
  let clock = 0;

  const emit = (type, car, floor, ids, at) => events.push({ type, car, floor, ids, at });
  const usable = (c) => c.phase === 'idle' && !(held && c.i === 0);

  function move(c, to, at) {
    if (to !== c.floor) emit('start', c.i, to, c.riders.map((p) => p.id), at);
    c.from = c.floor;
    c.floor = to;
    c.t0 = at;
    c.until = at + travel(to - c.from);
    c.phase = 'move';
  }

  function dispatch(at) {
    for (const [floor, w] of waiting) {
      if (w.car !== null) continue;
      const free = cars.filter(usable);
      const seen = free.some((c) => c.drawn) ? free.filter((c) => c.drawn) : free;
      if (!seen.length) return;
      const c = seen.reduce((a, b) => (Math.abs(b.floor - floor) < Math.abs(a.floor - floor) ? b : a));
      w.car = c.i;
      w.sent = at;
      c.target = floor;
      emit('called', c.i, floor, w.people.map((p) => p.id), at);
      move(c, floor, at);
    }
  }

  // Everyone on the floor gets in; only going up with many stops can leave some for the next car.
  function board(c, floor, at) {
    const w = waiting.get(floor);
    const deadline = (w.car === c.i && w.sent === w.since ? w.since : at) + CAP;
    c.deadline = c.riders.length ? Math.min(c.deadline, deadline) : deadline;
    let took = w.people;
    let left = [];
    if (floor === 0) {
      took = [];
      let t = at + DOORS;
      let pos = 0;
      for (const p of [...w.people].sort((a, b) => a.to - b.to)) {
        const arrive = p.to === pos ? t - DOORS : t + travel(p.to - pos);
        if (arrive > c.deadline) { left.push(p); continue; }
        took.push(p);
        t = arrive + DOORS;
        pos = p.to;
      }
    }
    waiting.delete(floor);
    if (left.length) waiting.set(floor, { since: at, car: null, people: left });
    c.riders.push(...took);
    emit('board', c.i, floor, took.map((p) => p.id), at);
  }

  function arrive(c, at) {
    const out = c.riders.filter((p) => p.to === c.floor);
    if (out.length) {
      c.riders = c.riders.filter((p) => p.to !== c.floor);
      emit('land', c.i, c.floor, out.map((p) => p.id), at);
    }
    const w = waiting.get(c.floor);
    if (w && (c.target === c.floor || (c.riders.length && c.riders[0].to === 0))) board(c, c.floor, at);
    if (c.target === c.floor) c.target = null;
    c.phase = 'doors';
    c.from = c.floor;
    c.until = at + DOORS;
  }

  function leave(c, at) {
    if (!c.riders.length) { c.phase = 'idle'; return; }
    let to = c.riders[0].to;
    if (to === 0 && !(held && c.i === 0)) {
      for (const [floor, w] of waiting) {
        const fits = at + travel(c.floor - floor) + DOORS + travel(floor) <= c.deadline;
        if (w.car === null && floor > to && floor < c.floor && fits) to = floor;
      }
    }
    move(c, to, at);
  }

  function advance(now) {
    for (;;) {
      let next = null;
      for (const c of cars) if (c.phase !== 'idle' && c.until <= now && (!next || c.until < next.until)) next = c;
      if (!next) break;
      const at = next.until;
      if (next.phase === 'move') arrive(next, at);
      else { leave(next, at); dispatch(at); }
    }
    clock = Math.max(clock, now);
  }

  function ask(floor, ids, to, now) {
    advance(now);
    if (!ids.length) return;
    if (floor === to) { emit('land', -1, to, [...ids], now); return; }
    const w = waiting.get(floor) ?? { since: now, car: null, people: [] };
    w.people.push(...ids.map((id) => ({ id, to })));
    waiting.set(floor, w);
    dispatch(now);
  }

  return {
    call: (floor, ids, now) => ask(floor, ids, 0, now),
    up: (floor, ids, now) => ask(0, ids, floor, now),
    step(now) {
      advance(now);
      const out = events;
      events = [];
      return out;
    },
    cars(now) {
      advance(now);
      return cars.map((c) => {
        const done = c.phase === 'move' ? Math.min(1, Math.max(0, (now - c.t0) / (c.until - c.t0 || 1))) : 1;
        return { i: c.i, drawn: c.drawn, floor: c.from + (c.floor - c.from) * done, doors: c.phase === 'doors' ? 1 : 0, ids: c.riders.map((p) => p.id), busy: c.phase !== 'idle' };
      });
    },
    hold(on, now) {
      advance(now);
      held = on;
      if (!on) dispatch(clock);
    },
    get idle() {
      return !waiting.size && cars.every((c) => c.phase === 'idle');
    },
  };
}
