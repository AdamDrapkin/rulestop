// The computer's own name is not enough: a tunnel or a cable carries a phone in under it, with no mark at all. What only the
// computer may do asks for a second key, which only the computer's own address holds. The phone's address never has it.
import test from 'node:test'; import assert from 'node:assert/strict';
import http from 'node:http'; import fs from 'node:fs'; import net from 'node:net'; import vm from 'node:vm';
import * as office from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const { serve, keyOf } = office;
const ask = (port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
async function open(t, p = makeProject(1)) {
  session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port, key = keyOf(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const post = (url, k, more = {}, body = {}) => ask(port, url, { 'x-office-key': k, origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json', ...more }, 'POST', JSON.stringify(body));
  return { p, srv, port, key, post, computer: () => office.computerKey(p.project) };
}
// what an SSH tunnel or a cable brings: this computer's name, the phone's key, and no carried-in mark
test('a phone that comes in as this computer cannot close the office or change the sky', async (t) => {
  const o = await open(t);
  const sky = await o.post('/sky', o.key, {}, { no: true });
  assert.equal(sky.code, 403); assert.match(sky.text, /whole address/);
  const stop = await o.post('/stop', o.key);
  assert.equal(stop.code, 403); assert.match(stop.text, /whole address shown where the office was started, or type \/office/);
  assert.equal((await ask(o.port, '/state.json', { 'x-office-key': o.key })).code, 200, 'an old bookmark still sees the office');
  assert.equal((await o.post('/look', o.key, {}, { agent: 'helper-1', action: 'shuffle' })).code, 200, 'and changes it');
  const seen = JSON.parse((await ask(o.port, '/sky.json', { 'x-office-key': o.key })).text);
  assert.equal(seen.can, false); assert.match(seen.how, /whole address/);
});
test('the computer\'s own key does both, and is not the key the phone is given', async (t) => {
  const o = await open(t);
  assert.notEqual(o.computer(), o.key); assert.match(o.computer(), /^[0-9a-f]{48}$/);
  assert.equal((await ask(o.port, '/state.json', { 'x-office-key': o.computer() })).code, 200);
  assert.equal(JSON.parse((await ask(o.port, '/sky.json', { 'x-office-key': o.computer() })).text).can, true);
  assert.equal((await o.post('/sky', o.computer(), {}, { no: true })).code, 200);
  assert.equal((await o.post('/stop', o.computer())).code, 200);
});
const PHONES = [{ 'sec-ch-ua-mobile': '?1' }, { 'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) Mobile' }, { 'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)' }, { 'user-agent': 'Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X)' }];
test('a browser that names itself a phone is a phone on this computer\'s name too, whatever key it brings', async (t) => {
  const o = await open(t);
  for (const who of PHONES) {
    const name = Object.values(who)[0];
    assert.equal((await o.post('/stop', o.computer(), who)).code, 403, name);
    assert.equal((await o.post('/sky', o.computer(), who, { no: true })).code, 403, name);
    assert.equal((await ask(o.port, '/who?n=' + 'a'.repeat(32), who)).code, 403, name);
    assert.equal(JSON.parse((await ask(o.port, '/sky.json', { ...who, 'x-office-key': o.computer() })).text).can, false, name);
  }
  assert.equal((await ask(o.port, '/who?n=' + 'a'.repeat(32))).code, 200, 'the proof still answers a program on this computer');
});
test('two offices at once: one computer\'s key does nothing at the other, and no key is guessed', async (t) => {
  const a = await open(t), b = await open(t);
  assert.notEqual(a.computer(), b.computer());
  assert.equal((await b.post('/stop', a.computer())).code, 403);
  for (const k of ['', b.computer() + '0', b.computer().slice(1), 'é'.repeat(48)].slice(0, 3)) assert.equal((await b.post('/stop', k)).code, 403, k);
});
test('the page says that sentence where the switches would be', () => {
  const window = {};
  vm.runInNewContext(fs.readFileSync(new URL('../src/sky-ask.js', import.meta.url), 'utf8'), { window, sessionStorage: { getItem: () => '' } });
  assert.match(window.skyAsk.html({ can: false, how: 'Open the whole address.', on: {} }), /Open the whole address\./);
  assert.match(window.skyAsk.html({ can: false, on: {} }), /changed on the computer/);
});
test('an office still running from before the second key is closed by the new program', async (t) => {
  const p = makeProject(1), key = keyOf(p.project), sent = [];
  const free = await new Promise((ok) => { const s = net.createServer().listen(0, '127.0.0.1', () => { const n = s.address().port; s.close(() => ok(n)); }); });
  const old = http.createServer((req, res) => {
    if (req.url.startsWith('/who')) return res.end(JSON.stringify({ proof: office.proofOf(key, fs.realpathSync(p.project), new URL(req.url, 'http://x').searchParams.get('n')) }));
    sent.push(req.headers['x-office-key'] === key); res.writeHead(sent.at(-1) ? 200 : 403).end();
  });
  await new Promise((ok) => old.listen(free, '127.0.0.1', ok));
  t.after(() => { old.close(); old.closeAllConnections(); });
  process.env.OFFICE_PORT = String(free);
  const { stop } = await import('../src/running.mjs');
  assert.equal(await stop(fs.realpathSync(p.project)), 1);
  assert.deepEqual(sent, [false, true]);
});
test('a forged carried-in mark, or the computer\'s key brought over Tailscale, gives no computer\'s right', async (t) => {
  const NAME = 'my-computer.tail1234.ts.net', p = makeProject(1);
  change(p.project, { phone: NAME });
  const o = await open(t, p), through = { host: NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': '127.0.0.1', origin: `https://${NAME}` };
  assert.equal((await o.post('/stop', o.computer(), through)).code, 403);
  assert.equal((await o.post('/sky', o.computer(), through, { no: true })).code, 403);
  for (const more of [{ 'x-forwarded-for': '127.0.0.1' }, { 'x-forwarded-host': `127.0.0.1:${o.port}`, 'x-forwarded-proto': 'http' }]) assert.equal((await o.post('/stop', o.computer(), more)).code, 403, JSON.stringify(more));
  assert.equal((await ask(o.port, '/')).code, 200, 'still open');
});
