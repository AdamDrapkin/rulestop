// Alerts on the phone while the page is closed: off until switched on at the computer, standard web push with no
// package, short words, once each, a set number an hour. No test here leaves this computer: the push service is a stand-in.
import { change } from '../src/store.mjs';
import { pathToFileURL } from 'node:url';
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { createPublicKey, verify, createECDH, createDecipheriv, hkdfSync, randomBytes } from 'node:crypto'; import { execFileSync, spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { encrypt, subscriptionOk, vapidHeader, newKeys, closedAlerts, SAYS, AN_HOUR, overHttps } from '../src/push.mjs';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { sayYes, agreed, besideRecord } from '../src/yes.mjs';
import { settings, write } from '../src/store.mjs';

const b = (s) => Buffer.from(s, 'base64url');
const PHONE_KEY = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', AUTH = 'BTBZMqHH6r4Tts7J_aSIgg';
const sub = (name, host = 'fcm.googleapis.com') => ({ endpoint: `https://${host}/fcm/send/${name}`, keys: { p256dh: PHONE_KEY, auth: AUTH } });
const need = (n) => ({ id: `need:a:${n}`, type: 'need', text: `secret words ${n}`, who: 'Builder' });
function place() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'closed-')), project = path.join(root, 'project'), home = path.join(root, 'home');
  fs.mkdirSync(project); fs.mkdirSync(home);
  fs.writeFileSync(path.join(project, 'README.md'), 'a project has files of its own'); // without one, an empty folder is not taken as a deleted .office
  const was = process.env.HOME; process.env.HOME = home;
  return { project, home, done: () => { process.env.HOME = was; fs.rmSync(root, { recursive: true, force: true }); } };
}

test('encryption gives the bytes of the example in RFC 8291', () => {
  const got = encrypt({ p256dh: PHONE_KEY, auth: AUTH }, Buffer.from('When I grow up, I want to be a watermelon'), { salt: b('DGv6ra1nlYgDCS1FRnbzlw'), secret: b('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw') });
  assert.equal(got.toString('base64url'), 'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN');
});

test('the signature names the push service and verifies with the public key', () => {
  const keys = newKeys(), h = vapidHeader(keys, sub('x').endpoint, 1000000);
  const [, t, k] = h.match(/^vapid t=([^,]+), k=(.+)$/), [head, body, sig] = t.split('.'), pub = b(k);
  assert.equal(JSON.parse(b(body)).aud, 'https://fcm.googleapis.com');
  assert.ok(JSON.parse(b(body)).exp - 1000 <= 86400);
  const key = createPublicKey({ format: 'jwk', key: { kty: 'EC', crv: 'P-256', x: pub.subarray(1, 33).toString('base64url'), y: pub.subarray(33).toString('base64url') } });
  assert.ok(verify('sha256', Buffer.from(head + '.' + body), { key, dsaEncoding: 'ieee-p1363' }, b(sig)));
});

test('only the push services of Apple, Google and Mozilla, over https', () => {
  for (const host of ['fcm.googleapis.com', 'web.push.apple.com', 'updates.push.services.mozilla.com']) assert.ok(subscriptionOk(sub('a', host)), host);
  for (const url of ['http://fcm.googleapis.com/a', 'https://localhost/a', 'https://127.0.0.1/a', 'https://192.168.1.4/a', 'https://[::1]/a', 'https://nas.local/a', 'https://evil.example/a',
    'https://fcm.googleapis.com.evil.example/a', 'https://xpush.apple.com/a', 'https://fcm.googleapis.com:8443/a', 'https://u:p:@fcm.googleapis.com/a', 'nonsense'])
    assert.equal(subscriptionOk({ ...sub('a'), endpoint: url }), null, url);
  assert.equal(subscriptionOk({ endpoint: sub('a').endpoint, keys: { p256dh: 'short', auth: AUTH } }), null);
});

