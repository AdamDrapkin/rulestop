// Alerts on the phone while the page is closed (the office program has to keep running): standard web push (RFC 8030, 8291, 8292), made with Node's own crypto.
// Off until the person switches it on at this computer. Keys and phones are kept beside the office's other record of this
// computer, outside the project, for their owner only. Only the push services of Apple, Google and Mozilla are ever asked.
import fs from 'node:fs'; import path from 'node:path'; import https from 'node:https';
import { createECDH, createCipheriv, createPrivateKey, createHash, hkdfSync, randomBytes, sign } from 'node:crypto';
import { write, writeOff, overwrite, readPlain, change, takeBack } from './store.mjs';
import { besideRecord, record } from './yes.mjs';
import { phoneName, privateName } from './phone.mjs';

export const SAYS = 'Something waits for you in the office.';
export const AN_HOUR = 6;
// GONE: a thing not seen for this long was dealt with, and one like it later is new. LATER: the longest gap after failures
const MOST_PHONES = 5, APART = 5000, AGAIN = 5 * 60000, GONE = 60000, LATER = 30 * 60000, WHO = 'mailto:rulestop@example.com'; // the contact a push service asks for: a made-up one, never the person's
const HOSTS = /^(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.apple\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com)$/;
const b64 = (s) => Buffer.from(s, 'base64url'), out = (b) => Buffer.from(b).toString('base64url');

export function subscriptionOk(s) {
  try {
    const u = new URL(s.endpoint), p256dh = String(s.keys?.p256dh || s.p256dh), auth = String(s.keys?.auth || s.auth);
    if (u.protocol !== 'https:' || u.port || u.username || u.password || !HOSTS.test(u.hostname) || u.href.length > 1000) return null;
    const point = b64(p256dh);
    if (point.length !== 65 || point[0] !== 4 || b64(auth).length !== 16) return null;
    const e = createECDH('prime256v1'); e.generateKeys(); e.computeSecret(point); // throws for a point not on the curve
    return { endpoint: u.href, p256dh, auth };
  } catch { return null; }
}

export function newKeys() { const e = createECDH('prime256v1'); e.generateKeys(); return { secret: out(e.getPrivateKey()), open: out(e.getPublicKey()) }; }

export function encrypt({ p256dh, auth }, plain, { salt = randomBytes(16), secret } = {}) {
  const me = createECDH('prime256v1');
  if (secret) me.setPrivateKey(secret); else me.generateKeys();
  const mine = me.getPublicKey(), theirs = b64(p256dh);
  const hkdf = (ikm, s, info, n) => Buffer.from(hkdfSync('sha256', ikm, s, info, n));
  const ikm = hkdf(me.computeSecret(theirs), b64(auth), Buffer.concat([Buffer.from('WebPush: info\0'), theirs, mine]), 32);
  const c = createCipheriv('aes-128-gcm', hkdf(ikm, salt, 'Content-Encoding: aes128gcm\0', 16), hkdf(ikm, salt, 'Content-Encoding: nonce\0', 12));
  const size = Buffer.alloc(4); size.writeUInt32BE(4096);
  return Buffer.concat([salt, size, Buffer.from([mine.length]), mine, c.update(Buffer.concat([plain, Buffer.from([2])])), c.final(), c.getAuthTag()]);
}

export function vapidHeader({ secret, open }, endpoint, now) {
  const p = b64(open), key = createPrivateKey({ format: 'jwk', key: { kty: 'EC', crv: 'P-256', d: secret, x: out(p.subarray(1, 33)), y: out(p.subarray(33)) } });
  const said = [{ typ: 'JWT', alg: 'ES256' }, { aud: new URL(endpoint).origin, exp: Math.floor(now / 1000) + 12 * 3600, sub: WHO }].map((o) => out(JSON.stringify(o))).join('.');
  return `vapid t=${said}.${out(sign('sha256', Buffer.from(said), { key, dsaEncoding: 'ieee-p1363' }))}, k=${open}`;
}

