// A new device gets in by a short code that is approved at the computer (the README, "A new device, by a code").
// The open requests live in memory and end with the office. A device that was let in has a key of its own, kept with what
// this computer knows of the project, outside it (yes.mjs). Nothing here reads anything of the office.
import fs from 'node:fs';
import { createHash, randomBytes, randomInt, timingSafeEqual } from 'node:crypto';
import { record, keep } from './yes.mjs';

const LASTS = 3 * 60_000, GONE = 20_000, WINDOW = 10 * 60_000, ON = 10 * 60_000, PAST = 500;
const OPEN = 5, ASKS = 5, MISSES = 10, DEVICES = 20, OUT = 50;
const hex = (n) => randomBytes(n).toString('hex');
const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(String(b)); return x.length === y.length && timingSafeEqual(x, y); };

// what kind of device, in our own words only: nothing the asker writes reaches the office. It is what the browser says of itself
export function kindOf(ua = '') {
  return /iPhone/.test(ua) ? 'iPhone' : /iPad/.test(ua) ? 'iPad' : /Android/.test(ua) ? (/Mobile/.test(ua) ? 'Android phone' : 'Android tablet')
    : /Macintosh/.test(ua) ? 'Mac or iPad' : /Windows/.test(ua) ? 'Windows computer' : /CrOS/.test(ua) ? 'Chromebook' : /Linux/.test(ua) ? 'Linux computer' : 'Can’t tell what kind';
}

// The requests that wait. number and clock are there for the tests
export class Joining {
  constructor({ clock = Date.now, number = () => randomInt(1_000_000) } = {}) { this.clock = clock; this.number = number; this.open = []; this.from = new Map(); this.past = new Map(); }
  // what one source did of late
  of(source) {
    const now = this.clock();
    for (const [k, v] of this.from) {
      v.asks = v.asks.filter((t) => now - t < WINDOW); v.misses = v.misses.filter((t) => now - t < WINDOW);
      if (k !== source && !v.asks.length && !v.misses.length && v.barred <= now) this.from.delete(k);
    }
    if (!this.from.has(source)) {
      if (this.from.size >= 1000) this.from.delete(this.from.keys().next().value);
      this.from.set(source, { asks: [], misses: [], barred: 0 });
    }
    return this.from.get(source);
  }
  tidy() { const now = this.clock(); this.open = this.open.filter((r) => now < r.until && now - r.polled <= GONE); }
  // too many wrong tickets. A source that was told no may still hear it: that bars asking only
  guessing(source) { return this.of(source).misses.length >= MISSES; }
  // one request for one source: asking again replaces it. A code is never that of another open request
  ask(source, kind) {
    this.tidy();
    const s = this.of(source), now = this.clock();
    if (this.guessing(source) || s.barred > now || s.asks.length >= ASKS) return null;
    this.open = this.open.filter((r) => r.source !== source);
    if (this.open.filter((r) => !r.answer).length >= OPEN) return null;
    s.asks.push(now);
    let code;
    do { code = String(this.number()).padStart(6, '0'); } while (this.open.some((r) => r.code === code));
    const r = { id: hex(8), code, ticket: hex(24), source, kind, at: now, until: now + LASTS, polled: now, answer: '' };
    this.open.push(r);
    // who each card was of, so that a no said on an old one still holds
    this.past.set(r.id, { source });
    if (this.past.size > PAST) this.past.delete(this.past.keys().next().value);
    return { code, ticket: r.ticket, left: LASTS };
  }
  // the asking device looks; an answer is given one time
  // the ticket is the asker's alone: from another address it is a wrong one (the README says where addresses are one)
  look(source, ticket) {
    this.tidy();
    const r = this.open.find((x) => same(x.ticket, ticket) && x.source === source);
    if (!r) { this.of(source).misses.push(this.clock()); return { state: 'gone' }; }
    r.polled = this.clock();
    if (!r.answer) return { state: 'waiting' };
    this.open.splice(this.open.indexOf(r), 1);
    return { state: r.answer, request: r };
  }
  waiting() { this.tidy(); return this.open.filter((r) => !r.answer); }
  barred(source) { return this.of(source).barred > this.clock(); }
  // no to a source: whatever it asks with now, and for a while what it would ask with next
  no(source) {
    this.tidy();
    for (const r of this.open) if (r.source === source) r.answer = 'no';
    this.of(source).barred = this.clock() + WINDOW;
  }
}

