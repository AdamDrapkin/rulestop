// The phone: nothing comes in from another device unless the person turned it on, and then only under the one name.
// The forwarded headers are the ones `tailscale serve` adds (ipn/ipnlocal/serve.go in Tailscale's public source):
// the name asked for is kept as Host, and X-Forwarded-Host, -Proto, -For are set; Funnel adds Tailscale-Funnel-Request.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { fileURLToPath } from 'node:url';
import http from 'node:http'; import https from 'node:https'; import { execFileSync } from 'node:child_process';
import { serve, keyOf } from '../src/server.mjs';
import { change, settings } from '../src/store.mjs';
import { talkKey } from '../src/onboarding.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, mainLog, session, temp } from './make.mjs';

const NAME = 'my-computer.tail1234.ts.net';
const ask = (port, url, headers = {}, method = 'GET', body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
const through = (name = NAME) => ({ host: name, 'x-forwarded-host': name, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' });
async function office(t, phone, welcome = false) {
  const p = makeProject(1); session(p); mainLog(p);
  if (phone) change(p.project, { phone });
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port, key = keyOf(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const state = async (headers) => (await ask(port, '/state.json', { 'x-office-key': key, ...headers })).code;
  const post = async (origin, headers = through()) => (await ask(port, '/look', { ...headers, 'x-office-key': key, origin, 'content-type': 'application/json' }, 'POST', JSON.stringify({ agent: 'helper-1', action: 'shuffle' }))).code;
  return { p, port, key, state, post };
}
test('off: the phone is refused, key or no key, whatever name it claims', async (t) => {
  const o = await office(t);
  assert.equal(await o.state(through()), 403);
  for (const host of [`127.0.0.1:${o.port}`, `localhost:${o.port}`]) assert.equal(await o.state(through(host)), 403, 'a forwarded request that claims to be this computer');
  assert.equal(await o.state({ host: NAME }), 403);
  assert.equal(await o.state({}), 200, 'this computer is as before');
  const r = await ask(o.port, '/', { ...through(), accept: 'text/html' });
  assert.equal(r.code, 403); assert.match(r.text, /not turned on/);
});
test('on: the one name is answered, with the key; a foreign name is not', async (t) => {
  const o = await office(t, NAME);
  assert.equal(await o.state(through()), 200);
  assert.equal((await ask(o.port, '/', through())).code, 200);
  assert.equal((await ask(o.port, '/state.json', through())).code, 403, 'no key');
  for (const name of ['evil.example', 'other.tail1234.ts.net', NAME + '.evil.example', `127.0.0.1:${o.port}`]) assert.equal(await o.state(through(name)), 403, name);
  assert.equal(await o.state({ host: NAME }), 403, 'the name alone, not forwarded');
  assert.equal(await o.state({ ...through(), 'x-forwarded-proto': 'http' }), 403, 'not over https');
});
test('on: a change needs the phone page\'s own https origin', async (t) => {
  const o = await office(t, NAME);
  for (const origin of ['https://evil.example', `http://${NAME}`, `http://127.0.0.1:${o.port}`]) assert.equal(await o.post(origin), 403, origin);
  assert.equal(await o.post(`https://${NAME}`), 200);
  assert.equal(await o.post(`https://${NAME}`, { host: `127.0.0.1:${o.port}` }), 403, 'a local post under the phone\'s origin');
});
test('Funnel is refused even when the phone is on, and the phone cannot close the office or speak for the session', async (t) => {
  const o = await office(t, NAME, true);
  assert.equal(await o.state({ ...through(), 'tailscale-funnel-request': '?1' }), 403);
  assert.equal((await ask(o.port, '/talk/wait', { ...through(), 'x-talk-key': talkKey(o.p.project) })).code, 403);
  assert.equal((await ask(o.port, '/stop', { ...through(), 'x-office-key': o.key, origin: `https://${NAME}`, 'content-type': 'application/json' }, 'POST')).code, 403);
  assert.equal((await ask(o.port, '/who?n=' + 'a'.repeat(32), through())).code, 403);
});
test('the one setting: turned on and off from the command line, at once, and only for a Tailscale name', async (t) => {
  const o = await office(t), set = (word) => execFileSync(process.execPath, [fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), o.p.project, 'phone', word], { encoding: 'utf8', stdio: 'pipe' });
  const said = set(`https://${NAME.toUpperCase()}/`);
  assert.ok(said.includes(`https://${NAME}/#k=${o.key}`));
  assert.equal(await o.state(through()), 200);
  set('off');
  assert.equal(await o.state(through()), 403);
  for (const bad of ['evil.example', '192.168.1.4', 'ts.net', 'a.ts.net.evil.example', 'on']) assert.throws(() => set(bad), /Not saved/, bad);
  change(o.p.project, { phone: 'evil.example' });
  assert.equal(await o.state(through('evil.example')), 403, 'a name written by hand that is not Tailscale\'s');
  assert.equal(settings(o.p.project).phone, 'evil.example');
});
// a stand-in for `tailscale serve`: https in front, the Host kept, the forwarded headers added
// The name is made up: the browser is given no proxy and resolves only it, to the stand-in, so nothing leaves this computer.
const lib = process.env.OFFICE_PLAYWRIGHT;
test('in a browser, through a stand-in for tailscale serve: the page opens and a click changes the office', { skip: !lib, timeout: 60e3 }, async (t) => {
  const dir = temp('oo-cert-'), k = path.join(dir, 'k'), c = path.join(dir, 'c');
  execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', `/CN=${NAME}`, '-keyout', k, '-out', c], { stdio: 'ignore' });
  const o = await office(t, NAME, true);
  sayYes(o.p.project); // the person's yes on this computer: before it the phone gets nothing
  const front = https.createServer({ key: fs.readFileSync(k), cert: fs.readFileSync(c) }, (req, res) => {
    const r = http.request({ host: '127.0.0.1', port: o.port, path: req.url, method: req.method, agent: false, headers: { ...req.headers, ...through(req.headers.host) } }, (got) => { res.writeHead(got.statusCode, got.headers); got.pipe(res); });
    req.pipe(r);
  });
  await new Promise((ok) => front.listen(0, '127.0.0.1', ok));
  t.after(() => { front.close(); front.closeAllConnections(); fs.rmSync(dir, { recursive: true, force: true }); });
  const noProxy = Object.fromEntries(Object.entries(process.env).filter(([n]) => !/_proxy$/i.test(n)));
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch({ env: noProxy, args: ['--no-proxy-server', `--host-resolver-rules=MAP ${NAME}:443 127.0.0.1:${front.address().port}, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1`] });
  t.after(() => chrome.close());
  const page = await chrome.newPage({ ignoreHTTPSErrors: true, viewport: { width: 390, height: 844 } }), refused = []; page.setDefaultTimeout(8000);
  page.on('response', (r) => { if (r.status() === 403) refused.push(r.url()); });
  await page.goto(`https://${NAME}/welcome#k=${o.key}`);
  await page.click('[data-a="next"]');
  await page.click('[data-a="yes"]');
  await page.click('[data-a="skipwork"]'); await page.click('[data-a="skipsee"]');
  await page.waitForSelector('[data-a="open"]');
  assert.deepEqual(refused, []);
});
