// One address: localhost and 127.0.0.1 both open the office, and the first page sends one to the other.
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const ask = (port, url, headers = {}, method = 'GET') => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end();
});
async function office(t, welcome) {
  const p = makeProject(1); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  return { p, port, key: keyOf(p.project), local: { host: `localhost:${port}` } };
}
test('a first page asked for as localhost is sent to 127.0.0.1, address and all', async (t) => {
  const o = await office(t, false);
  for (const u of ['/', '/?k=' + o.key, '/?town']) {
    const r = await ask(o.port, u, o.local);
    assert.equal(r.code, 302, u); assert.equal(r.headers.location, `http://127.0.0.1:${o.port}${u}`);
  }
  assert.equal((await ask(o.port, '/')).code, 200, '127.0.0.1 is not sent on');
});
test('the welcome page is sent on too', async (t) => {
  const o = await office(t, true), r = await ask(o.port, '/welcome', o.local);
  assert.equal(r.code, 302); assert.equal(r.headers.location, `http://127.0.0.1:${o.port}/welcome`);
});
const lib = process.env.OFFICE_PLAYWRIGHT;
test('in a browser: opened as localhost, a click made at once is not refused', { skip: !lib, timeout: 60e3 }, async (t) => {
  const pw = (await import(lib)).default, browser = await pw.chromium.launch(), o = await office(t, true);
  t.after(() => browser.close());
  const page = await browser.newPage(), refused = []; page.setDefaultTimeout(8000);
  page.on('response', (r) => { if (r.status() === 403) refused.push(r.url()); });
  await page.goto(`http://localhost:${o.port}/welcome#k=${o.key}`);
  await page.click('[data-a="next"]');
  await page.waitForSelector('[data-a="yes"]');
  assert.equal(new URL(page.url()).host, `127.0.0.1:${o.port}`);
  assert.deepEqual(refused, []);
});
