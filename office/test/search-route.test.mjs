// The search box's address: the same key and the same yes as /records.json, 20 hits at a time.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, mainLog } from './make.mjs';

async function open(t, p, more = {}) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, ...more });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const own = `http://127.0.0.1:${srv.address().port}`;
  return { own, get: (path, headers = { 'x-office-key': keyOf(p.project) }) => fetch(own + path, { headers }) };
}
function filled(n) {
  const p = makeProject(1); mainLog(p);
  const part = addPart(p.project, 'Jobs', 'list').id;
  for (let i = 0; i < n; i++) addEntry(p.project, part, { text: `zebrawood order ${i}` });
  return { p, part };
}

test('without the key nothing is found', async (t) => {
  const o = await open(t, filled(1).p);
  assert.equal((await o.get('/search.json?q=zebrawood', {})).status, 403);
  assert.equal((await o.get('/search.json?q=zebrawood', { 'x-office-key': 'f'.repeat(48) })).status, 403);
});
test('before the yes on the welcome page nothing is searched', async (t) => {
  const o = await open(t, filled(1).p, { welcome: true });
  const r = await o.get('/search.json?q=zebrawood');
  assert.equal(r.status, 409); assert.doesNotMatch(await r.text(), /zebrawood order/);
});
test('20 hits at a time, the rest on asking, with the total', async (t) => {
  const o = await open(t, filled(27).p);
  const one = await (await o.get('/search.json?q=zebrawood')).json();
  assert.equal(one.total, 27); assert.equal(one.hits.length, 20);
  const two = await (await o.get('/search.json?q=zebrawood&from=20')).json();
  assert.equal(two.hits.length, 7);
  assert.equal(new Set([...one.hits, ...two.hits].map((h) => h.id)).size, 27);
  const bad = await (await o.get('/search.json?q=zebrawood&from=-5')).json();
  assert.equal(bad.hits.length, 20);
});
test('an empty query finds nothing, a very long one is cut', async (t) => {
  const o = await open(t, filled(2).p);
  assert.equal((await (await o.get('/search.json?q=')).json()).total, 0);
  const long = await o.get('/search.json?q=' + 'a'.repeat(5000));
  assert.equal(long.status, 200);
  assert.ok((await long.text()).length < 2000, 'the long query is not sent back whole');
});
test('a phone reads it as it reads the records', async (t) => {
  const { p } = filled(1), o = await open(t, p);
  const r = await o.get('/search.json?q=zebrawood', { 'x-office-key': keyOf(p.project), 'user-agent': 'Mozilla/5.0 (iPhone)' });
  assert.equal(r.status, 200); assert.equal((await r.json()).total, 1);
});
test('the page loads the search box and its files', async (t) => {
  const o = await open(t, filled(0).p);
  assert.match(await (await o.get('/')).text(), /<script src="\/search\.js"><\/script>/);
  for (const [path, type] of [['/search.js', /javascript/], ['/search.css', /css/]]) {
    const r = await o.get(path, {}); assert.equal(r.status, 200); assert.match(r.headers.get('content-type'), type);
  }
});
