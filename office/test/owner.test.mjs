// The owner's own figure: asked, never guessed; kept in the project's .office folder; skipped is plain and not asked again.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import http from 'node:http';
import { ownerFigure } from '../src/owner-figure.mjs';
import { LISTS, ownerLook, ownerAnswered, setOwner, ownerAt } from '../src/looks.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, mainLog } from './make.mjs';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'owner-'));
const PICK = { body: 'woman', skin: LISTS.skin[5], style: 'bun', hair: LISTS.hair[2], cloth: 'blazer', shirt: LISTS.shirt[1] };

test('the figure stands in its own group, plain when nothing was chosen', () => {
  const plain = ownerFigure(null);
  assert.match(plain, /^<g class="owner">.*<\/g>$/s);
  assert.equal(ownerFigure(undefined), plain); assert.equal(ownerFigure({ skipped: true }), plain);
  assert.doesNotMatch(plain, /class="ppl"/);
  const mine = ownerFigure(PICK);
  for (const v of [PICK.skin, PICK.hair, PICK.shirt]) { assert.ok(mine.includes(v), v); assert.ok(!plain.includes(v), v); }
  for (const bad of [{ ...PICK, skin: '"><script>' }, { ...PICK, style: 'nope' }, { ...PICK, cloth: '"x' }]) assert.equal(ownerFigure(bad), plain);
  for (const style of LISTS.style) for (const cloth of LISTS.cloth) assert.notEqual(ownerFigure({ ...PICK, style, cloth }), plain);
});

test('not asked, skipped and chosen, kept in one file', () => {
  const dir = tmp();
  assert.equal(ownerLook(dir), null); assert.equal(ownerAnswered(dir), false);
  assert.equal(setOwner(dir, { skip: true }), true);
  assert.equal(ownerLook(dir), null); assert.equal(ownerAnswered(dir), true);
  assert.equal(setOwner(dir, PICK), true);
  assert.deepEqual(ownerLook(dir), PICK);
  assert.deepEqual(fs.readdirSync(dir), ['owner.json']);
  for (const bad of [{ ...PICK, body: 'x' }, { ...PICK, skin: '#000000' }, { ...PICK, style: 'mohawk' }, {}]) assert.equal(setOwner(dir, bad), false);
  assert.deepEqual(ownerLook(dir), PICK);
  ownerAt(dir); assert.deepEqual(ownerLook(), PICK);
});

const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); });
  r.on('error', no); r.end(body);
});

test('the welcome asks, also before a yes, and remembers; the office card leads back to it', async (t) => {
  const p = makeProject(2); mainLog(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port, key = keyOf(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  for (const u of ['/owner-figure.mjs', '/people.mjs']) assert.equal((await ask(port, u)).code, 200, u);
  const head = { 'x-office-key': key }, post = (b) => ask(port, '/welcome/do', { method: 'POST', headers: { ...head, origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json' }, body: JSON.stringify(b) });
  const view = async () => JSON.parse((await ask(port, '/welcome/state', { headers: head })).text);
  let v = await view();
  assert.deepEqual(v.you, { answered: false, look: null });
  assert.deepEqual(Object.keys(v.youParts), ['skin', 'style', 'hair', 'cloth', 'shirt']);
  assert.equal((await post({ a: 'you', body: 'robot' })).code, 400);
  assert.equal((await post({ a: 'you', ...PICK })).code, 200);
  assert.deepEqual((await view()).you, { answered: true, look: PICK });
  assert.deepEqual(ownerLook(), PICK);
  assert.equal((await post({ a: 'you', skip: true })).code, 200);
  assert.deepEqual((await view()).you, { answered: true, look: null });
  assert.equal(ownerLook(), null);
  await post({ a: 'next' }); await post({ a: 'yes' });
  assert.match((await ask(port, '/state.json', { headers: head })).text, /href=\\"\/welcome#you\\"/);
});