test('off until switched on; then once each, short words, a set number an hour, a refused address forgotten', async () => {
  const { project, done } = place();
  try {
    const sent = []; let events = [need(1)], at = 1e12, answer = 201;
    const c = closedAlerts({ project, events: () => events, now: () => at, every: 0, post: async (url, headers, body) => { sent.push({ url, headers, body }); return answer; } });
    assert.equal(c.add(sub('a')), false, 'nothing is taken while off');
    await c.tick(); assert.equal(sent.length, 0);
    c.set({ on: true }); await c.tick(); assert.equal(sent.length, 0, 'no phone');
    assert.equal(c.add(sub('a')), true);
    await c.tick(); await c.tick(); assert.equal(sent.length, 1, 'once');
    assert.equal(sent[0].headers['content-encoding'], 'aes128gcm');
    assert.equal(c.words([need(1)]), SAYS);
    c.set({ more: true }); assert.match(c.words([need(1), need(2)]), /^Builder: secret words 1 \(and 1 more\)$/); c.set({ more: false });
    for (let n = 2; n < 20; n++) { events = [need(n)]; at += 1000; await c.tick(); }
    assert.equal(sent.length, AN_HOUR);
    at += 3600000; await c.tick(); assert.equal(sent.length, AN_HOUR + 1, 'what was held back goes in the next hour');
    answer = 410; events = [need(100)]; at += 3600000; await c.tick();
    assert.deepEqual(c.view().phones, []);
    c.add(sub('b')); c.take(c.view().phones[0].id); assert.deepEqual(c.view().phones, []);
    // the keys: outside the project, for their owner only
    assert.ok(path.relative(project, c.file).startsWith('..'));
    if (process.platform !== 'win32') assert.equal(fs.statSync(c.file).mode & 0o777, 0o600);
    c.add(sub('c')); c.set({ on: false }); assert.deepEqual(c.view().phones, [], 'switching off forgets the phones');
  } finally { done(); }
});

test('the switch is the computer\'s; a phone may only add or take off a phone', async () => {
  const { project, home, done } = place();
  const srv = await serve({ project, home, port: 0 });
  try {
    const at = `http://127.0.0.1:${srv.address().port}`;
    const post = (key, body, more = {}) => fetch(at + '/closed-alerts', { method: 'POST', headers: { 'x-office-key': key, origin: at, 'content-type': 'application/json', ...more }, body: JSON.stringify(body) });
    const phoneKey = keyOf(project), own = computerKey(project);
    assert.equal((await post(phoneKey, { on: true })).status, 403);
    assert.equal((await post(phoneKey, { subscription: sub('a') })).status, 400, 'off: nothing taken');
    assert.equal((await post(own, { on: true })).status, 200);
    const got = await (await post(phoneKey, { subscription: sub('a') })).json();
    assert.equal(got.phones.length, 1); assert.equal(got.can, false); assert.equal(b(got.publicKey).length, 65);
    assert.ok(!JSON.stringify(got).includes('fcm.googleapis.com'), 'the address is not handed back');
    assert.equal((await (await post(phoneKey, { take: got.phones[0].id })).json()).phones.length, 0);
    assert.equal((await fetch(at + '/closed-alerts.json')).status, 403);
  } finally { srv.close(); srv.closeAllConnections(); done(); }
});

