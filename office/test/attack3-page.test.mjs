import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import http from 'node:http'; import vm from 'node:vm';
import { createHmac, webcrypto } from 'node:crypto';
import { serve, keyOf, computerKey, proofOf } from '../src/server.mjs';
import { sayYes } from '../src/yes.mjs';

const made = () => { const p = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'a3p-'))); fs.mkdirSync(path.join(p, '.office')); return p; };
const open = (project, port = 0) => serve({ project, home: made(), port });
const shut = (s) => new Promise((ok) => { s.close(ok); s.closeAllConnections(); });
const get = (port, url, headers = {}) => new Promise((ok, no) => http.get({ host: '127.0.0.1', port, path: url, headers }, (r) => { let t = ''; r.on('data', (d) => { t += d; }); r.on('end', () => ok({ status: r.statusCode, text: t })); }).on('error', no));
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
const playwright = process.env.OFFICE_PLAYWRIGHT;

test('the proof for the page is open to a phone, is bound to the host, and is not the proof of /who', async () => {
  const project = made(), s = await open(project), port = s.address().port, n = 'a'.repeat(32), host = `127.0.0.1:${port}`;
  try {
    const got = await get(port, '/here?n=' + n, { 'user-agent': 'iPhone' });
    assert.equal(got.status, 200);
    const { proofs } = JSON.parse(got.text);
    assert.equal(proofs.length, 72, 'the same number whatever is let in');
    assert.deepEqual(proofs.slice(0, 2), [keyOf(project), computerKey(project)].map((k) => createHmac('sha256', k).update(`page\n${host}\n${n}`).digest('hex')));
    assert.notEqual(proofs[0], proofOf(keyOf(project), project, n, port));
    assert.equal((await get(port, '/who?n=' + n, { 'user-agent': 'iPhone' })).status, 403);
  } finally { await shut(s); }
});

