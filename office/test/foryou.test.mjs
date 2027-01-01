// "For you": what the office serves of the pages folder, and what it never does. Made-up names only.
import test from 'node:test'; import assert from 'node:assert';
import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put } from './make.mjs';

// the path goes out exactly as written: fetch would tidy away the dots before the office saw them
function ask(port, where, headers = {}) {
  return new Promise((ok, no) => http.get({ host: '127.0.0.1', port, path: where, headers }, (res) => {
    const parts = []; res.on('data', (d) => parts.push(d)); res.on('end', () => ok({ code: res.statusCode, head: res.headers, body: Buffer.concat(parts).toString() }));
  }).on('error', no));
}
async function office(t, p = makeProject(1)) {
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const port = srv.address().port, key = keyOf(p.project);
  return { p, port, key, dir: path.join(p.project, '.office/pages'), list: async () => JSON.parse((await ask(port, '/pages.json', { 'x-office-key': key })).body).pages };
}
const stamp = (file, sec) => fs.utimesSync(file, new Date(sec * 1000), new Date(sec * 1000));

test('for you: no folder is an empty list; the list asks for the key', async (t) => {
  const o = await office(t);
  assert.deepEqual(await o.list(), []);
  assert.equal((await ask(o.port, '/pages.json')).code, 403);
});

test('for you: newest first, the page\'s own title as words, a folder with an index page, a name for a page without one', async (t) => {
  const o = await office(t);
  put(path.join(o.dir, 'old.html'), '<title>Old &amp; &lt;b&gt;plain&lt;/b&gt;</title><p>a'); stamp(path.join(o.dir, 'old.html'), 1000);
  put(path.join(o.dir, 'trip/index.html'), '<p>no title'); stamp(path.join(o.dir, 'trip/index.html'), 2000);
  put(path.join(o.dir, 'new one.html'), '<html><head><title>\n  New   report\n</title></head></html>'); stamp(path.join(o.dir, 'new one.html'), 3000);
  put(path.join(o.dir, '.hidden.html'), 'x'); put(path.join(o.dir, 'notes.txt'), 'x');
  const got = await o.list();
  assert.deepEqual(got.map((x) => [x.title, x.name, x.at]), [['New report', 'new one.html', 3000e3], ['trip', 'trip/index.html', 2000e3], ['Old & <b>plain</b>', 'old.html', 1000e3]]);
  assert.match(got[0].url, /^\/for-you-view\/[0-9a-f]{32}\/new%20one\.html$/);
});

test('for you: the way back stands round the page and the file is served as it is, also without a body tag', async (t) => {
  const o = await office(t), text = '<title>"<script>x</script>\'</title><p>bare';
  put(path.join(o.dir, 'bare.html'), '<p>bare');
  put(path.join(o.dir, 'evil.html'), text);
  const [url] = (await o.list()).filter((x) => x.name === 'bare.html').map((x) => x.url);
  const view = await ask(o.port, url);
  assert.equal(view.code, 200);
  assert.match(view.body, /href="\/">Back to the office<\/a>.*href="\/#for-you">All pages for you<\/a>/);
  assert.match(view.body, /sandbox="allow-scripts"/); // the frame's only scripts are the office's two, which stop it where its device is taken out
  assert.doesNotMatch(view.body.replace('<script src="/key.js"></script><script src="/foryou-out.js"></script>', ''), /allow-same-origin|<script/);
  const raw = await ask(o.port, url.replace('-view', ''));
  assert.equal(raw.body, '<p>bare'); assert.equal(fs.readFileSync(path.join(o.dir, 'bare.html'), 'utf8'), '<p>bare');
  const csp = raw.head['content-security-policy'];
  assert.match(csp, /^sandbox allow-scripts;/); assert.match(csp, /connect-src 'none'/); assert.match(csp, /form-action 'none'/); assert.doesNotMatch(csp, /allow-same-origin/);
  // a title is words in the frame too
  const evil = await ask(o.port, url.replace('bare.html', 'evil.html'));
  assert.doesNotMatch(evil.body.replace('<script src="/key.js"></script><script src="/foryou-out.js"></script>', ''), /<script|title="">/);
});

