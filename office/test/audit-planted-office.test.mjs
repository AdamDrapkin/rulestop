// A project fetched from somebody else can carry its own .office folder. Its keys are known to whoever made it, and its
// settings must not stand for the person's yes.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import http from 'node:http'; import { createHash } from 'node:crypto';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { state, talkKey } from '../src/onboarding.mjs';
import { saidYes, sayYes, record } from '../src/yes.mjs';
import { settings } from '../src/store.mjs';
import { addPart, list } from '../src/records.mjs';
import { makeProject, put } from './make.mjs';

test('keys and a yes that came with the project are not used', async (t) => {
  const project = makeProject(0).project, home = fs.mkdtempSync(path.join(os.tmpdir(), 'audit-home-'));
  const known = 'ab'.repeat(24), office = path.join(project, '.office');
  fs.mkdirSync(office);
  // ordinary file rights, as a clone or an unpacked download leaves them
  for (const [name, text] of [['key', known], ['computer-key', known], ['settings.json', JSON.stringify({ onboard: { step: 'done', read: true } })]]) {
    fs.writeFileSync(path.join(office, name), text);
  }
  const srv = await serve({ project, home, port: 0, welcome: true });
  t.after(() => { srv.close(); srv.closeAllConnections(); for (const d of [project, home]) fs.rmSync(d, { recursive: true, force: true }); });
  const r = await fetch(`http://127.0.0.1:${srv.address().port}/state.json`, { headers: { 'x-office-key': known } });
  assert.notEqual(r.status, 200, 'the planted key read the office, with no yes on this computer');
});

