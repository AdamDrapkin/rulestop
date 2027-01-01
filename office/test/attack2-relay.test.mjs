// A program without the key listens on another office port and passes the question "who are you" on to the real office.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import http from 'node:http'; import net from 'node:net';
import { serve } from '../src/server.mjs';
import { makeProject } from './make.mjs';

// two ports side by side, both free: the office's programs look through twenty from OFFICE_PORT on
async function pair() {
  const on = (port) => new Promise((ok) => { const s = net.createServer().once('error', () => ok(null)).listen(port, '127.0.0.1', () => ok(s)); });
  for (;;) {
    const a = await on(0), n = a.address().port, b = await on(n + 1);
    a.close(); b?.close();
    if (b) return n;
  }
}

test('an answer passed on from the real office does not make another port the office, and no key goes there', async (t) => {
  const p = makeProject(1), project = fs.realpathSync(p.project), first = await pair(), got = [];
  process.env.OFFICE_PORT = String(first);
  const { find, stop } = await import('../src/running.mjs');
  const real = await serve({ project, home: p.home, port: first + 1 });
  const relay = http.createServer((req, res) => {
    if (req.headers['x-office-key']) got.push(req.url);
    if (!req.url.startsWith('/who')) return res.writeHead(403).end();
    http.get({ host: '127.0.0.1', port: first + 1, path: req.url, agent: false }, (a) => a.pipe(res));
  });
  await new Promise((ok) => relay.listen(first, '127.0.0.1', ok));
  t.after(() => { for (const s of [relay, real]) { s.close(); s.closeAllConnections(); } });
  assert.deepEqual(await find(project), [first + 1]);
  assert.equal(await stop(project), 1);
  assert.deepEqual(got, []);
});
