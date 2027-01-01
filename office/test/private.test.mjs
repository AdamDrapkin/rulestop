// One private network besides Tailscale (ZeroTier, WireGuard): the office also listens on one private address the person
// names. What comes in there is a phone because of where it came in, whatever its headers say.
// The listening tests use a private address this computer already has, and are skipped where it has none.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import http from 'node:http'; import { execFileSync, spawn } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { privateName } from '../src/phone.mjs';
import { change, settings } from '../src/store.mjs';
import { talkKey } from '../src/onboarding.mjs';
import { list } from '../src/records.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const MINE = Object.values(os.networkInterfaces()).flat().map((a) => a.address).find((a) => privateName(a));
const none = { skip: !MINE && 'this computer has no private address' };
const BIN = (name) => fileURLToPath(new URL(`../bin/${name}.mjs`, import.meta.url));
const ask = (to, port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: to, port, path: url, method, headers, agent: false, timeout: 3000 }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('timeout', () => r.destroy(new Error('no answer'))); r.on('error', no); r.end(body);
});
async function office(t, address = MINE, welcome = false) {
  const p = makeProject(1); session(p); mainLog(p);
  if (address !== undefined) change(p.project, { private: address });
  // with the welcome on, nothing .office turns on is on until the person's yes on this computer
  if (welcome) sayYes(p.project);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port, key = keyOf(p.project), own = computerKey(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const host = `${MINE}:${port}`;
  const get = (url, headers = {}) => ask(MINE, port, url, { 'x-office-key': key, ...headers });
  const post = (url, body, headers = {}) => ask(MINE, port, url, { 'x-office-key': key, origin: `http://${host}`, 'content-type': 'application/json', ...headers }, 'POST', JSON.stringify(body));
  return { p, srv, port, key, own, host, get, post };
}
const refused = (port) => ask(MINE, port, '/').then(() => false, () => true);

test('only one private address written in numbers is taken: nothing open to all, public, a name, or with a port', () => {
  for (const good of ['10.1.2.3', '172.16.0.9', '172.31.255.1', '192.168.1.4', ' 192.168.1.4 ']) assert.equal(privateName(good), good.trim(), good);
  for (const bad of ['0.0.0.0', '127.0.0.1', '8.8.8.8', '172.15.0.1', '172.32.0.1', '192.169.0.1', '100.64.0.2', '169.254.1.1', '::1', '::', '[::1]', 'fd00::1', 'localhost', 'my-computer.local', '10.1.2.3:4173', 'http://10.1.2.3', '10.1.2', '10.1.2.256', '010.1.2.3', '10.01.2.3', '10.1.2.3.evil.example', '', undefined, null, {}, ['10.1.2.3', '10.1.2.4'], 3]) assert.equal(privateName(bad), '', String(bad));
});
test('with no setting, or rubbish in it, the office listens on this computer only', none, async (t) => {
  for (const word of [undefined, '0.0.0.0', 'evil.example', `${MINE}:80`, { a: 1 }, ['x']]) {
    const o = await office(t, word ?? null);
    assert.equal(o.srv.address().address, '127.0.0.1'); assert.equal(o.srv.aside, undefined, String(word));
    assert.ok(await refused(o.port), 'nothing listens on the network for ' + String(word));
  }
});
test('a settings file that is not one: the office opens on this computer only', none, async (t) => {
  const p = makeProject(1); session(p); keyOf(p.project);
  fs.writeFileSync(path.join(p.project, '.office', 'settings.json'), '{"private": ' + MINE);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  assert.ok(await refused(port));
});
test('an address this computer does not have: the office opens on this computer and says so', async (t) => {
  const o = await office(t, '10.255.254.253');
  assert.equal((await ask('127.0.0.1', o.port, '/')).code, 200);
  assert.deepEqual(o.srv.aside, { address: '10.255.254.253', up: false });
  assert.equal(JSON.parse((await ask('127.0.0.1', o.port, '/who?n=' + 'a'.repeat(32))).text).aside, '');
});
test('what comes in there is read with the office key, and only under that address and port', none, async (t) => {
  const o = await office(t);
  assert.equal((await ask(MINE, o.port, '/')).code, 200);
  assert.equal((await o.get('/state.json')).code, 200);
  assert.equal((await ask(MINE, o.port, '/state.json')).code, 403, 'no key');
  for (const host of [`127.0.0.1:${o.port}`, `localhost:${o.port}`, `[::1]:${o.port}`, MINE, `${MINE}:1`, `evil.example:${o.port}`, `${o.host}.evil.example`, `my-computer.tail1234.ts.net`]) assert.equal((await o.get('/state.json', { host })).code, 403, host);
  assert.equal((await ask('127.0.0.1', o.port, '/state.json', { 'x-office-key': o.key, host: o.host })).code, 403, 'that address does not open this computer\'s own listener');
  assert.equal((await ask('127.0.0.1', o.port, '/state.json', { 'x-office-key': o.key, host: `[::1]:${o.port}` })).code, 403);
});
test('it is a phone whatever its headers say: no closing, no sky, no session\'s door, no proof', none, async (t) => {
  const o = await office(t, MINE, true);
  const forged = { 'x-forwarded-for': '127.0.0.1', 'x-forwarded-host': `127.0.0.1:${o.port}`, 'x-forwarded-proto': 'https', 'user-agent': 'Mozilla/5.0 (Macintosh)', 'sec-ch-ua-mobile': '?0' };
  for (const more of [{}, forged]) for (const k of [o.key, o.own]) {
    assert.equal((await o.post('/stop', {}, { ...more, 'x-office-key': k })).code, 403);
    assert.equal((await o.post('/sky', { no: true }, { ...more, 'x-office-key': k })).code, 403);
    assert.equal((await o.get('/who?n=' + 'a'.repeat(32), { ...more, 'x-office-key': k })).code, 403);
    assert.equal((await o.get('/talk/wait', { ...more, 'x-talk-key': talkKey(o.p.project) })).code, 403);
    assert.equal(JSON.parse((await o.get('/sky.json', { ...more, 'x-office-key': k })).text).can, false);
  }
  assert.equal((await o.get('/state.json', forged)).code, 409, 'the forged marks change nothing: as ever, nothing is read before the yes');
  assert.equal((await ask('127.0.0.1', o.port, '/')).code, 302, 'and it is still open');
});
test('the Funnel mark is refused there too', none, async (t) => {
  const o = await office(t);
  assert.equal((await o.get('/state.json', { 'tailscale-funnel-request': '?1' })).code, 403);
});
test('choosing and adding a record work over its plain http, and only from the page\'s own address', none, async (t) => {
  const o = await office(t);
  for (const origin of ['http://evil.example', `https://${o.host}`, `http://127.0.0.1:${o.port}`, 'null', '']) assert.equal((await o.post('/look', { agent: 'helper-1', action: 'shuffle' }, { origin })).code, 403, origin);
  assert.equal((await o.post('/look', { agent: 'helper-1', action: 'shuffle' })).code, 200);
  assert.equal((await o.post('/records', { a: 'card', name: 'Jobs', kind: 'list' }, { origin: 'http://evil.example' })).code, 403);
  assert.equal((await o.post('/records', { a: 'card', name: 'Jobs', kind: 'list' })).code, 200);
  assert.equal((await o.post('/records', { a: 'add', part: list(o.p.project).parts[0].id, text: 'the Miller job' })).code, 200);
  assert.match(JSON.stringify(list(o.p.project)), /the Miller job/);
});
test('turned off, it is refused at once; closing the office closes both', none, async (t) => {
  const o = await office(t);
  change(o.p.project, { private: '' });
  assert.equal((await o.get('/state.json')).code, 403);
  change(o.p.project, { private: MINE });
  assert.equal((await o.get('/state.json')).code, 200);
  assert.equal((await ask('127.0.0.1', o.port, '/stop', { 'x-office-key': o.own, origin: `http://127.0.0.1:${o.port}`, 'content-type': 'application/json' }, 'POST')).code, 200);
  await new Promise((ok) => setTimeout(ok, 100));
  assert.ok(await refused(o.port));
});
test('two offices at once on the one address: each answers only its own key', none, async (t) => {
  const a = await office(t), b = await office(t);
  assert.equal((await a.get('/state.json')).code, 200); assert.equal((await b.get('/state.json')).code, 200);
  assert.equal((await b.get('/state.json', { 'x-office-key': a.key })).code, 403);
});
test('the setting from the command line, and the phone\'s address when the office starts: never the computer\'s key', none, async (t) => {
  const p = makeProject(1); session(p);
  const set = (word) => execFileSync(process.execPath, [BIN('set'), p.project, 'private', word], { encoding: 'utf8', stdio: 'pipe' });
  for (const bad of ['0.0.0.0', '8.8.8.8', 'my-computer', '10.1.2.3:80', 'on']) assert.throws(() => set(bad), /Not saved/, bad);
  assert.match(set('10.255.254.253'), /does not have that address/);
  assert.match(set(MINE), /not in use yet/); assert.equal(settings(p.project).private, MINE);
  const run = () => {
    const child = spawn(process.execPath, [BIN('office'), p.project, '0'], { env: { ...process.env, OFFICE_HOME: p.home } });
    t.after(() => child.kill());
    return new Promise((ok) => { let text = ''; child.stdout.on('data', (d) => { text += d; if (/Ctrl\+C/.test(text)) ok(text); }); });
  };
  const early = await run();
  assert.match(early, /private address .* is not in use yet.*say yes on its welcome page/);
  assert.doesNotMatch(early, /For your phone/);
  sayYes(p.project);
  const said = await run();
  const phone = said.match(new RegExp(`http://${MINE.replaceAll('.', '\\.')}:\\d+/#k=([0-9a-f]+)`));
  assert.ok(phone, said); assert.equal(phone[1], keyOf(fs.realpathSync(p.project))); assert.notEqual(phone[1], computerKey(fs.realpathSync(p.project)));
  set('off'); assert.equal(settings(p.project).private, '');
});
test('opened by the agent\'s skill, it says the phone\'s address, or that it is not listening there; and close closes both', none, async (t) => {
  for (const [named, says] of [[MINE, /inside your private network .*http:\/\/[\d.]+:(\d+)\/#k=([0-9a-f]{48})/], ['10.255.254.253', /not listening on your private address 10\.255\.254\.253/]]) {
    // named, and the person said yes on this computer
    const p = makeProject(1); session(p); change(p.project, { private: named }); sayYes(p.project);
    const env = { ...process.env, OFFICE_HOME: p.home, OFFICE_PORT: '4310', OFFICE_OPENER: process.platform === 'win32' ? 'where' : 'true' };
    const skill = (what) => execFileSync(process.execPath, [fileURLToPath(new URL('../skill/office/office.mjs', import.meta.url)), what, p.project], { env, encoding: 'utf8' });
    t.after(() => skill('close'));
    const said = skill('open'), got = said.match(says);
    assert.ok(got, said);
    assert.match(said, new RegExp(`Your office: http://127\\.0\\.0\\.1:\\d+/#k=${computerKey(fs.realpathSync(p.project))}`));
    if (got[2]) { assert.equal(got[2], keyOf(fs.realpathSync(p.project))); assert.equal((await ask(MINE, +got[1], '/')).code, 302, 'it listens there: a new office sends the first visit to the welcome'); }
    assert.match(skill('close'), /is closed/);
    if (got[2]) assert.ok(await ask(MINE, +got[1], '/').then(() => false, () => true));
  }
});

// Before the first yes nothing that .office turns on is on, also a setting that came with the project; and nobody is left to guess
test('a private address set before the first yes: nothing listens, it is said why, and the welcome page\'s yes turns it on', none, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const said = execFileSync(process.execPath, [BIN('set'), p.project, 'private', MINE], { encoding: 'utf8', stdio: 'pipe' });
  assert.match(said, /not in use yet.*say yes on its welcome page/s);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port, own = computerKey(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  assert.ok(await refused(port), 'before the yes');
  const press = (a) => ask('127.0.0.1', port, '/welcome/do', { 'x-office-key': own, origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json' }, 'POST', JSON.stringify({ a }));
  assert.equal((await press('next')).code, 200); assert.equal((await press('yes')).code, 200);
  assert.equal((await ask(MINE, port, '/')).code, 302, 'it listens at once, without closing the office');
  assert.deepEqual(srv.aside, { address: MINE, up: true });
});
test('a setting that came with the project: the skill says it is not in use and why, before the yes and after it', none, async (t) => {
  const p = makeProject(1); session(p); change(p.project, { private: MINE, phone: 'my-computer.tail1234.ts.net' });
  const env = { ...process.env, OFFICE_HOME: p.home, OFFICE_PORT: '4330', OFFICE_OPENER: process.platform === 'win32' ? 'where' : 'true' };
  const skill = (what) => execFileSync(process.execPath, [fileURLToPath(new URL('../skill/office/office.mjs', import.meta.url)), what, p.project], { env, encoding: 'utf8' });
  t.after(() => skill('close'));
  const before = skill('open');
  assert.match(before, /private address .* is not in use yet.*say yes on its welcome page/);
  assert.match(before, /phone name .* is not in use yet.*say yes on its welcome page/);
  assert.doesNotMatch(before, new RegExp(keyOf(fs.realpathSync(p.project))), 'no address for the phone');
  skill('close'); change(p.project, { private: '', phone: '' }); sayYes(p.project);
  // written into .office after the yes, by something other than the person's own command
  change(p.project, { private: MINE, phone: 'my-computer.tail1234.ts.net' });
  const after = skill('open');
  assert.match(after, /private address .* is not in use yet.*set\.mjs".* private /);
  assert.match(after, /phone name .* is not in use yet.*set\.mjs".* phone /);
});
