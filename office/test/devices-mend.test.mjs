// What an attack found in letting in a new device by a code, one test for each.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import http from 'node:http'; import { pathToFileURL, fileURLToPath } from 'node:url';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { atComputer } from '../src/phone.mjs';
import { change } from '../src/store.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const NAME = 'my-computer.tail1234.ts.net';
const ask = (port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, json: () => JSON.parse(text) })); });
  r.on('error', no); r.end(body);
});
async function office(t, { on = true } = {}) {
  const p = makeProject(1); session(p); mainLog(p); change(p.project, { phone: NAME });
  let now = Date.parse('2026-12-25T12:00:00Z');
  const srv = await serve({ project: p.project, home: p.home, port: 0, clock: () => now }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const own = computerKey(p.project), computer = { host: `127.0.0.1:${port}`, 'x-office-key': own };
  const phone = (from = '100.64.0.2') => ({ host: NAME, 'x-forwarded-host': NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': from, 'user-agent': 'iPhone' });
  const post = (url, body, headers) => ask(port, url, { 'content-type': 'application/json', origin: headers['x-forwarded-proto'] ? 'https://' + headers.host : 'http://' + headers.host, ...headers }, 'POST', JSON.stringify(body));
  const join = (from) => post('/join/ask', {}, phone(from));
  const wait = (ticket, from) => post('/join/wait', { ticket }, phone(from));
  const seen = async () => (await ask(port, '/devices.json', computer)).json();
  const say = (body, headers = computer) => post('/devices', body, headers);
  if (on) await say({ a: 'on' });
  const proofs = async () => (await ask(port, '/here?n=' + 'a'.repeat(32), phone())).json().proofs;
  return { p, port, own, key: keyOf(p.project), computer, phone, join, wait, seen, say, proofs, later: (ms) => { now += ms; } };
}

test('the switch: off until turned on at the computer, off again after ten minutes, and off means nothing reaches the screen', async (t) => {
  const o = await office(t, { on: false });
  const r = await o.join(); assert.equal(r.code, 409); assert.match(r.text, /turned off/);
  assert.deepEqual((await o.seen()).asking, []);
  assert.equal((await o.say({ a: 'on' }, { ...o.phone(), 'x-office-key': o.key })).code, 403);
  assert.equal((await o.join()).code, 409);
  await o.say({ a: 'on' });
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  o.later(10 * 60_000);
  assert.equal((await o.seen()).on, 0);
  assert.equal((await o.join()).code, 409);
  assert.equal((await o.say({ a: 'yes', id: a.id, code: a.code })).code, 409);
  await o.say({ a: 'on' });
  const k = (await o.join()).json();
  await o.say({ a: 'off' });
  assert.deepEqual((await o.seen()).asking, []);
  assert.equal((await o.wait(k.ticket)).json().state, 'gone');
  assert.ok(j.ticket);
});
test('no on an old card holds for that device’s new request too, and says what it did', async (t) => {
  const o = await office(t);
  await o.join(); const [old] = (await o.seen()).asking;
  const j = (await o.join()).json();
  const r = await o.say({ a: 'no', id: old.id });
  assert.equal(r.code, 200); assert.match(r.json().did, /said no/);
  assert.deepEqual(r.json().asking, []);
  assert.deepEqual((await o.wait(j.ticket)).json(), { state: 'no' });
  const again = await o.join(); assert.equal(again.code, 429); assert.match(again.text, /said no/);
});
test('no on a card whose request has lapsed still holds; an answer that did nothing says so', async (t) => {
  const o = await office(t);
  await o.join(); const [old] = (await o.seen()).asking;
  o.later(30_000);
  assert.equal((await o.say({ a: 'no', id: old.id })).code, 200);
  assert.equal((await o.join()).code, 429);
  for (const body of [{ a: 'no', id: 'f'.repeat(16) }, { a: 'noall' }, { a: 'yes', id: old.id, code: old.code }]) {
    const r = await o.say(body); assert.equal(r.code, 409, body.a); assert.match(r.text, /[Nn]othing was done/, body.a);
  }
});
test('no after the device is in says that it did nothing', async (t) => {
  const o = await office(t);
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  await o.say({ a: 'yes', id: a.id, code: a.code }); await o.wait(j.ticket);
  const r = await o.say({ a: 'no', id: a.id }); assert.equal(r.code, 409); assert.match(r.text, /already in/);
});
test('/here gives the same number of proofs, whatever is let in', async (t) => {
  const o = await office(t);
  const none = await o.proofs();
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  await o.say({ a: 'yes', id: a.id, code: a.code }); await o.wait(j.ticket);
  const one = await o.proofs();
  await o.say({ a: 'out', id: (await o.seen()).devices[0].id });
  const out = await o.proofs();
  assert.deepEqual([one.length, out.length], [none.length, none.length]);
  assert.deepEqual(await o.proofs(), out, 'the made-up ones hold still, or they would be told from the real ones');
});
test('a ticket is the asker’s: another address collects nothing with it', async (t) => {
  const o = await office(t);
  const j = (await o.join('100.0.0.1')).json(), [a] = (await o.seen()).asking;
  await o.say({ a: 'yes', id: a.id, code: a.code });
  assert.deepEqual((await o.wait(j.ticket, '100.66.6.6')).json(), { state: 'gone' });
  assert.equal((await o.wait(j.ticket, '100.0.0.1')).json().state, 'yes');
});
test('the computer only: each half of the rule', () => {
  assert.equal(atComputer(true, '', false), true);
  assert.equal(atComputer(false, '', false), false, 'the computer’s key and no phone');
  assert.equal(atComputer(true, '10.1.2.3', false), false, 'not on the private network’s listener');
  assert.equal(atComputer(true, '', true), false, 'not carried in from another device');
});
for (const gone of ['devices.mjs', 'join.html', 'join.js', 'devices.js', 'devices.css']) test(`without ${gone} the office still starts and stays up`, async (t) => {
  const at = fs.mkdtempSync(path.join(os.tmpdir(), 'part-')), root = fileURLToPath(new URL('..', import.meta.url));
  t.after(() => fs.rmSync(at, { recursive: true, force: true }));
  for (const d of ['src', 'assets', 'bin', 'cities', 'kit', 'use', 'package.json']) fs.cpSync(path.join(root, d), path.join(at, 'office', d), { recursive: true });
  fs.rmSync(path.join(at, 'office/src', gone));
  const p = makeProject(1); session(p); mainLog(p);
  const m = await import(pathToFileURL(path.join(at, 'office/src/server.mjs')).href);
  const srv = await m.serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  for (const url of ['/join', '/join.js', '/devices.js', '/devices.css']) assert.ok([200, 404].includes((await ask(port, url)).code), url);
  assert.equal((await ask(port, '/state.json', { 'x-office-key': m.keyOf(p.project) })).code, 200);
});