test('the worker shows what was sent, or the short words, and stores and fetches nothing', async () => {
  const src = fs.readFileSync(new URL('../src/push-worker.js', import.meta.url), 'utf8'), on = {}, shown = [];
  new Function('self', src)({ addEventListener: (n, f) => { on[n] = f; }, registration: { showNotification: async (title, o) => shown.push(o.body) } });
  for (const data of [{ json: () => ({ body: 'Builder: a question' }) }, null]) on.push({ data, waitUntil: () => {} });
  assert.deepEqual(shown, ['Builder: a question', SAYS]);
  assert.doesNotMatch(src, /caches|indexedDB|fetch\(|'fetch'|https?:/);
});

// what a phone does with the bytes, so that an alert sent unencrypted or to the wrong keys is noticed
const phoneEnd = () => { const me = createECDH('prime256v1'); me.generateKeys(); const auth = randomBytes(16); return { me, auth, sub: (name) => ({ endpoint: `https://fcm.googleapis.com/fcm/send/${name}`, keys: { p256dh: me.getPublicKey().toString('base64url'), auth: auth.toString('base64url') } }) }; };
function read(phone, body) {
  const salt = body.subarray(0, 16), theirs = body.subarray(21, 21 + body[20]), rest = body.subarray(21 + body[20]);
  const hkdf = (ikm, s, info, n) => Buffer.from(hkdfSync('sha256', ikm, s, info, n));
  const ikm = hkdf(phone.me.computeSecret(theirs), phone.auth, Buffer.concat([Buffer.from('WebPush: info\0'), phone.me.getPublicKey(), theirs]), 32);
  const d = createDecipheriv('aes-128-gcm', hkdf(ikm, salt, 'Content-Encoding: aes128gcm\0', 16), hkdf(ikm, salt, 'Content-Encoding: nonce\0', 12));
  d.setAuthTag(rest.subarray(-16));
  const plain = Buffer.concat([d.update(rest.subarray(0, -16)), d.final()]);
  return JSON.parse(plain.subarray(0, -1)).body;
}
// an office with alerts on and phones added, a clock of our own and a stand-in for the push service
function rig(t, { phones = ['a'], ...extra } = {}) {
  const { project, done } = place(); t.after(done);
  const r = { project, at: 1e12, events: [need(1)], sent: [], answer: () => 201, phone: phoneEnd() };
  const post = async (url, headers, body) => { r.sent.push({ to: url.split('/').pop(), body }); return r.answer(url); };
  r.make = () => closedAlerts({ project, events: () => r.events, now: () => r.at, every: 0, post, ...extra });
  r.c = r.make(); r.c.set({ on: true, more: true }); for (const n of phones) r.c.add(r.phone.sub(n));
  r.after = async (seconds, events = r.events) => { r.events = events; r.at += seconds * 1000; await r.c.tick(); return r.sent.length; };
  return r;
}

test('what goes out is encrypted for that phone', async (t) => {
  const r = rig(t); await r.after(0);
  assert.ok(!r.sent[0].body.includes('secret words'));
  assert.equal(read(r.phone, r.sent[0].body), 'Builder: secret words 1');
});

test('a second question of the same kind is a new one; a flicker or a restart is not', async (t) => {
  const r = rig(t), q = [need(1)];
  assert.equal(await r.after(0, q), 1);
  await r.after(30, []); assert.equal(await r.after(30, q), 1, 'gone for one look only');
  r.at += 3600e3; r.c = r.make(); await r.after(0, []); assert.equal(await r.after(30, q), 1, 'not yet read just after a start');
  await r.after(30, []); await r.after(60, []); assert.equal(await r.after(240, q), 2, 'answered, then asked again');
});

test('failed sends use none of the hour, wait longer each time, and are said', async (t) => {
  const r = rig(t); let code = 500; r.answer = () => code;
  const times = [];
  for (let s = 0; s <= 900; s += 30) { const had = r.sent.length; if (await r.after(s ? 30 : 0) > had) times.push(s); }
  assert.deepEqual(times, [0, 60, 180, 420, 900]);
  assert.equal(r.c.view().phones[0].failing, 1e12); assert.equal(r.c.view().phones[0].sent, 0);
  code = 201; assert.equal(await r.after(960), 6, 'still waiting, so sent once the service takes it');
  assert.equal(r.c.view().phones[0].failing, 0); assert.equal(r.c.view().phones[0].sent, r.at);
  for (let n = 2; n < 20; n++) await r.after(1, [need(n)]);
  assert.equal(r.sent.length, 6 + AN_HOUR - 1, 'the five failures took nothing of the hour');
});

test('Turn off and Take off stop before the next phone, and nothing is brought back', async (t) => {
  for (const [what, left] of [['off', 0], ['take', 1], ['offLast', 0]]) await t.test(what, async (t) => {
    const r = rig(t, { phones: what === 'offLast' ? ['a'] : ['a', 'b', 'c'] });
    r.answer = () => { if (what === 'take') r.c.view().phones.slice(1).forEach((p) => r.c.take(p.id)); else r.c.set({ on: false }); return 201; };
    await r.after(0);
    assert.equal(r.sent.length, 1); assert.equal(r.c.view().phones.length, left); assert.equal(r.c.view().on, what === 'take');
    if (what !== 'take') assert.equal(fs.readFileSync(r.c.file, 'utf8'), '{}', 'nothing is brought back');
  });
});

test('nothing goes while may() says no', async (t) => {
  let may = false, looked = 0;
  const r = rig(t, { phones: ['a', 'b'], may: () => may });
  r.c.stop(); r.c = closedAlerts({ project: r.project, may: () => may, events: () => { looked++; return r.events; }, now: () => r.at, every: 0, post: async () => { r.sent.push(1); may = false; return 201; } });
  await r.c.tick(); assert.equal(r.sent.length, 0); assert.equal(looked, 0, 'the records are not even looked at');
  may = true; await r.c.tick(); assert.equal(r.sent.length, 1, 'the second phone is not sent to once it says no');
});

test('a way in taken back, or .office deleted, forgets the phones and their keys', async (t) => {
  for (const what of ['phone', 'key', 'office', 'command']) await t.test(what, async (t) => {
    const ways = { phone: 'box.tail1.ts.net', private: '10.1.2.3', key: 'aa' };
    const r = rig(t, { ways: () => ways });
    if (what === 'office') { fs.rmSync(path.join(r.project, '.office'), { recursive: true }); await r.after(0); r.at += 10000; }
    else if (what === 'command') execFileSync(process.execPath, [fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), r.project, 'phone', 'off']);
    else ways[what] = what === 'key' ? 'bb' : '';
    assert.equal(await r.after(0), 0);
    assert.equal(fs.existsSync(r.c.file) ? fs.readFileSync(r.c.file, 'utf8') : '{}', '{}');
  });
});