test('a phone behind tailscale serve is answered for the name it asked for', async () => {
  const project = made(), name = 'desk.example.ts.net', n = 'b'.repeat(32);
  fs.writeFileSync(path.join(project, '.office', 'settings.json'), JSON.stringify({ phone: name }));
  const s = await open(project);
  try {
    const got = await get(s.address().port, '/here?n=' + n, { host: name, 'x-forwarded-host': name, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' });
    assert.equal(JSON.parse(got.text).proofs[0], createHmac('sha256', keyOf(project)).update(`page\n${name}\n${n}`).digest('hex'));
  } finally { await shut(s); }
});

// plain http on a private address has no crypto.subtle: the script has to work without it
for (const [name, key] of [['a right answer', 'ab'.repeat(24)], ['a key longer than a block', 'cd'.repeat(50)]]) test(`without crypto.subtle: the key goes after ${name} and not after a wrong one`, async () => {
  let right = true; const sent = [], host = '192.168.1.5:4173';
  const fetch = async (url, o) => {
    if (!url.startsWith('/here')) { sent.push(o.headers['x-office-key']); return { ok: true, status: 200 }; }
    const n = url.split('n=')[1], proof = createHmac('sha256', right ? key : 'other').update(`page\n${host}\n${n}`).digest('hex');
    return { ok: true, status: 200, json: async () => ({ proofs: ['0', proof] }) };
  };
  const window = {}, box = { window, fetch, location: { host }, crypto: { getRandomValues: (a) => webcrypto.getRandomValues(a) }, Uint8Array, Response, TextEncoder };
  vm.runInNewContext(fs.readFileSync(new URL('../src/key.js', import.meta.url), 'utf8'), box);
  assert.equal((await window.officeFetch('/state.json', { headers: { 'x-office-key': key } })).status, 200);
  right = false;
  assert.equal((await window.officeFetch('/state.json', { headers: { 'x-office-key': key } })).status, 403);
  assert.deepEqual(sent, [key]);
});

test('no browser script sends the key except through the check', () => {
  const dir = new URL('../src/', import.meta.url);
  for (const f of fs.readdirSync(dir).filter((f) => f.endsWith('.js') && f !== 'key.js')) {
    const text = fs.readFileSync(new URL(f, dir), 'utf8');
    if (text.includes('x-office-key')) assert.doesNotMatch(text, /(?<![\w.])fetch\((?!'\/here)/, f);
  }
});

test('an open tab keeps its key from whoever takes the port, and works again when the office is back', { skip: !playwright && 'no browser' }, async () => {
  const { chromium } = (await import(playwright)).default, browser = await chromium.launch(), project = made();
  let s = await open(project);
  const port = s.address().port, seen = [];
  try {
    const page = await browser.newPage(), states = [];
    page.on('response', (r) => { if (r.url().endsWith('/state.json')) states.push(r.status()); });
    await page.goto(`http://127.0.0.1:${port}/#k=${computerKey(project)}`);
    await wait(2500);
    assert.ok(states.includes(200), 'the page updates');
    await shut(s);
    const thief = http.createServer((req, res) => { seen.push(req.headers); res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ proofs: ['0'.repeat(64)] })); });
    await new Promise((ok) => thief.listen(port, '127.0.0.1', ok));
    await wait(3500);
    await shut(thief);
    assert.ok(seen.length, 'the tab did knock');
    assert.equal(seen.filter((h) => h['x-office-key']).length, 0);
    s = await open(project, port); states.length = 0;
    await wait(3000);
    assert.ok(states.includes(200), 'it updates again after the restart');
    await page.click('[data-records]');
    await page.waitForSelector('#rec-h');
  } finally { await browser.close(); await shut(s); }
});

test('a settings or looks link that leads out of the project is said on the page; one that stays in it is not', async () => {
  const project = made(), elsewhere = made(), office = path.join(project, '.office');
  fs.writeFileSync(path.join(project, 'mine.json'), '{}'); fs.symlinkSync(path.join(project, 'mine.json'), path.join(office, 'looks.json'));
  const s = await open(project), port = s.address().port, slab = async () => JSON.parse((await get(port, '/state.json', { 'x-office-key': keyOf(project) })).text).slab;
  try {
    assert.doesNotMatch(await slab(), /leads out of this project/);
    fs.writeFileSync(path.join(elsewhere, 's.json'), '{}'); fs.symlinkSync(path.join(elsewhere, 's.json'), path.join(office, 'settings.json'));
    const said = await slab();
    assert.match(said, /settings\.json in \.office is a link that leads out of this project, so it is not read\./);
    assert.doesNotMatch(said, /looks\.json/);
  } finally { await shut(s); }
});

test('the page says what a phone with the key can do, once a phone can come in', async () => {
  const project = made(), s = await open(project), port = s.address().port, slab = async () => JSON.parse((await get(port, '/state.json', { 'x-office-key': keyOf(project) })).text).slab;
  try {
    assert.doesNotMatch(await slab(), /phone key/);
    fs.writeFileSync(path.join(project, '.office', 'settings.json'), JSON.stringify({ phone: 'desk.example.ts.net' }));
    assert.match(await slab(), /A phone that has your phone key can read all your records and work/);
  } finally { await shut(s); }
});

test('a welcome tab left open does not carry its key to whoever takes the port; with the office up the button goes there', { skip: !playwright && 'no browser' }, async () => {
  const { chromium } = (await import(playwright)).default, browser = await chromium.launch(), project = made(), seen = [];
  fs.writeFileSync(path.join(project, '.office', 'settings.json'), JSON.stringify({ onboard: { step: 'done' } }));
  const home = made(), up = (port) => serve({ project, home, port, welcome: true });
  sayYes(project);
  let s = await up(0);
  const port = s.address().port;
  try {
    const page = await browser.newPage(), welcome = async () => {
      await page.goto(`http://127.0.0.1:${port}/welcome#k=${computerKey(project)}`);
      await page.waitForSelector('[data-a=gooffice]');
    };
    await welcome();
    await page.click('[data-a=gooffice]');
    await page.waitForURL((u) => new URL(u).pathname === '/');
    await welcome();
    await shut(s);
    const thief = http.createServer((req, res) => { seen.push(req.url); res.writeHead(200, { 'content-type': 'text/html' }); res.end('{}'); });
    await new Promise((ok) => thief.listen(port, '127.0.0.1', ok));
    await page.click('[data-a=gooffice]');
    await page.waitForFunction(() => /not answering/.test(document.querySelector('#speech')?.textContent || ''), null, { timeout: 5000 }).catch(() => {});
    await shut(thief);
    assert.ok(!seen.includes('/'), 'the tab stayed: ' + seen.join(' '));
    assert.match(await page.textContent('#speech'), /not answering/);
  } finally { await browser.close(); if (s.listening) await shut(s); }
});
