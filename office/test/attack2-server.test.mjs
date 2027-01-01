// Second security round, the server: what another web page in the same browser is told and allowed. No model is started.
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { talkKey } from '../src/onboarding.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
async function office(t, welcome = false) {
  const p = makeProject(1); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  return { p, port, key: keyOf(p.project), own: computerKey(p.project), talk: talkKey(p.project) };
}
// default-src does not cover these two, so they are said by name
test('no answer lets a form be sent anywhere or the base address be moved', async (t) => {
  const o = await office(t, true);
  for (const url of ['/', '/welcome', '/page.js', '/nothing', '/?k=wrong']) {
    const csp = (await ask(o.port, url, { headers: { accept: 'text/html' } })).headers['content-security-policy'];
    assert.match(csp, /(^|; )form-action 'none'(;|$)/, url);
    assert.match(csp, /(^|; )base-uri 'none'(;|$)/, url);
  }
});
// a script, style or font tag needs no key and crosses origins unless the answer says otherwise
test('another origin cannot load the office\'s files into its own page', async (t) => {
  const o = await office(t, true);
  for (const url of ['/', '/welcome', '/page.js', '/look.css', '/archivo-var-latin.woff2', '/nothing'])
    assert.equal((await ask(o.port, url)).headers['cross-origin-resource-policy'], 'same-origin', url);
});
test('ordinary requests are still accepted', async (t) => {
  const o = await office(t), own = `http://127.0.0.1:${o.port}`, key = { 'x-office-key': o.own };
  const post = (body) => ({ method: 'POST', headers: { ...key, origin: own, 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const gets = ['/', '/look.css', '/page.js', '/sound.js', '/light.js', '/sky.js', '/welcome.js', '/records.js', '/records.css', '/brand.js', '/panel.css', '/archivo-var-latin.woff2', '/tower.mjs', `/who?n=${'0'.repeat(32)}`].map((u) => [u, {}, 200]);
  const keyed = ['/state.json', '/records.json', '/work.json', '/sky.json', '/brand.json'].map((u) => [u, { headers: key }, 200]);
  const all = [...gets, ...keyed, ['/', { headers: { 'sec-fetch-site': 'cross-site' } }, 200], [`/?k=${o.key}`, {}, 302], [`/?k=${o.own}`, {}, 302],
    ['/state.json', { headers: { 'x-office-key': o.key, host: `localhost:${o.port}` } }, 200], ['/seat', post({ all: true }), 200], ['/records', post({ a: 'suggest', work: 'plumbing' }), 200], ['/brand', post({ a: 'name', name: 'Made Up Co' }), 200]];
  assert.ok(all.length >= 20);
  for (const [url, how, code] of all) assert.equal((await ask(o.port, url, how)).code, code, url);
});