test('a full list takes no other phone; a long name is cut to fit one alert', async (t) => {
  const r = rig(t, { phones: ['1', '2', '3', '4', '5'] });
  assert.equal(r.c.add(r.phone.sub('6')), false); assert.equal(r.c.add(r.phone.sub('1')), true, 'its own again');
  assert.equal(r.c.view().phones.length, 5);
  await r.after(0, [{ id: 'x', who: '\u{1F600}'.repeat(20000), text: '\u0001'.repeat(20000) }]);
  assert.ok(r.sent[0].body.length < 4096);
  assert.match(read(r.phone, r.sent[0].body), /^(\u{1F600}){59}\u2026: \u0001{119}\u2026$/u);
});

test('the office itself sends nothing before the yes, and refuses another page', async (t) => {
  const r = rig(t), { project } = r, home = path.join(project, '..', 'home'), sent = [];
  const events = () => [need(1)], post = async () => { sent.push(1); return 201; };
  const open = async (welcome) => { const srv = await serve({ project, home, port: 0, welcome, push: { every: 10, events, post } }); await new Promise((ok) => setTimeout(ok, 150)); return srv; };
  const stop = (srv) => { srv.close(); srv.closeAllConnections(); };
  stop(await open(true)); assert.equal(sent.length, 0);
  const srv = await open(false); t.after(() => stop(srv));
  assert.equal(sent.length, 1, 'the same office, once it may');
  const r2 = await fetch(`http://127.0.0.1:${srv.address().port}/closed-alerts`, { method: 'POST', headers: { 'x-office-key': computerKey(project), origin: 'https://evil.example', 'content-type': 'application/json' }, body: '{"on":false}' });
  assert.equal(r2.status, 403); assert.equal(r.c.view().on, true);
});

test('the real sender gives up after its deadline, though the service never finishes', async () => {
  let ended = false;
  const request = () => ({ on() {}, end() {}, destroy() { ended = true; } });
  assert.equal(await overHttps('https://fcm.googleapis.com/a', {}, Buffer.alloc(1), { request, deadline: 20 }), 0);
  assert.ok(ended);
});

const settingsOf = (r) => path.join(r.project, '.office', 'settings.json');
const kept = (r) => fs.readFileSync(r.c.file, 'utf8');

async function changesNothing(t, spoil) {
  const r = rig(t), f = settingsOf(r), was = fs.readFileSync(f, 'utf8'), had = kept(r);
  spoil(f, was);
  try {
    assert.equal(await r.after(0), 0); assert.equal(await r.after(30), 0);
    assert.equal(r.c.view().unsure, true);
    assert.equal(r.c.add(r.phone.sub('b')), false); r.c.take(JSON.parse(had).phones[0].endpoint); r.c.set({ more: false });
    assert.equal(kept(r), had);
  } finally { fs.chmodSync(path.dirname(f), 0o755); }
  fs.rmSync(f, { recursive: true, force: true }); fs.writeFileSync(f, was);
  assert.equal(await r.after(30), 1); assert.equal(r.c.view().phones.length, 1);
}
test('settings that cannot be read change nothing: nothing sent, nothing erased, and the page is told', async (t) => {
  for (const [what, spoil] of [['half', (f, was) => fs.writeFileSync(f, was.slice(0, 9))], ['empty', (f) => fs.writeFileSync(f, '')],
    ['not a file', (f) => { fs.rmSync(f); fs.mkdirSync(f); }], ['missing', (f) => fs.rmSync(f)]]) await t.test(what, (t) => changesNothing(t, spoil));
});

test('a folder that cannot be read changes nothing', { skip: process.platform === 'win32' || process.getuid() === 0 }, (t) => changesNothing(t, (f) => fs.chmodSync(path.dirname(f), 0)));

test('alerts are not switched on over settings that cannot be read, and a spoiled list is not saved over', async (t) => {
  const r = rig(t), f = settingsOf(r);
  r.c.set({ on: false }); fs.writeFileSync(f, '{"na');
  r.c.set({ on: true }); assert.equal(fs.readFileSync(f, 'utf8'), '{"na'); assert.equal(r.c.view().unsure, true);
  fs.writeFileSync(r.c.file, '');
  r.c.set({ on: true }); assert.equal(r.c.add(r.phone.sub('b')), false); r.c.take('x'); assert.equal(kept(r), '');
  assert.equal(r.c.view().unsure, true);
  r.c.set({ on: false }); assert.equal(kept(r), '{}', 'Turn off still empties it');
});