const KNOWN = 'cd'.repeat(24), NAME = 'my-computer.tail1234.ts.net', AT = '10.255.254.253';
// an office as one in use today, or as one somebody else made: finished welcome, keys, settings, and no yes kept here
function inUse(more = {}) {
  const p = makeProject(1), dir = path.join(p.project, '.office');
  for (const name of ['key', 'computer-key', 'talk-key']) put(path.join(dir, name), KNOWN);
  put(path.join(dir, 'settings.json'), JSON.stringify({ name: 'Made-up works', onboard: { step: 'done', read: true }, ...more }));
  return p;
}
const ask = (port, url, headers = {}, body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method: body ? 'POST' : 'GET', headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); });
  r.on('error', no); r.end(body);
});
async function open(t, p, more = {}) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true, ...more }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const head = () => ({ 'x-office-key': computerKey(p.project) });
  const press = async (b) => JSON.parse((await ask(port, '/welcome/do', { ...head(), origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json' }, JSON.stringify(b))).text);
  const view = async () => JSON.parse((await ask(port, '/welcome/state', head())).text);
  return { srv, port, head, press, view };
}
test('planted keys are replaced, all three, and stay replaced', () => {
  const p = inUse(), made = [keyOf(p.project), computerKey(p.project), talkKey(p.project)];
  for (const k of made) assert.match(k, /^[0-9a-f]{48}$/);
  assert.ok(!made.includes(KNOWN)); assert.equal(new Set(made).size, 3);
  assert.deepEqual([keyOf(p.project), computerKey(p.project), talkKey(p.project)], made);
});
test('a finished welcome that came with the project is not a yes', () => {
  const p = inUse(); assert.deepEqual(state(p.project), { step: 'ask', read: false });
});
test('a fresh project starts at hello and has no yes', () => {
  const p = makeProject(1); assert.deepEqual(state(p.project), { step: 'hello', read: false }); assert.equal(saidYes(p.project), false);
});
test('an office in use asks once more, then is back with its name, settings and cards', async (t) => {
  const p = inUse({ rooms: { 'helper-1': 'lab' } }); addPart(p.project, 'Owed', 'list');
  const o = await open(t, p);
  assert.equal((await ask(o.port, '/state.json', o.head())).code, 409);
  assert.equal((await o.view()).step, 'ask'); assert.equal((await o.view()).comes, undefined);
  const got = await o.press({ a: 'yes' });
  assert.deepEqual([got.view.step, got.view.read], ['done', true]);
  assert.equal((await ask(o.port, '/state.json', o.head())).code, 200);
  assert.equal(settings(p.project).name, 'Made-up works'); assert.deepEqual(settings(p.project).rooms, { 'helper-1': 'lab' });
  assert.deepEqual(list(p.project).parts.map((x) => x.name), ['Owed']);
});
test('the yes holds at the next opening, with the same keys', async (t) => {
  const p = inUse(); sayYes(p.project); const k = computerKey(p.project), o = await open(t, p);
  assert.equal(computerKey(p.project), k); assert.equal((await ask(o.port, '/state.json', o.head())).code, 200);
});
test('a No leaves what was kept, and a later yes still goes back to the office', async (t) => {
  const p = inUse(), o = await open(t, p);
  await o.press({ a: 'no' });
  assert.equal(settings(p.project).onboard.step, 'done');
  assert.equal((await o.press({ a: 'yes' })).view.step, 'done');
});
test('another .office in place of the one said yes to asks again', () => {
  const p = inUse(); sayYes(p.project); assert.equal(saidYes(p.project), true);
  fs.writeFileSync(path.join(p.project, '.office/key'), KNOWN);
  assert.equal(saidYes(p.project), false); assert.notEqual(keyOf(p.project), KNOWN); assert.equal(saidYes(p.project), false);
});
test('a yes for one project says nothing of another', () => {
  const p = inUse(), q = inUse(); sayYes(p.project); assert.equal(saidYes(q.project), false);
});
test('the yes is kept outside the project, also when a folder inside it is named for it', () => {
  const p = inUse(), before = process.env.RULESTOP_MEMORY, was = [process.env.HOME, process.env.USERPROFILE];
  process.env.RULESTOP_MEMORY = path.join(p.project, 'planted'); process.env.HOME = p.home; process.env.USERPROFILE = p.home;
  try { sayYes(p.project); assert.ok(!fs.existsSync(path.join(p.project, 'planted'))); assert.ok(fs.existsSync(path.join(p.home, '.claude/rulestop/office'))); }
  finally { process.env.RULESTOP_MEMORY = before; [process.env.HOME, process.env.USERPROFILE] = was.map((v) => v ?? ''); }
});
test('a phone, a private address and the weather stay off until the yes, are said before it, and then come on', async (t) => {
  const p = inUse({ phone: NAME, private: AT, sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } }), sent = [];
  const o = await open(t, p, { sky: { get: async (...a) => { sent.push(a); throw new Error('stand-in'); } } });
  const phone = () => ask(o.port, '/', { host: NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' });
  const v = await o.view();
  assert.equal(v.comes.length, 4); for (const word of [NAME, AT, 'National Weather Service', 'new key']) assert.ok(v.comes.join(' ').includes(word), word);
  assert.equal((await phone()).code, 403); assert.equal(o.srv.aside, undefined); assert.deepEqual(sent, []);
  await o.press({ a: 'yes' });
  await new Promise((r) => setTimeout(r, 300));
  assert.ok((await phone()).code < 400); assert.equal(o.srv.aside?.address, AT); assert.ok(sent.length > 0);
});
test('a key that was replaced is set aside only so that an older office can be closed', () => {
  const p = inUse(); keyOf(p.project); assert.equal(record(p.project).old.key, KNOWN);
});
test('an office still running from before the yes was kept outside is closed, not handed a new key', async (t) => {
  const p = inUse(), sent = [];
  const { proofOf } = await import('../src/server.mjs');
  const old = http.createServer((req, res) => {
    if (req.url.startsWith('/who')) return res.end(JSON.stringify({ proof: proofOf(KNOWN, p.project, new URL(req.url, 'http://x').searchParams.get('n')) }));
    sent.push(req.headers['x-office-key']); res.end();
  });
  // a free port, not a number of our own: the office reads OFFICE_PORT when it is loaded
  await new Promise((ok) => old.listen(0, '127.0.0.1', ok));
  t.after(() => { old.close(); old.closeAllConnections(); });
  process.env.OFFICE_PORT = String(old.address().port);
  const { stop, find } = await import('../src/running.mjs');
  assert.equal(await stop(p.project), 1); assert.deepEqual(sent, [KNOWN]);
  assert.deepEqual(await find(p.project), []); assert.equal(record(p.project).old, undefined);
});
test('a session waiting at an office in use is told the welcome is over at the yes', async (t) => {
  const p = inUse(), o = await open(t, p);
  const waiting = ask(o.port, '/talk/wait', { 'x-talk-key': talkKey(p.project) });
  await new Promise((r) => setTimeout(r, 100));
  await o.press({ a: 'yes' });
  const got = await Promise.race([waiting.then((r) => JSON.parse(r.text)), new Promise((r) => setTimeout(r, 2000, 'still waiting'))]);
  assert.deepEqual(got, { done: true });
});
test('a memory folder that is relative, or lies beside the project, does not count', () => {
  const p = inUse(), before = process.env.RULESTOP_MEMORY, was = [process.env.HOME, process.env.USERPROFILE];
  process.env.HOME = p.home; process.env.USERPROFILE = p.home;
  const beside = path.join(p.root, 'mem');
  try {
    for (const named of [path.relative(process.cwd(), beside), beside]) {
      process.env.RULESTOP_MEMORY = named;
      const file = path.join(beside, 'office', createHash('sha256').update(p.project).digest('hex').slice(0, 32) + '.json');
      put(file, JSON.stringify({ yes: true, made: { key: createHash('sha256').update(KNOWN).digest('hex') } }));
      assert.equal(saidYes(p.project), false, named);
    }
  } finally { process.env.RULESTOP_MEMORY = before; [process.env.HOME, process.env.USERPROFILE] = was.map((v) => v ?? ''); }
});
test('a settings file that arrives after the yes turns no way in on', async (t) => {
  const p = inUse(); sayYes(p.project);
  const sent = [], o = await open(t, p, { sky: { get: async () => { sent.push(1); throw new Error('stand-in'); } } });
  put(path.join(p.project, '.office/settings.json'), JSON.stringify({ onboard: { step: 'done', read: true }, phone: NAME, sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } }));
  assert.equal((await ask(o.port, '/', { host: NAME, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' })).code, 403);
  assert.equal((await ask(o.port, '/sky', { ...o.head(), origin: `http://127.0.0.1:${o.port}`, 'content-type': 'application/json' }, '{"on":"moon","value":true}')).code, 200);
  await new Promise((r) => setTimeout(r, 100));
  assert.deepEqual(sent, []);
});