test('for you: only what lies in the folder is served', async (t) => {
  const o = await office(t);
  put(path.join(o.dir, 'a.html'), 'ok'); put(path.join(o.dir, '.secret.html'), 'S'); put(path.join(o.dir, '.d/x.html'), 'S'); put(path.join(o.dir, 'run.sh'), 'S');
  put(path.join(o.p.project, '.office/outside.html'), 'S'); put(path.join(o.p.root, 'far/far.html'), 'S');
  fs.symlinkSync(path.join(o.p.project, '.office/outside.html'), path.join(o.dir, 'link.html'));
  fs.symlinkSync(path.join(o.p.root, 'far'), path.join(o.dir, 'linked'));
  fs.linkSync(path.join(o.p.project, '.office/key'), path.join(o.dir, 'hard.txt'));
  const url = (await o.list())[0].url.replace('-view', ''), base = url.slice(0, url.lastIndexOf('/') + 1);
  assert.deepEqual((await o.list()).map((x) => x.name), ['a.html']);
  assert.equal((await ask(o.port, url)).code, 200);
  for (const bad of ['../outside.html', '%2e%2e/outside.html', '..%2foutside.html', '%2e%2e%2foutside.html', '..%5coutside.html', 'x/..%2f..%2foutside.html', '.secret.html', '%2esecret.html', '.d/x.html', 'link.html', 'linked/far.html', 'hard.txt', 'run.sh', 'a.html%00.png', '%', '', 'nothing.html', '../../key', '/etc/hosts']) {
    for (const where of [base + bad, base.replace('/for-you/', '/for-you-view/') + bad]) {
      const got = await ask(o.port, where);
      assert.ok([400, 403, 404].includes(got.code), `${where} ${got.code}`); assert.doesNotMatch(got.body, /^S$|>S</);
      assert.ok(!got.body.includes(o.key), where);
    }
  }
});

test('for you: a folder that is itself a link leads nowhere', async (t) => {
  const o = await office(t);
  put(path.join(o.p.root, 'far/far.html'), 'S');
  fs.mkdirSync(path.join(o.p.project, '.office'), { recursive: true });
  fs.symlinkSync(path.join(o.p.root, 'far'), o.dir);
  assert.deepEqual(await o.list(), []);
});

test('for you: the same door as the office, and a ticket that is not the key', async (t) => {
  const o = await office(t);
  put(path.join(o.dir, 'a.html'), 'ok');
  const url = (await o.list())[0].url, ticket = url.split('/')[2];
  assert.ok(!o.key.includes(ticket));
  assert.equal((await ask(o.port, url.replace(ticket, '0'.repeat(32)))).code, 403);
  assert.equal((await ask(o.port, url.replace(ticket, o.key))).code, 403);
  assert.equal((await ask(o.port, url, { host: 'elsewhere.example' })).code, 403);
  assert.equal((await ask(o.port, url, { 'x-forwarded-for': '100.64.0.2' })).code, 403);
  // the ticket opens nothing of the office
  assert.equal((await ask(o.port, '/state.json', { 'x-office-key': ticket })).code, 403);
});

test('for you: a film is served in pieces', async (t) => {
  const o = await office(t);
  put(path.join(o.dir, 'a.html'), 'ok'); put(path.join(o.dir, 'film.webm'), '0123456789');
  const film = (await o.list())[0].url.replace('-view', '').replace('a.html', 'film.webm');
  const whole = await ask(o.port, film);
  assert.deepEqual([whole.code, whole.head['accept-ranges'], whole.head['content-type'], whole.body], [200, 'bytes', 'video/webm', '0123456789']);
  for (const [range, body, said] of [['bytes=2-4', '234', 'bytes 2-4/10'], ['bytes=7-', '789', 'bytes 7-9/10'], ['bytes=-3', '789', 'bytes 7-9/10'], ['bytes=8-99', '89', 'bytes 8-9/10']]) {
    const got = await ask(o.port, film, { range });
    assert.deepEqual([got.code, got.body, got.head['content-range']], [206, body, said], range);
  }
  assert.equal((await ask(o.port, film, { range: 'bytes=20-' })).code, 416);
});
