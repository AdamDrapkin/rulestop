// A new device gets in by a short code that is approved at the computer. The code page says nothing of the office; the
// device then has a key of its own, which the person can take away. The phone here comes in as `tailscale serve` carries it.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import http from 'node:http';
import { serve, keyOf, computerKey, pageProofOf } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { record } from '../src/yes.mjs';
import { makeProject, mainLog, session, put } from './make.mjs';

const NAME = 'my-computer.tail1234.ts.net';
const ask = (port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers, json: () => JSON.parse(text) })); });
  r.on('error', no); r.end(body);
});
async function office(t) {
  const p = makeProject(1); session(p); mainLog(p);
  change(p.project, { phone: NAME, name: 'Zebrafinch Plumbing' });
  let now = Date.parse('2026-12-25T12:00:00Z');
  const srv = await serve({ project: p.project, home: p.home, port: 0, clock: () => now }), port = srv.address().port;
  const shut = () => { srv.close(); srv.closeAllConnections(); }; t.after(shut);
  const key = keyOf(p.project), own = computerKey(p.project);
  const phone = (from = '100.64.0.2', ua = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)') => ({ host: NAME, 'x-forwarded-host': NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': from, 'user-agent': ua });
  const post = (url, body, headers) => ask(port, url, { 'content-type': 'application/json', origin: headers['x-forwarded-proto'] ? 'https://' + headers.host : 'http://' + headers.host, ...headers }, 'POST', JSON.stringify(body));
  const computer = { host: `127.0.0.1:${port}`, 'x-office-key': own };
  const join = (from, ua) => post('/join/ask', {}, phone(from, ua));
  const wait = (ticket, from) => post('/join/wait', { ticket }, phone(from));
  const seen = async () => (await ask(port, '/devices.json', computer)).json();
  const say = (body, headers = computer) => post('/devices', body, headers);
  const state = (k, from) => ask(port, '/state.json', { ...phone(from), 'x-office-key': k });
  const later = (ms) => { now += ms; };
  // a device all the way in
  const enter = async (from = '100.64.0.2') => {
    const j = (await join(from)).json(); const a = (await seen()).asking.find((x) => x.code === j.code);
    assert.equal((await say({ a: 'yes', id: a.id, code: a.code })).code, 200);
    return (await wait(j.ticket, from)).json().key;
  };
  await say({ a: 'on' });
  return { p, port, key, own, phone, computer, post, join, wait, seen, say, state, later, enter };
}

