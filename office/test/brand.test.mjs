// The person's own name and logo: kept in .office/, told by the file's first bytes, never anything that can run.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put } from './make.mjs';

export const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhWpA6gAAAABJRU5ErkJggg==', 'base64');
const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); });
  r.on('error', no); r.end(body);
});
async function office(p, t, welcome = false) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port, key = keyOf(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const headers = { 'x-office-key': key };
  const get = async (q = '') => JSON.parse((await ask(port, '/brand.json' + q, { headers })).text);
  const post = async (b) => { const r = await ask(port, '/brand', { method: 'POST', headers: { ...headers, origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json' }, body: JSON.stringify(b) }); return { code: r.code, text: r.text, ...(r.code === 200 ? JSON.parse(r.text) : {}) }; };
  const logo = (bytes) => post({ a: 'logo', data: bytes.toString('base64') });
  return { port, headers, get, post, logo };
}

test('no name set: no name and no letters; a name typed gives its first letters and a colour', async (t) => {
  const p = makeProject(1), o = await office(p, t);
  let b = await o.get(); assert.deepEqual([b.name, b.letters, b.logo], ['', '', '']);
  b = await o.post({ a: 'name', name: '  The Maple & Sons\u0007 Plumbing  ' });
  assert.equal(b.name, 'The Maple & Sons  Plumbing'); assert.equal(b.letters, 'MS'); assert.match(b.colour, /^#[0-9A-F]{6}$/i);
  assert.equal((await o.post({ a: 'name', name: 'élan' })).letters, 'É');
  assert.equal((await o.post({ a: 'name', name: '' })).name, '');
});
test('a name in business.json is the one shown, and the page says where it is from', async (t) => {
  const p = makeProject(1); put(path.join(p.project, '.office/business.json'), '{"name":"Acme Pipes"}');
  const o = await office(p, t), b = await o.post({ a: 'name', name: 'Other' });
  assert.deepEqual([b.name, b.from, b.letters], ['Acme Pipes', 'file', 'AP']);
});
test('png, jpg and webp are kept in .office by their first bytes, and one press takes the logo away', async (t) => {
  const p = makeProject(1), o = await office(p, t);
  const jpg = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2]), webp = Buffer.concat([Buffer.from('RIFF\x04\0\0\0WEBPVP8 '), Buffer.alloc(4)]);
  for (const [bytes, type] of [[PNG, 'png'], [jpg, 'jpeg'], [webp, 'webp']]) {
    const b = await o.logo(bytes);
    assert.equal(b.code, 200, type); assert.equal(b.data, `data:image/${type};base64,${bytes.toString('base64')}`);
    assert.deepEqual(fs.readFileSync(path.join(p.project, '.office/logo')), bytes);
    assert.equal((await o.get('?v=' + b.logo)).data, undefined, 'not sent again to a page that has it');
  }
  const b = await o.post({ a: 'remove' }); assert.equal(b.logo, ''); assert.ok(!fs.existsSync(path.join(p.project, '.office/logo')));
});
test('svg, a text called a picture, and more than 1 MB are refused, and the old logo stays', async (t) => {
  const p = makeProject(1), o = await office(p, t);
  await o.logo(PNG);
  for (const bytes of [Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'), Buffer.from('<html><script>1</script>'), Buffer.from('GIF89a'), Buffer.alloc(0)]) {
    const b = await o.logo(bytes); assert.equal(b.code, 400); assert.match(b.text, /png, jpg or webp/);
  }
  const big = await o.logo(Buffer.concat([PNG, Buffer.alloc(1 << 20)])); assert.equal(big.code, 400); assert.match(big.text, /1 MB/);
  assert.deepEqual(fs.readFileSync(path.join(p.project, '.office/logo')), PNG);
});
test('a logo that is a link or has been swapped for something else is not shown', async (t) => {
  const p = makeProject(1), o = await office(p, t), file = path.join(p.project, '.office/logo');
  put(file, '<svg/>'); assert.equal((await o.get()).logo, '');
  const secret = path.join(p.root, 'secret.png'); fs.writeFileSync(secret, PNG); fs.rmSync(file);
  try { fs.symlinkSync(secret, file); } catch { return; }
  assert.equal((await o.get()).logo, '');
});
test('no key, another site, or no yes on the welcome: nothing told and nothing kept', async (t) => {
  const p = makeProject(1), o = await office(p, t);
  assert.equal((await ask(o.port, '/brand.json')).code, 403);
  assert.equal((await ask(o.port, '/brand', { method: 'POST', headers: { ...o.headers, origin: 'http://example.com', 'content-type': 'application/json' }, body: '{"a":"name","name":"x"}' })).code, 403);
  const q = makeProject(1), w = await office(q, t, true);
  assert.equal((await ask(w.port, '/brand.json', { headers: w.headers })).code, 409);
  assert.equal((await w.post({ a: 'name', name: 'x' })).code, 409);
});