// the one connection this makes. No redirect is followed: https.request never does. The deadline is for the whole exchange:
// a service that only trickles would never count as idle
export const overHttps = (url, headers, body, { request = https.request, deadline = 10000 } = {}) => new Promise((ok) => {
  const req = request(url, { method: 'POST', headers }, (res) => { res.resume(); done(res.statusCode); });
  const late = setTimeout(() => { done(0); req.destroy(); }, deadline);
  const done = (code) => { clearTimeout(late); ok(code); };
  req.on('error', () => done(0)); req.end(body);
});
const cut = (s, n) => { const all = [...String(s ?? '')]; return all.length > n ? all.slice(0, n - 1).join('') + '\u2026' : all.join(''); };

// the list: {} when there is no file, null when what is there cannot be read whole. Nothing is ever written over a null
function listIn(file) {
  try { const r = JSON.parse(readPlain(file, 1 << 20).toString('utf8')); return r && typeof r === 'object' && !Array.isArray(r) ? r : null; }
  catch (e) { return e.code === 'ENOENT' ? {} : null; }
}
// a phone kept before the way was noted: by Tailscale if a Tailscale name was saved then, else by the private address
const cameBy = (p, r) => p.by || (r.ways?.phone ? 'other' : 'private');
function dropPrivate(r) {
  const had = Array.isArray(r.phones) ? r.phones : [];
  r.phones = had.filter((p) => cameBy(p, r) !== 'private');
  return had.length - r.phones.length;
}
// for the command that turns the private address off: how many phones it forgot, or null when the list cannot be read
export function forgetPrivate(file) {
  const r = listIn(file);
  if (!r) return null;
  const n = dropPrivate(r);
  if (n) { delete r.ways?.private; writeOff(file, JSON.stringify(r), 0o600); }
  return n;
}
export function privatePhones(file) { const r = listIn(file); return r ? dropPrivate(r) : null; }
// every phone and the keys, by whichever way the disk still allows: a new file, the file removed, or written over
export function forgetAll(file) {
  if (!fs.existsSync(file)) return true;
  for (const way of [() => write(file, '{}', 0o600), () => fs.rmSync(file, { force: true }), () => overwrite(file, '{}')]) try { way(); return true; } catch {}
  return false;
}

