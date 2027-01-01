// Another program on this computer (also another user's) takes one of the office's ports and passes "/who" on to the
// real office. It must not be taken for this project's office, or the keys are handed to it.
import { makeProject } from './make.mjs';
import test from 'node:test'; import assert from 'node:assert'; import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';

const BASE = 47310;
process.env.OFFICE_PORT = String(BASE);
const { serve, computerKey } = await import('../src/server.mjs');
const { find, stop } = await import('../src/running.mjs');

test('a program that only passes /who on is not taken for the office, and gets no key', async (t) => {
  const project = makeProject(0).project, home = fs.mkdtempSync(path.join(os.tmpdir(), 'audit-home-'));
  const real = await serve({ project, home, port: BASE + 1 }), seen = [];
  const relay = http.createServer((req, res) => {
    if (req.headers['x-office-key']) seen.push(req.headers['x-office-key']);
    if (!req.url.startsWith('/who?')) return res.writeHead(200).end('ok');
    http.get({ host: '127.0.0.1', port: BASE + 1, path: req.url, agent: false }, (r) => r.pipe(res.writeHead(r.statusCode)));
  });
  await new Promise((ok) => relay.listen(BASE, '127.0.0.1', ok));
  t.after(() => { for (const s of [relay, real]) { s.close(); s.closeAllConnections(); } for (const d of [project, home]) fs.rmSync(d, { recursive: true, force: true }); });
  const found = await find(project);
  await stop(project);
  assert.deepEqual({ found, keyLeaked: seen.includes(computerKey(project)) }, { found: [BASE + 1], keyLeaked: false });
});

test('the proof names the port: the office is found on its own, and an older one is closed but not opened', async (t) => {
  const { proofOf, keyOf } = await import('../src/server.mjs');
  assert.notEqual(proofOf('k', 'p', 'n', 1), proofOf('k', 'p', 'n', 2));
  assert.notEqual(proofOf('k', 'p', 'n', 1), proofOf('k', 'p', 'n'));
  const project = makeProject(0).project;
  const key = keyOf(project), sent = [];
  const old = http.createServer((req, res) => {
    if (req.url.startsWith('/who')) return res.end(JSON.stringify({ proof: proofOf(key, project, new URL(req.url, 'http://x').searchParams.get('n')) }));
    sent.push(req.url); res.end();
  });
  await new Promise((ok) => old.listen(BASE + 2, '127.0.0.1', ok));
  t.after(() => { old.close(); old.closeAllConnections(); fs.rmSync(project, { recursive: true, force: true }); });
  assert.deepEqual(await find(project), [], 'never opened or handed a key');
  assert.deepEqual(sent, []);
  assert.equal(await stop(project), 1);
  assert.deepEqual(sent, ['/stop']);
});