// `leaves` takes what else a device had with it (server.mjs), and says false where the alert list could not be written
export function devicesOf({ project, clock = Date.now, leaves = () => true }) {
  const joining = new Joining({ clock });
  // off until the person turns it on at the computer, and off again by itself. Nothing of it is kept on disk
  let until = 0;
  const on = () => {
    if (clock() < until) return true;
    if (until) { until = 0; joining.open = joining.open.filter((r) => r.answer); }
    return false;
  };
  const list = () => [record(project).devices || []].flat();
  const out = () => [record(project).out || []].flat();
  // the key is handed to the device that was said yes to, and to no other
  function enter(kind) {
    const key = hex(24), now = clock();
    keep(project, { devices: [...list(), { id: hex(8), name: kind, kind, key, added: now, seen: now }] });
    return key;
  }
  // whose key this is: a device's, one that was taken out, or nobody's
  function holder(given) {
    if (!/^[0-9a-f]{48}$/.test(given)) return null;
    const all = list(), d = all.find((x) => same(x.key, given));
    if (d) {
      if (clock() - d.seen > 60_000) { d.seen = clock(); keep(project, { devices: all }); }
      return { in: true, id: d.id };
    }
    return out().some((k) => same(k, given)) ? { out: true } : null;
  }
  const view = () => ({
    on: on() ? until : 0,
    asking: on() ? joining.waiting().map(({ id, code, kind, at, until }) => ({ id, code, kind, at, left: until - clock() })) : [],
    devices: list().map(({ id, name, kind, added, seen }) => ({ id, name, kind, added, seen })),
  });
  // only the computer gets here (server.mjs). Returns why nothing was done, or what was done
  function act(body) {
    if (body.a === 'on') { until = clock() + ON; return { did: '' }; }
    if (body.a === 'off') { until = clock(); on(); return { did: '' }; }
    const waiting = on() ? joining.waiting() : [], r = waiting.find((x) => x.id === body.id);
    if (body.a === 'yes') {
      // the answer carries the code the person saw: a yes for any other is refused
      if (!r || r.code !== body.code) return { why: 'That device is no longer waiting, so nothing was done. Ask for a new code on it.' };
      if (list().length + joining.open.filter((x) => x.answer === 'yes').length >= DEVICES) return { why: 'There are too many devices, so nothing was done. Take one out first.' };
      r.answer = 'yes';
      return { did: 'You said yes. The device is let in.' };
    }
    if (body.a === 'no') {
      const was = joining.past.get(body.id);
      if (!was) return { why: 'The office no longer knows that request, so nothing was done.' };
      if (was.in && !waiting.some((x) => joining.past.get(x.id).source === was.source)) return { why: 'That device is already in, so nothing was done. Take it out under Devices.' };
      joining.no(was.source);
      return { did: 'You said no. That device cannot ask again for ten minutes.' };
    }
    if (body.a === 'noall') {
      if (!waiting.length) return { why: 'No device was waiting, so nothing was done.' };
      waiting.forEach((x) => joining.no(x.source));
      return { did: 'You said no. These devices cannot ask again for ten minutes.' };
    }
    const all = list(), d = all.find((x) => x.id === body.id);
    if (!d) return { why: 'No device by that name, so nothing was done.' };
    if (body.a === 'out') {
      try { keep(project, { devices: all.filter((x) => x !== d), out: [...out(), d.key].slice(-OUT) }); } catch {
        return { why: 'The device was NOT taken out: the office could not write that down. It can still open the office and it still gets alerts. Check that the disk is not full, and take it out again.' };
      }
      // the same step: its alert address goes too
      if (!leaves(d.id)) return { did: 'The device is out. Its address could not be erased from the alert list: check that the disk is not full. No alert is sent to it.' };
    } else if (body.a === 'name') {
      const name = String(body.name || '').replace(/\p{C}/gu, '').replace(/\s+/g, ' ').trim().slice(0, 40);
      if (!name) return { why: 'Write a name first.' };
      d.name = name; keep(project, { devices: all });
    } else return { why: 'That could not be done.' };
    return { did: '' };
  }
  // as many made-up keys as make the list of proofs always as long, the same ones each time
  const proving = (own) => {
    const real = [...list().map((d) => d.key), ...out()];
    return [...real, ...Array.from({ length: Math.max(0, DEVICES + OUT - real.length) }, (_, i) => createHash('sha256').update(own + ' ' + i).digest('hex'))];
  };
  // the code page and its two questions, for whoever asks: it holds nothing of the office
  function door(req, res, send, { pathname, source, ours, open, take }) {
    if (req.method === 'GET' && pathname === '/join' && PAGE) return send(200, 'text/html', PAGE);
    if (req.method !== 'POST' || !['/join/ask', '/join/wait'].includes(pathname)) return send(404, 'text/plain', 'Not here.');
    if (!ours) return send(403, 'text/plain', 'Only the code page may ask.');
    if (!open) return send(409, 'text/plain', 'The computer is not ready for a new device yet.');
    return take(req, 500, send, (b) => {
      if (joining.guessing(source)) return send(429, 'text/plain', 'Too many tries. Wait some minutes.');
      if (pathname === '/join/ask') {
        if (!on()) return send(409, 'text/plain', 'Letting devices in by a code is turned off. At the computer, open Devices and turn it on.');
        if (joining.barred(source)) return send(429, 'text/plain', 'The computer said no. Wait ten minutes.');
        const got = joining.ask(source, kindOf(req.headers['user-agent']));
        return got ? send(200, 'application/json', JSON.stringify(got)) : send(429, 'text/plain', 'Too many tries. Wait some minutes.');
      }
      on();
      const got = joining.look(source, String(b.ticket));
      if (got.state === 'yes') Object.assign(joining.past.get(got.request.id) || {}, { in: true });
      send(200, 'application/json', JSON.stringify(got.state === 'yes' ? { state: 'yes', key: enter(got.request.kind) } : { state: got.state }));
    });
  }
  return { door, holder, view, act, keys: () => list().map((d) => d.key), proving };
}

// a missing page is a missing page, and not an office that does not start
const PAGE = (() => { try { return fs.readFileSync(new URL('./join.html', import.meta.url), 'utf8'); } catch { return ''; } })();