// events: what waits for the person and what is stuck, as the bell gets it. may: false until the person said yes to this office
// ways: how a phone gets in now (phone name, private address, a print of the phone key). When one that was there is changed
// or gone, or .office is, everything kept for the phones is forgotten: the person switches alerts on again
export function closedAlerts({ project, events, may = () => true, ways = () => ({}), post = overHttps, now = Date.now, every = 30000 }) {
  const file = besideRecord(project, '.push.json'), born = now();
  const save = (r) => { fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 }); write(file, JSON.stringify(r), 0o600); };
  // what is in .office, only as far as it was read whole. A link that leads out of the project is not followed
  const office = path.join(project, '.office'), settingsFile = path.join(office, 'settings.json');
  const whole = () => {
    try {
      const real = fs.realpathSync(settingsFile);
      return real.startsWith(fs.realpathSync(project) + path.sep) ? listIn(real) : null;
    } catch { return null; }
  };
  const none = () => { try { fs.statSync(settingsFile); return false; } catch (e) { return e.code === 'ENOENT'; } };
  const folder = () => { try { const k = readPlain(path.join(office, 'key'), 1024).toString('utf8').trim(); return /^[0-9a-f]{48}$/.test(k) ? createHash('sha256').update(k).digest('hex').slice(0, 16) : ''; } catch { return ''; } };
  // .office is gone, or another stands in its place (the running office makes one anew, with a new key):
  // certain only when seen twice, some seconds apart. A folder that cannot be listed says nothing
  let missing = 0, kept = false; // kept: .office is not there, and nothing else is either, so the phones stay
  const gone = (r) => {
    let is = false;
    try {
      if (!fs.readdirSync(project).includes('.office')) is = true;
      else { const now_ = folder(); is = !!(r.folder && now_ && now_ !== r.folder); }
      if (is && bare()) { kept = true; is = false; }
    } catch {}
    if (!is) { missing = 0; return false; }
    missing ||= now();
    return now() - missing >= APART;
  };
  // Nothing is erased on a guess: only settings that still carry the mark say what was taken back. Without it (another
  // program wrote the file anew, it lost its text, it cannot be read) nothing is sent and nothing forgotten
  let stuck = false; // the list could not be written at the last look: the page says so
  // what was switched off or taken off and could not be written down: held to for as long as this office runs, and written at
  // the first look that can
  let held = false;
  const taken = new Set(), me = randomBytes(6).toString('hex');
  const idOf = (endpoint) => createHash('sha256').update(endpoint).digest('hex').slice(0, 16);
  const without = (r) => { if (taken.size && Array.isArray(r.phones)) r.phones = r.phones.filter((p) => !taken.has(idOf(String(p.endpoint)))); return r; };
  const erased = () => { if (!forgetAll(file)) return { left: true }; stuck = false; return {}; };
  // the folder is there and has other things in it: an empty one may be a disk that is not mounted
  const bare = () => { try { return !fs.readdirSync(project).some((n) => n !== '.office'); } catch { return false; } }; // a folder that cannot be listed is not called empty
  const read = () => {
    kept = false;
    if (held) return { left: true };
    const r = listIn(file);
    if (!r) return { unsure: true };
    if (r.on !== true) { stuck = false; return r; }
    without(r);
    const s = whole();
    if (!s || s.alerts !== r.mark) { if (!gone(r)) return { unsure: true }; return erased(); }
    missing = 0;
    const is = ways(s), was = r.ways || {};
    if (['phone', 'key'].some((k) => was[k] && was[k] !== is[k])) return erased();
    if (was.private && was.private !== is.private) { dropPrivate(r); r.ways = { ...was, private: is.private }; try { writeOff(file, JSON.stringify(r), 0o600); } catch {} }
    return r;
  };
  const there = () => Object.fromEntries(Object.entries(ways()).filter(([, v]) => v));
  // an address added by a device that was let in by a code counts only while that device is in, however its yes ended
  const inside = () => new Set([record(project).devices || []].flat().map((d) => d.id));
  const phones = (r) => { const ids = inside(); return (Array.isArray(r.phones) ? r.phones : []).filter((p) => subscriptionOk(p) && (!p.device || ids.has(p.device))); };
  // a device was taken out: its addresses leave the list. false where the list could not be written
  const drop = (device) => {
    const r = listIn(file);
    if (!r) return false;
    const all = Array.isArray(r.phones) ? r.phones : [];
    if (!all.some((p) => p.device === device)) return true;
    r.phones = all.filter((p) => p.device !== device);
    try { writeOff(file, JSON.stringify(r), 0o600); return true; } catch { return false; }
  };
  const view = () => { const r = read(); return { left: !!r.left, unsaved: taken.size > 0, empty: !!r.unsure && kept, unsure: stuck || !!r.unsure || (r.on !== true && !whole() && !none()), full: phones(r).length >= MOST_PHONES, on: r.on === true, more: r.more === true, publicKey: r.on === true ? r.keys?.open || '' : '', phones: phones(r).map((p) => ({ id: idOf(p.endpoint), name: p.name, since: p.since, sent: p.sent || 0, failing: p.failing || 0 })) }; };
  function set({ on, more }) {
    if (on === false) {
      held = !forgetAll(file); stuck = false; taken.clear();
      // the list stays on the disk: without the mark nothing is sent from it, also after a start
      if (held) try { takeBack(project, { alerts: '' }); } catch {}
      return;
    }
    if (on === true && held) { if (!forgetAll(file)) return; held = false; }
    const r = read();
    if (r.unsure || r.left) return;
    if (on === true && r.on !== true) {
      if (!whole() && !none()) return; // writing into settings that cannot be read would lose them
      Object.assign(r, { on: true, keys: newKeys(), phones: [], told: {}, ways: there(), mark: randomBytes(9).toString('hex'), folder: folder() });
      change(project, { alerts: r.mark }); // kept in .office, so that deleting .office forgets the phones
    }
    if (typeof more === 'boolean') r.more = more;
    save(r);
  }
  // a full list takes no new phone: whoever holds the phone key cannot push another phone off it
  function add(s, by = 'other', device) {
    const r = read(), good = subscriptionOk(s || {});
    if (r.on !== true || !good) return false;
    const rest = phones(r).filter((p) => p.endpoint !== good.endpoint);
    if (rest.length >= MOST_PHONES) return false;
    const service = good.endpoint.includes('apple') ? 'Apple' : good.endpoint.includes('mozilla') ? 'Mozilla' : 'Google';
    if (!phones(r).length) r.told = {}; // nothing was told to anyone
    taken.delete(idOf(good.endpoint));
    r.phones = [...rest, { ...good, name: `Phone through ${service}`, since: now(), by, ...(device ? { device } : {}) }];
    r.ways = { ...r.ways, ...there() };
    save(r); return true;
  }
  const take = (id) => {
    const r = read();
    if (r.unsure || r.left) return;
    r.phones = phones(r).filter((p) => idOf(p.endpoint) !== id);
    try { fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 }); writeOff(file, JSON.stringify(r), 0o600); } catch { taken.add(String(id)); }
  };
  // what is held to is written down as soon as it can be
  const settle = () => {
    if (held && forgetAll(file)) held = false;
    if (taken.size) { const r = read(); if (r.on === true) try { save(r); taken.clear(); } catch {} else if (!r.unsure) taken.clear(); }
  };
  const words = (list) => (read().more === true ? `${cut(list[0].who, 60)}: ${cut(list[0].text, 120)}${list.length > 1 ? ` (and ${list.length - 1} more)` : ''}` : SAYS);
  let busy = false;
  async function tick() {
    if (!busy) settle();
    let r = read();
    if (busy || r.on !== true || !phones(r).length || !may()) return;
    busy = true;
    try {
      const at = now(), here = events(), told = {};
      // told stays told while it is there, and for a short while after, so that a flicker sends nothing twice. One that was
      // gone and is back (not with the same time of its own) is told again once it has waited. Just after a start nothing
      // is taken as gone: the records may not all be read yet
      const now_ = new Map(here.map((e) => [e.id, e])), retry = new Set();
      for (const [id, saved] of Object.entries(r.told || {})) {
        const w = typeof saved === 'number' ? { seen: saved } : saved, e = now_.get(id);
        // still marked as on its way, by an office that ran before this one and stopped: it goes once more, and only once.
        // The minute is longer than a send to every phone takes, so another office that is still sending is left to it
        const mid = w.sending ? { sending: w.sending, tried: w.tried, again: w.again } : {};
        if (e) {
          const back = w.missed && !(e.at && e.at === w.at) ? at : w.back;
          if (w.sending && w.sending !== me && !w.again && at - w.tried >= 60000) retry.add(id);
          else if (!back) told[id] = { seen: at, at: e.at, ...mid };
          else if (at - back < AGAIN) told[id] = { seen: at, at: w.at, back, ...mid };
        } else if (at - Math.max(w.seen, born) < GONE) told[id] = { seen: w.seen, at: w.at, missed: at - born >= GONE, ...mid };
      }
      const fresh = here.filter((e) => !told[e.id]), times = (r.times || []).filter((t) => at - t < 3600000);
      const may0 = times.length < AN_HOUR ? fresh : [];
      const secret = r.keys.secret, answers = new Map();
      // written down before anything goes: each thing as told, one of the hour as used, nothing owed. When this cannot be
      // written nothing is sent; when only the later, true record cannot, the thing has gone once and is not sent again
      const owed = new Map(phones(r).map((p) => [p.endpoint, p.owes || []]));
      const due = phones(r).filter((p) => !(p.next > at) && (may0.length || p.owes?.length));
      if (due.length) {
        const ahead = { ...told };
        for (const e of may0) ahead[e.id] = { seen: at, at: e.at, sending: me, tried: at, again: retry.has(e.id) || undefined };
        for (const id of due.flatMap((p) => p.owes || [])) if (ahead[id] && !ahead[id].sending) ahead[id] = { ...ahead[id], sending: me, tried: at };
        save({ ...r, phones: phones(r).map((p) => (due.some((d) => d.endpoint === p.endpoint) ? { ...p, owes: [] } : p)), told: ahead, times: may0.length ? [...times, at] : times });
      }
      for (const { endpoint } of due) {
        const is = read(), p = phones(is).find((x) => x.endpoint === endpoint); // Turn off or Take off may have been pressed
        if (!p || is.keys.secret !== secret || !may()) continue;
        // what this phone's own try did not deliver, though it counts as told: it uses none of the hour again
        const list = [...may0, ...owed.get(endpoint).map((id) => now_.get(id)).filter((e) => e && !may0.includes(e))];
        if (!list.length) continue;
        const plain = Buffer.from(JSON.stringify({ body: words(list) }));
        const code = await Promise.resolve(post(endpoint, { authorization: vapidHeader(is.keys, endpoint, at), 'content-encoding': 'aes128gcm', 'content-type': 'application/octet-stream', ttl: '86400', urgency: 'high' }, encrypt(p, plain))).catch(() => 0);
        answers.set(endpoint, { code, ids: list.map((e) => e.id) });
      }
      r = read(); // and while the last one was being sent
      if (r.unsure) { const kept = listIn(file); if (kept?.on !== true || kept.keys.secret !== secret) return; r = without(kept); }
      if (r.on !== true || r.keys.secret !== secret) return;
      r.phones = phones(r).map((p) => ({ ...p, owes: owed.get(p.endpoint) || p.owes || [] })); // back from what was written ahead
      if (!answers.size) { save({ ...r, told, times }); stuck = false; return; }
      // only what a service took counts: it marks the thing told and uses one of the hour's alerts
      const took = (code) => code >= 200 && code < 300;
      const someone = may0.length && [...answers.values()].some((a) => took(a.code));
      if (someone) { for (const e of may0) told[e.id] = { seen: at, at: e.at }; times.push(at); }
      const after = phones(r).flatMap((p) => {
        const a = answers.get(p.endpoint), owes = new Set((p.owes || []).filter((id) => now_.has(id)));
        if (a && (a.code === 404 || a.code === 410)) return [];
        if (a && took(a.code)) { for (const id of a.ids) owes.delete(id); return [{ ...p, owes: [...owes], sent: at, failing: 0, fails: 0, next: 0 }]; }
        // tried and failed, or waiting after a failure while another phone took something
        for (const id of a ? a.ids : someone && p.failing ? may0.map((e) => e.id) : []) if (told[id]) owes.add(id);
        if (!a) return [{ ...p, owes: [...owes] }];
        const fails = (p.fails || 0) + 1;
        return [{ ...p, owes: [...owes], failing: p.failing || at, fails, next: at + Math.min(60000 * 2 ** (fails - 1), LATER) }];
      });
      save({ ...r, phones: after, told, times });
      stuck = false;
    } catch (e) { stuck = true; throw e; } finally { busy = false; }
  }
  const timer = every ? setInterval(() => tick().catch(() => {}), every) : null;
  return { file, view, set, add, take, drop, words, tick, stop: () => clearInterval(timer) };
}