test('a deleted .office forgets only when seen gone twice, some seconds apart', async (t) => {
  const r = rig(t), dir = path.join(r.project, '.office'), had = kept(r);
  fs.renameSync(dir, dir + '-away'); await r.after(0); assert.equal(kept(r), had, 'one look');
  fs.renameSync(dir + '-away', dir); await r.after(30); fs.rmSync(dir, { recursive: true });
  await r.after(30); assert.notEqual(kept(r), '{}', 'counted anew'); await r.after(30); assert.equal(kept(r), '{}');
});

test('a .office made anew by the running office counts as gone', async (t) => {
  const r = rig(t), dir = path.join(r.project, '.office'), key = (c) => fs.writeFileSync(path.join(dir, 'key'), c.repeat(48));
  r.c.set({ on: false }); key('a'); r.c.set({ on: true }); r.c.add(r.phone.sub('a'));
  fs.rmSync(dir, { recursive: true }); fs.mkdirSync(dir); key('b');
  await r.after(0); await r.after(30); assert.equal(kept(r), '{}');
});

test('the private address off forgets only the phones that came in by it', async (t) => {
  const ways = { phone: 'box.tail1.ts.net', private: '10.1.2.3', key: 'aa' };
  for (const what of ['seen by the office', 'command']) await t.test(what, async (t) => {
    ways.private = '10.1.2.3';
    const r = rig(t, { phones: [], ways: () => ways }); r.c.add(r.phone.sub('t'), 'other'); r.c.add(r.phone.sub('p'), 'private');
    if (what === 'command') {
      const run = () => String(execFileSync(process.execPath, [fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), r.project, 'private', 'off']));
      assert.match(run(), /Phones forgotten for alerts: 1\./); assert.match(run(), /Phones forgotten for alerts: 0\./);
    }
    ways.private = ''; await r.after(0);
    assert.equal(r.c.view().on, true); assert.equal(r.c.view().phones.length, 1); assert.deepEqual(r.sent.map((s) => s.to), ['t']);
  });
});

test('answered and asked again at once is told when it has waited five minutes', async (t) => {
  const r = rig(t), q = [need(1)];
  await r.after(0, q); await r.after(90, q); await r.after(30, []);
  assert.equal(await r.after(30, q), 1); assert.equal(await r.after(240, q), 1); assert.equal(await r.after(60, q), 2);
  assert.equal(await r.after(3600, q), 2, 'once');
  const same = [{ ...need(2), at: 5 }]; await r.after(30, same); await r.after(30, []); await r.after(30, same);
  assert.equal(await r.after(600, same), 3, 'the same question, by its own time, is not told twice');
});

test('a phone whose try failed gets the thing at its next try, though another took it', async (t) => {
  const r = rig(t, { phones: ['a', 'b'] }); let down = true; r.answer = (url) => (down && url.endsWith('/b') ? 500 : 201);
  await r.after(0); await r.after(30, [need(1), need(2)]); down = false; r.sent.length = 0;
  await r.after(60); assert.deepEqual(r.sent.map((s) => s.to), ['b']);
  assert.equal(read(r.phone, r.sent[0].body), 'Builder: secret words 1 (and 1 more)');
  assert.equal(await r.after(60), 1, 'and then no more');
});

test('with no phone listed nothing counts as told', async (t) => {
  const r = rig(t); await r.after(0);
  r.c.take(r.c.view().phones[0].id); await r.after(30);
  r.c.add(r.phone.sub('b')); assert.equal(await r.after(30), 2);
});

// ---- mend 3: nothing is erased on a guess, and nothing is sent that cannot be written down first
const stays = async (r, had) => { assert.equal(await r.after(0), 0); await r.after(30); assert.equal(await r.after(30), 0); assert.equal(kept(r), had); assert.equal(r.c.view().unsure, true); };

test('a spoiled settings.json and then a saved setting erase nothing', async (t) => {
  const r = rig(t), had = kept(r); fs.writeFileSync(settingsOf(r), '{"na'); change(r.project, { name: 'Shop' });
  await stays(r, had);
});

test('a save that was under way when alerts were switched on erases nothing', async (t) => {
  const r = rig(t), f = settingsOf(r), old = JSON.parse(fs.readFileSync(f, 'utf8')), had = kept(r);
  delete old.alerts; fs.writeFileSync(f, JSON.stringify({ ...old, name: 'Shop' }));
  await stays(r, had);
});

test('a settings.json without the mark erases nothing, though a phone name was saved before', async (t) => {
  const r = rig(t, { ways: (s) => ({ phone: s?.phone ?? 'box.tail1.ts.net' }) }), had = kept(r); fs.writeFileSync(settingsOf(r), '{}');
  await stays(r, had);
});

