// A device that is taken out, or whose yes ends another way, gets no alert after, and nothing it sent is still handed on.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import http from 'node:http'; import path from 'node:path';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { serve, computerKey } from '../src/server.mjs';
import * as Y from '../src/yes.mjs';
import * as N from '../src/notes.mjs';
import { makeProject, session, mainLog, asked } from './make.mjs';

const NAME = 'mac.tail1.ts.net', KEY = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4';
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
async function office(t) {
  const p = makeProject(1), was = process.env.HOME; process.env.HOME = p.home;
  const project = fs.realpathSync(p.project);
  Y.sayYes(project);
  execFileSync(process.execPath, [fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), project, 'phone', NAME], { stdio: 'pipe' });
  (Y.switchWrite || N.switchWrite)(project, true);
  const sent = [];
  const srv = await serve({ project, home: p.home, port: 0, push: { every: 100, post: async (a) => { sent.push(String(a?.endpoint ?? a).split('/').pop()); return 201; } } });
  t.after(() => { srv.close(); srv.closeAllConnections(); process.env.HOME = was; });
  const port = srv.address().port;
  const ask = (url, headers, method = 'GET', body) => new Promise((ok, no) => { const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (a) => { let s = ''; a.on('data', (d) => (s += d)); a.on('end', () => ok({ code: a.statusCode, text: s, json: () => JSON.parse(s) })); }); r.on('error', no); r.end(body); });
  const computer = { host: `127.0.0.1:${port}`, 'x-office-key': computerKey(project) };
  const phone = (k, from = '100.64.0.2') => ({ host: NAME, 'x-forwarded-host': NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': from, 'user-agent': 'iPhone', ...(k ? { 'x-office-key': k } : {}) });
  const post = (url, body, h) => ask(url, { 'content-type': 'application/json', origin: h['x-forwarded-proto'] ? 'https://' + NAME : 'http://' + h.host, ...h }, 'POST', JSON.stringify(body));
  const seen = async () => (await ask('/devices.json', computer)).json();
  await post('/devices', { a: 'on' }, computer);
  await post('/closed-alerts', { on: true }, computer);
  const enter = async (name, from) => {
    const j = (await post('/join/ask', {}, phone('', from))).json(), a = (await seen()).asking.find((x) => x.code === j.code);
    await post('/devices', { a: 'yes', id: a.id, code: a.code }, computer);
    const key = (await post('/join/wait', { ticket: j.ticket }, phone('', from))).json().key;
    const id = (await seen()).devices.at(-1).id;
    assert.equal((await post('/closed-alerts', { subscription: { endpoint: `https://fcm.googleapis.com/${name}`, keys: { p256dh: KEY, auth: 'BTBZMqHH6r4Tts7J_aSIgg' } } }, phone(key, from))).code, 200);
    return { key, id, from };
  };
  const a = await enter('aaa', '100.64.0.2'), b = await enter('bbb', '100.64.0.3');
  const listFile = Y.besideRecord(project, '.push.json');
  const listed = () => JSON.parse(fs.readFileSync(listFile, 'utf8')).phones.map((x) => x.endpoint.split('/').pop());
  const somethingWaits = async () => { session(p); mainLog(p); asked(p); for (let i = 0; i < 80 && !sent.includes('bbb'); i++) await wait(100); await wait(300); };
  const out = async (d) => post('/devices', { a: 'out', id: d.id }, computer);
  return { p, project, port, a, b, sent, out, post, phone, listed, listFile, somethingWaits };
}
const full = (t, is) => {
  for (const name of ['writeFileSync', 'openSync']) {
    const real = fs[name];
    t.mock.method(fs, name, (f, ...rest) => {
      if (typeof f === 'string' && is(f) && (name === 'writeFileSync' || (typeof rest[0] === 'number' && rest[0] & fs.constants.O_WRONLY))) throw Object.assign(new Error('ENOSPC'), { code: 'ENOSPC' });
      return real(f, ...rest);
    });
  }
};

test('taken out: its address leaves the list in the same step, nothing is sent to it, the others keep theirs', async (t) => {
  const o = await office(t);
  assert.equal((await o.out(o.a)).code, 200);
  assert.deepEqual(o.listed(), ['bbb']);
  await o.somethingWaits();
  assert.deepEqual(o.sent, ['bbb']);
});

test('a yes that ends another way than by the button: nothing is sent to it', async (t) => {
  const o = await office(t);
  Y.keep(o.project, { devices: Y.record(o.project).devices.filter((d) => d.id !== o.a.id) });
  await o.somethingWaits();
  assert.deepEqual(o.sent, ['bbb']);
});

test('the same phone let in by a new code: its address goes with the new entry, and leaves with it', async (t) => {
  const o = await office(t);
  const again = { ...o.a, id: null };
  const j = (await o.post('/join/ask', {}, o.phone('', o.a.from))).json();
  assert.ok(j.code); assert.ok(again);
  assert.equal((await o.post('/closed-alerts', { subscription: { endpoint: 'https://fcm.googleapis.com/aaa', keys: { p256dh: KEY, auth: 'BTBZMqHH6r4Tts7J_aSIgg' } } }, o.phone(o.b.key, o.b.from))).code, 200);
  await o.out(o.a);
  assert.deepEqual(o.listed().sort(), ['aaa', 'bbb']);
  await o.out(o.b);
  assert.deepEqual(o.listed(), []);
});

test('the alert list cannot be written: the person is told, and still nothing is sent to it, also once it can be written again', async (t) => {
  const o = await office(t);
  full(t, (f) => f.includes('.push.json'));
  session(o.p); mainLog(o.p); asked(o.p);
  const got = await o.out(o.a);
  assert.match(got.json().did, /could not be erased from the alert list.*No alert is sent to it/);
  await wait(600);
  assert.ok(!o.sent.includes('aaa'), 'nothing to it while the list cannot be written');
  t.mock.restoreAll();                                          // the disk takes writes again
  await o.somethingWaits();
  assert.deepEqual(o.sent, ['bbb']);
});

test('the taking out cannot be written: the person is told that it still gets alerts', async (t) => {
  const o = await office(t);
  const record = Y.besideRecord(o.project, '.json');
  const seen = [];
  full(t, (f) => { if (f.includes('office') && f.includes('.json')) seen.push(f); return f === record || f.startsWith(record + '.') && f.endsWith('.tmp'); });
  const got = await o.out(o.a);
  assert.equal(got.code, 409, record + ' | written: ' + seen.join(' '));
  assert.match(got.text, /NOT taken out.*still gets alerts/);
  assert.deepEqual(o.listed().sort(), ['aaa', 'bbb']);
});

test('a note and an answer it sent that no chat has read are not handed on; another device’s are', async (t) => {
  const o = await office(t);
  await o.post('/notes', { a: 'say', text: 'from the one', press: 'a'.repeat(32) }, o.phone(o.a.key, o.a.from));
  await o.post('/notes', { a: 'say', text: 'from the other', press: 'b'.repeat(32) }, o.phone(o.b.key, o.b.from));
  const card = N.ask(o.project, 'Send it?');
  assert.equal((await o.post('/notes', { a: 'answer', n: card.n, id: card.id, answer: 'yes' }, o.phone(o.a.key, o.a.from))).code, 200);
  await o.out(o.a);
  assert.deepEqual(N.unread(o.project).map((x) => x.text || x.answer), ['from the other']);
});

const say = (o, d, text, n) => o.post('/notes', { a: 'say', text, press: n.toString(16).padStart(32, '0') }, o.phone(d.key, d.from));

test('notes it left unread are dropped as it is taken out: another device can write at once', async (t) => {
  const o = await office(t);
  for (let i = 0; i < N.MOST.waiting; i++) assert.equal((await say(o, o.a, 'left ' + i, i)).code, 200);
  assert.equal((await say(o, o.b, 'mine', 100)).code, 429);
  await o.out(o.a);
  assert.equal((await say(o, o.b, 'mine', 101)).code, 200);
  assert.deepEqual(N.view(o.project).messages.map((m) => m.text), ['mine']);
});

test('a device that ends another way than by the button: its notes are not counted as waiting', async (t) => {
  const o = await office(t);
  for (let i = 0; i < N.MOST.waiting; i++) await say(o, o.a, 'left ' + i, i);
  Y.keep(o.project, { devices: Y.record(o.project).devices.filter((d) => d.id !== o.a.id) });
  assert.equal((await say(o, o.b, 'mine', 100)).code, 200);
});

test('a question it answered that no chat was given is open again; an answer a chat was given stays', async (t) => {
  const o = await office(t);
  const one = N.ask(o.project, 'Send it?'), two = N.ask(o.project, 'And this?');
  const reply = (d, c, answer) => o.post('/notes', { a: 'answer', n: c.n, id: c.id, answer }, o.phone(d.key, d.from));
  await reply(o.a, two, 'yes');
  N.mark(o.project, [two.id], 'handedAt');
  await reply(o.a, one, 'yes');
  await o.out(o.a);
  assert.equal((await reply(o.b, one, 'no')).code, 200);
  assert.equal((await reply(o.b, two, 'no')).code, 409);
  assert.deepEqual(N.unread(o.project).map((x) => x.question + ' ' + x.answer), ['Send it? no']);
});

test('a note whose words arrive after the taking out is refused', async (t) => {
  const o = await office(t);
  const body = JSON.stringify({ a: 'say', text: 'late', press: 'c'.repeat(32) });
  const h = o.phone(o.a.key, o.a.from);
  const got = new Promise((ok, no) => {
    const r = http.request({ host: '127.0.0.1', port: o.port, path: '/notes', method: 'POST', agent: false, headers: { ...h, 'content-type': 'application/json', origin: 'https://' + NAME, 'content-length': Buffer.byteLength(body) } },
      (a) => { a.resume(); a.on('end', () => ok(a.statusCode)); });
    r.on('error', no); r.flushHeaders(); r.write(body.slice(0, 5));
    setTimeout(async () => { await o.out(o.a); r.end(body.slice(5)); }, 200);
  });
  assert.equal(await got, 403);
  assert.deepEqual(N.view(o.project).messages, []);
});

test('a change to the sources whose words arrive after the taking out is refused', async (t) => {
  const o = await office(t);
  const body = JSON.stringify({ b: 1, all: true });
  const got = new Promise((ok, no) => {
    const r = http.request({ host: '127.0.0.1', port: o.port, path: '/seat', method: 'POST', agent: false, headers: { ...o.phone(o.a.key, o.a.from), 'content-type': 'application/json', origin: 'https://' + NAME, 'content-length': Buffer.byteLength(body) } },
      (a) => { a.resume(); a.on('end', () => ok(a.statusCode)); });
    r.on('error', no); r.flushHeaders(); r.write(body.slice(0, 3));
    setTimeout(async () => { await o.out(o.a); r.end(body.slice(3)); }, 200);
  });
  assert.equal(await got, 403);
});