test('the code is shown on the device and at the computer, with kind and time; yes gives the device a key of its own', async (t) => {
  const o = await office(t);
  const r = await o.join(); assert.equal(r.code, 200);
  const j = r.json(); assert.match(j.code, /^\d{6}$/); assert.match(j.ticket, /^[0-9a-f]{48}$/);
  const [a] = (await o.seen()).asking;
  assert.equal(a.code, j.code); assert.equal(a.kind, 'iPhone'); assert.equal(a.at, Date.parse('2026-12-25T12:00:00Z'));
  assert.deepEqual((await o.wait(j.ticket)).json(), { state: 'waiting' });
  assert.equal((await o.say({ a: 'yes', id: a.id, code: a.code })).code, 200);
  const got = (await o.wait(j.ticket)).json();
  assert.equal(got.state, 'yes'); assert.match(got.key, /^[0-9a-f]{48}$/);
  assert.notEqual(got.key, o.key); assert.notEqual(got.key, o.own);
  assert.equal((await o.state(got.key)).code, 200);
  const [d] = (await o.seen()).devices; assert.equal(d.name, 'iPhone'); assert.ok(d.seen); assert.ok(!JSON.stringify(d).includes(got.key));
});
test('the key address still works', async (t) => {
  const o = await office(t);
  assert.equal((await o.state(o.key)).code, 200);
});
test('the code works once', async (t) => {
  const o = await office(t);
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  await o.say({ a: 'yes', id: a.id, code: a.code });
  assert.equal((await o.wait(j.ticket)).json().state, 'yes');
  assert.equal((await o.wait(j.ticket)).json().state, 'gone', 'the key is handed out one time');
  assert.equal((await o.say({ a: 'yes', id: a.id, code: a.code })).code, 409, 'a second yes');
  assert.equal((await o.seen()).devices.length, 1);
});
test('an old code is worth nothing', async (t) => {
  const o = await office(t);
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  for (let i = 0; i < 20; i++) { o.later(10_000); await o.wait(j.ticket); }
  assert.deepEqual((await o.seen()).asking, []);
  assert.equal((await o.say({ a: 'yes', id: a.id, code: a.code })).code, 409);
  assert.equal((await o.wait(j.ticket)).json().state, 'gone');
});
test('a yes for a device that has gone is refused, and nothing is recorded', async (t) => {
  const o = await office(t);
  await o.join(); const [a] = (await o.seen()).asking;
  o.later(30_000);
  const r = await o.say({ a: 'yes', id: a.id, code: a.code });
  assert.equal(r.code, 409); assert.match(r.text, /no longer waiting/);
  assert.deepEqual((await o.seen()).devices, []);
});
test('guessing: wrong tickets are few, and they do not shut the others out; a yes needs the right code', async (t) => {
  const o = await office(t);
  const codes = [];
  for (let i = 0; i < 10; i++) codes.push((await o.wait('0'.repeat(47) + i, '100.64.0.9')).code);
  assert.equal((await o.wait('f'.repeat(48), '100.64.0.9')).code, 429);
  assert.equal((await o.join('100.64.0.9')).code, 429);
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  assert.ok(j.code, 'the owner still gets a code');
  assert.equal((await o.say({ a: 'yes', id: a.id, code: a.code === '000000' ? '000001' : '000000' })).code, 409);
  assert.deepEqual((await o.wait(j.ticket)).json(), { state: 'waiting' });
});
test('two devices never have one code, also when the random source gives the same number twice', async (t) => {
  const o = await office(t);
  const codes = new Set();
  for (let i = 1; i <= 5; i++) codes.add((await o.join('100.64.0.' + i)).json().code);
  assert.equal(codes.size, 5);
  const { Joining } = await import('../src/devices.mjs');
  const numbers = [7, 7, 8], two = new Joining({ clock: () => 0, number: () => numbers.shift() });
  assert.deepEqual([two.ask('a', 'iPhone').code, two.ask('b', 'iPad').code], ['000007', '000008']);
});
test('two devices: a yes lets in the one it was said for', async (t) => {
  const o = await office(t);
  const one = (await o.join('100.64.0.1')).json(), two = (await o.join('100.64.0.2')).json();
  const a = (await o.seen()).asking.find((x) => x.code === two.code);
  await o.say({ a: 'yes', id: a.id, code: a.code });
  assert.equal((await o.wait(one.ticket, '100.64.0.1')).json().state, 'waiting');
  assert.equal((await o.wait(two.ticket)).json().state, 'yes');
});
test('somebody who keeps asking has one request at a time and few in all; a no bars them and the owner gets through', async (t) => {
  const o = await office(t);
  for (let i = 0; i < 20; i++) await o.join('100.64.0.66');
  assert.equal((await o.seen()).asking.length, 1);
  assert.equal((await o.join('100.64.0.66')).code, 429);
  for (let i = 1; i <= 4; i++) assert.equal((await o.join('10.0.0.' + i)).code, 200);
  assert.equal((await o.join()).code, 429, 'no more than five at once');
  assert.equal((await o.say({ a: 'noall' })).code, 200);
  assert.equal((await o.join('10.0.0.1')).code, 429, 'the one who was told no waits');
  assert.equal((await o.join()).code, 200, 'the owner does not');
});
test('no: the device is told and gets nothing', async (t) => {
  const o = await office(t);
  const j = (await o.join()).json(), [a] = (await o.seen()).asking;
  await o.say({ a: 'no', id: a.id });
  assert.deepEqual((await o.wait(j.ticket)).json(), { state: 'no' });
  assert.deepEqual((await o.seen()).devices, []);
});
test('yes and no are said at the computer only, never by another device', async (t) => {
  const o = await office(t);
  const mine = await o.enter();
  await o.join('100.64.0.5'); const [a] = (await o.seen()).asking;
  const body = { a: 'yes', id: a.id, code: a.code };
  for (const k of [o.key, mine, o.own]) {
    const headers = { ...o.phone(), 'x-office-key': k };
    assert.equal((await o.say(body, headers)).code, 403);
    assert.equal((await ask(o.port, '/devices.json', headers)).text, '{"here":false}', 'not who asks, not who is in');
  }
  for (const k of [o.key, mine]) assert.equal((await o.say(body, { host: `127.0.0.1:${o.port}`, 'x-office-key': k })).code, 403, 'not with a phone’s key either');
});
test('another website asking is refused', async (t) => {
  const o = await office(t);
  const h = o.phone();
  assert.equal((await o.post('/join/ask', {}, { ...h, origin: 'https://evil.example' })).code, 403);
  assert.equal((await o.post('/join/ask', {}, { ...h, 'sec-fetch-site': 'cross-site' })).code, 403);
  assert.equal((await ask(o.port, '/join/ask', { ...h, origin: 'https://' + NAME, 'content-type': 'text/plain' }, 'POST', '{}')).code, 403);
  assert.equal((await o.post('/devices', { a: 'noall' }, { ...o.computer, origin: 'https://evil.example' })).code, 403);
  assert.deepEqual((await o.seen()).asking, []);
});
test('a waiting device sees nothing of the office, not even its name; the code stands in no address', async (t) => {
  const o = await office(t);
  const j = (await o.join()).json();
  const texts = [(await ask(o.port, '/join', o.phone())).text, (await ask(o.port, '/join.js', o.phone())).text, (await o.wait(j.ticket)).text];
  for (const text of texts) for (const secret of ['Zebrafinch', 'helper', o.key, o.own, path.basename(o.p.project)]) assert.ok(!text.toLowerCase().includes(secret.toLowerCase()), secret);
  assert.ok(!/<title>[^<]*office/i.test(texts[0]));
  assert.equal((await ask(o.port, '/state.json', o.phone())).code, 403);
  assert.equal((await ask(o.port, '/join/ask?code=' + j.code, o.phone())).code, 404, 'nothing is asked by address');
});
test('taken out: refused at the next request, told to wipe what it kept, and its page links stop', async (t) => {
  const o = await office(t);
  const mine = await o.enter();
  put(path.join(o.p.project, '.office/pages/report.html'), '<title>Report</title><p>hello</p>');
  const list = (await ask(o.port, '/pages.json', { ...o.phone(), 'x-office-key': mine })).json().pages;
  assert.ok(list.length, 'there is a page to open');
  assert.equal((await ask(o.port, list[0].url, o.phone())).code, 200);
  const [d] = (await o.seen()).devices;
  assert.equal((await o.say({ a: 'out', id: d.id })).code, 200);
  const r = await o.state(mine);
  assert.equal(r.code, 403); assert.equal(r.headers['x-office-out'], '1'); assert.equal(r.headers['clear-site-data'], '"cache", "storage"');
  assert.equal((await ask(o.port, list[0].url, o.phone())).code, 403);
  assert.deepEqual((await o.seen()).devices, []);
  const proofs = (await ask(o.port, '/here?n=' + 'a'.repeat(32), o.phone())).json().proofs;
  assert.ok(proofs.includes(pageProofOf(mine, NAME, 'a'.repeat(32))), 'its open tab can still ask, and so hear that it is out');
});
test('a device can be named, and its key is kept outside the project', async (t) => {
  const o = await office(t);
  const mine = await o.enter(); const [d] = (await o.seen()).devices;
  await o.say({ a: 'name', id: d.id, name: 'Kitchen tablet\u0007  ' + 'x'.repeat(90) });
  const [after] = (await o.seen()).devices;
  assert.match(after.name, /^Kitchen tablet x/); assert.ok(after.name.length <= 40);
  for (const f of fs.readdirSync(path.join(o.p.project, '.office'), { recursive: true })) { const file = path.join(o.p.project, '.office', String(f)); if (fs.statSync(file).isFile()) assert.ok(!fs.readFileSync(file, 'utf8').includes(mine)); }
  assert.equal(record(o.p.project).devices.length, 1);
  // a new office folder: the devices were let into another
  fs.rmSync(path.join(o.p.project, '.office/key')); keyOf(o.p.project);
  assert.equal(record(o.p.project).devices, undefined);
});