const full = (t, from = 1) => {
  const real = fs.writeFileSync; let n = 0;
  return t.mock.method(fs, 'writeFileSync', (file, ...more) => {
    if (String(file).includes('.push.json') && ++n >= from) throw Object.assign(new Error('full'), { code: 'ENOSPC' });
    return real(file, ...more);
  });
};
const looks = async (r, n = 40) => { for (let i = 0; i < n; i++) { r.at += 30000; await r.c.tick().catch(() => {}); } };

test('a full disk: nothing is sent, the page is told, and it goes once there is room', async (t) => {
  const r = rig(t), m = full(t); await looks(r);
  assert.equal(r.sent.length, 0); assert.equal(r.c.view().unsure, true);
  m.mock.restore(); await looks(r, 3); assert.equal(r.sent.length, 1); assert.equal(r.c.view().unsure, false);
});

test('a disk that fills during a send: that thing goes once, not at every look', async (t) => {
  for (const code of [201, 500]) await t.test(String(code), async (t) => {
    const r = rig(t); r.answer = () => code;
    const real = fs.writeFileSync; let room = true;
    r.answer = () => { room = false; return code; };
    t.mock.method(fs, 'writeFileSync', (file, ...more) => { if (!room && String(file).includes('.push.json')) throw Object.assign(new Error('full'), { code: 'ENOSPC' }); return real(file, ...more); });
    await looks(r, 1); room = true; // the next write ahead fits, the one after the send does not
    await looks(r); assert.equal(r.sent.length, 1);
  });
});

test('Turn off works on a full disk', async (t) => {
  const r = rig(t); full(t); r.c.set({ on: false }); assert.equal(r.c.view().on, false); assert.equal(fs.existsSync(r.c.file), false);
});

test('private off counts its phones though the running office looks in between', async (t) => {
  const r = rig(t, { phones: [], ways: (s) => ({ private: s?.private ?? '10.1.2.3' }) }); r.c.add(r.phone.sub('p'), 'private');
  const src = (f) => JSON.stringify(new URL('../src/' + f, import.meta.url).href), pre = path.join(r.project, '..', 'look.mjs');
  fs.writeFileSync(pre, `import fs from 'node:fs'; import { closedAlerts } from ${src('push.mjs')}; import { settings } from ${src('store.mjs')};
const real = fs.renameSync, project = ${JSON.stringify(r.project)};
fs.renameSync = (a, b) => { real(a, b); if (String(b).endsWith('settings.json')) closedAlerts({ project, events: () => [], every: 0, ways: () => ({ private: settings(project).private }) }).tick(); };`);
  const said = String(execFileSync(process.execPath, ['--import', pathToFileURL(pre).href, fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), r.project, 'private', 'off']));
  assert.match(said, /Phones forgotten for alerts: 1\./);
});

// ---- mend 4: what is switched off is off first, whatever the disk allows; what could not be tidied up is said after
// a disk that fails: kept in one place so that the same one serves this process and a command run beside it
function fault(fs, kind, only = '') {
  const no = (code) => { throw Object.assign(new Error(code), { code }); }, hit = (f) => !only || String(f).includes(only);
  const writes = (flag) => (typeof flag === 'number' ? (flag & 3) !== 0 : /[wa+]/.test(flag || 'r'));
  const wrap = (name, when, code) => { const real = fs[name]; fs[name] = (...a) => (when(...a) ? no(code) : real.apply(fs, a)); return () => { fs[name] = real; }; };
  const fresh = (f, d, o) => hit(f) && typeof f !== 'number'; // a new file, or one written anew from empty
  const all = {
    full: () => [wrap('writeFileSync', fresh, 'ENOSPC')],
    folder: () => [wrap('writeFileSync', fresh, 'EACCES'), wrap('renameSync', (a, b) => hit(b), 'EACCES'), wrap('rmSync', hit, 'EACCES')],
    locked: () => [wrap('renameSync', (a, b) => hit(b), 'EPERM'), wrap('rmSync', hit, 'EBUSY')],
    readonly: () => [wrap('writeFileSync', fresh, 'EROFS'), wrap('renameSync', (a, b) => hit(b), 'EROFS'), wrap('rmSync', hit, 'EROFS'), wrap('openSync', (f, flag) => hit(f) && writes(flag), 'EROFS')],
  };
  const undo = all[kind]();
  return () => undo.forEach((u) => u());
}
const SET = fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), FAULTS = ['full', 'folder', 'locked'];
function command(r, what, kind, only) {
  const pre = path.join(r.project, '..', 'fault.mjs');
  fs.writeFileSync(pre, kind ? `import fs from 'node:fs';\n${fault.toString()}\nfault(fs, ${JSON.stringify(kind)}, ${JSON.stringify(only || '')});` : '');
  const got = spawnSync(process.execPath, ['--import', pathToFileURL(pre).href, SET, r.project, what, 'off'], { encoding: 'utf8' });
  return { code: got.status, said: got.stdout + got.stderr };
}
const NAMES = { phone: 'box.tail1.ts.net', private: '10.1.2.3' };
// an office that said yes, both ways in turned on, one phone by each
function ways(t) {
  const r = rig(t, { phones: [], ways: (s) => ({ phone: s?.phone ?? NAMES.phone, private: s?.private ?? NAMES.private }) });
  r.c.set({ on: false }); keyOf(r.project); change(r.project, NAMES); sayYes(r.project);
  r.c.set({ on: true }); r.c.add(r.phone.sub('t'), 'other'); r.c.add(r.phone.sub('p'), 'private');
  return r;
}
// the office the person runs takes a way in only while .office names it and the yes holds for that name
const shut = (r, what) => !settings(r.project)[what] || !agreed(r.project, what);

test('phone off and private off shut the door on a disk that fails, and say what is true', async (t) => {
  for (const what of ['phone', 'private']) for (const kind of [...FAULTS, 'damaged list', 'held lock']) await t.test(`${what}, ${kind}`, async (t) => {
    const r = ways(t);
    if (kind === 'damaged list') fs.writeFileSync(r.c.file, '{"ha');
    if (kind === 'held lock') fs.writeFileSync(path.join(r.project, '.office', 'starting.lock'), '');
    const got = command(r, what, FAULTS.includes(kind) ? kind : '');
    assert.ok(shut(r, what), got.said);
    assert.match(got.said, /refuses/); assert.doesNotMatch(got.said, /NOT turned off|at \w+ \(node:/);
    if (kind === 'damaged list' && what === 'private') { assert.equal(got.code, 1, got.said); assert.match(got.said, /could not be read, so none was forgotten/); }
    else assert.equal(got.code, 0, got.said);
    r.sent.length = 0; r.c = r.make(); await r.after(30);
    if (kind !== 'damaged list') assert.deepEqual(r.sent.map((s) => s.to), what === 'private' ? ['t'] : []);
    else if (what === 'private') assert.equal(r.sent.length, 0);
  });
});

test('private off and phone off when the alerts list cannot be written: off all the same, and said', async (t) => {
  for (const what of ['phone', 'private']) await t.test(what, async (t) => {
    const r = ways(t), got = command(r, what, 'readonly', '.push.json');
    assert.equal(settings(r.project)[what], '', got.said); assert.equal(got.code, 1, got.said);
    assert.match(got.said, /refuses .* now/); assert.match(got.said, what === 'private' ? /1 phone for alerts could not be forgotten/ : /phones kept for alerts could not be forgotten/);
    assert.doesNotMatch(got.said, /Phones forgotten|at \w+ \(node:/);
  });
});

test('.office cannot be written at all: the yes is taken back instead, and that is said', async (t) => {
  for (const what of ['phone', 'private']) await t.test(what, async (t) => {
    const r = ways(t), got = command(r, what, 'readonly', '.office');
    assert.ok(shut(r, what), got.said); assert.equal(got.code, 1); assert.match(got.said, /refuses .* now[\s\S]*settings\.json could not be written.*still names it/);
  });
});

test('nothing at all can be written: it says NOT turned off', async (t) => {
  for (const what of ['phone', 'private']) await t.test(what, async (t) => {
    const r = ways(t), got = command(r, what, 'readonly');
    assert.equal(got.code, 1); assert.match(got.said, /NOT turned off/); assert.doesNotMatch(got.said, /refuses|at \w+ \(node:/);
    assert.doesNotMatch(got.said, /under Alerts once it can be/);
    if (what === 'phone') assert.match(got.said, /After the next start, press Turn off under Alerts/);
  });
});

test('Turn off and Take off hold on a disk that fails, and after a start', async (t) => {
  for (const what of ['off', 'take']) for (const kind of [...FAULTS, 'readonly']) await t.test(`${what}, ${kind}`, async (t) => {
    const r = rig(t, { phones: ['a', 'b'] }), undo = fault(fs, kind, '.push.json'); t.after(undo);
    if (what === 'off') r.c.set({ on: false }); else r.c.take(r.c.view().phones[0].id);
    const to = () => r.sent.map((s) => s.to);
    await r.after(30, [need(7)]).catch(() => {});
    assert.ok(!to().includes('a'), 'this run'); assert.ok(what === 'take' || !to().length);
    assert.equal(r.c.view().phones.length, what === 'off' ? 0 : 1); assert.equal(r.c.view().on, what === 'take');
    assert.equal(!!(r.c.view().left || r.c.view().unsaved), kind === 'readonly');
    if (what === 'off') { r.c = r.make(); await r.after(30, [need(8)]); assert.equal(r.sent.length, 0, 'after a start'); }
    undo(); await r.after(30, [need(9)]);
    assert.ok(!to().includes('a'), 'once there is room');
    if (what === 'take') assert.ok(!kept(r).includes('/a"'), 'and it is saved');
  });
});

test('a new phone key, when the list cannot be written: nothing is sent, the page does not fail', async (t) => {
  const is = { key: 'aa' }, r = rig(t, { ways: () => ({ ...is }) }), undo = fault(fs, 'readonly', '.push.json'); t.after(undo);
  is.key = 'bb'; assert.equal(await r.after(30), 0); const v = r.c.view(); assert.equal(v.on, false); assert.equal(v.left, true);
});

test('the office stopped during a send: once more after a start, and only once', async (t) => {
  const r = rig(t); let hang = true; r.answer = () => (hang ? new Promise(() => {}) : 201);
  const stopped = async () => { r.c.tick(); await new Promise((ok) => setImmediate(ok)); r.at += 61000; r.c = r.make(); };
  await stopped(); hang = false; r.sent.length = 0;
  for (let i = 0; i < 20; i++) await r.after(30);
  assert.equal(r.sent.length, 1);
  hang = true; await r.after(30, []); await r.after(61, []); await r.after(600, []); r.events = [need(2)]; r.sent.length = 0;
  await stopped(); await stopped(); hang = false;
  for (let i = 0; i < 20; i++) await r.after(30);
  assert.equal(r.sent.length, 2, 'the first try and one more');
});

test('an empty project folder is not taken as a deleted .office, and the page is told', async (t) => {
  const r = rig(t), had = kept(r);
  for (const f of fs.readdirSync(r.project)) fs.rmSync(path.join(r.project, f), { recursive: true });
  await r.after(0); await r.after(30); await r.after(30);
  assert.equal(kept(r), had); assert.equal(r.c.view().empty, true); assert.equal(r.c.view().unsure, true);
});

test('a write that fails leaves no .tmp file behind', (t) => {
  const { project, done } = place(); t.after(done);
  const dir = path.join(project, 'd'), file = path.join(dir, 'f'); fs.mkdirSync(dir);
  const real = fs.writeFileSync;
  t.mock.method(fs, 'writeFileSync', (f, ...more) => { real(f, 'ha'); throw Object.assign(new Error('full'), { code: 'ENOSPC' }); });
  assert.throws(() => write(file, 'x'), /full/); assert.deepEqual(fs.readdirSync(dir), []);
});

test('"Can\'t tell" goes when the list is emptied', async (t) => {
  const is = { key: 'aa' }, r = rig(t, { ways: () => ({ ...is }) }), m = full(t); await looks(r, 2); m.mock.restore();
  is.key = 'bb'; const v = r.c.view(); assert.equal(v.unsure, false); assert.equal(v.on, false);
});

test('the page on a phone says where Turn off is, and says what could not be saved', async () => {
  const src = fs.readFileSync(new URL('../src/closed-alerts.js', import.meta.url), 'utf8');
  const shows = async (v) => {
    const make = () => ({ kids: [], textContent: '', setAttribute() {}, addEventListener(n, f) { this[n] = f; }, appendChild(c) { this.kids.push(c); } });
    const box = make(), bell = make(); let part;
    new Function('document', 'officeFetch', 'sessionStorage', 'window', 'navigator', src)(
      { getElementById: () => box, createElement: () => (part ||= make(), make()), querySelectorAll: () => [bell] },
      async () => ({ ok: true, status: 200, json: async () => v }), { getItem: () => '' }, {}, {});
    bell.click(); await new Promise((ok) => setTimeout(ok, 20));
    return box.kids[0].kids.map((k) => k.textContent).join(' | ');
  };
  assert.match(await shows({ unsure: true, can: false, phones: [] }), /at your computer, press Turn off/);
  assert.doesNotMatch(await shows({ unsure: true, can: true, phones: [] }), /at your computer/);
  assert.match(await shows({ unsure: true, empty: true, can: false, phones: [] }), /project folder is empty.*at your computer, press Turn off/);
  assert.match(await shows({ on: false, left: true, can: true, phones: [] }), /could not be erased.*If you close the office first, the alerts come back on: press Turn off again after the next start\./);
  assert.match(await shows({ on: true, unsaved: true, can: true, phones: [] }), /could not be saved/);
});
