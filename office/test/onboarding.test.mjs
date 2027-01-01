// The welcome: nothing is read before a yes, only lists' own looks and rooms come back, and it goes on where it stopped.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto'; import { spawn } from 'node:child_process';
import { serve, keyOf } from '../src/server.mjs';
import { accept, fit, talkKey, state } from '../src/onboarding.mjs';
import { saved, LISTS } from '../src/looks.mjs';
import { makeProject, mainLog, put, run, past, session } from './make.mjs';

const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
async function office(p, t) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port, key = keyOf(p.project);
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const own = `http://127.0.0.1:${port}`, page = { 'x-office-key': key };
  const post = async (b) => { const r = await ask(port, '/welcome/do', { method: 'POST', headers: { ...page, origin: own, 'content-type': 'application/json' }, body: JSON.stringify(b) }); return { code: r.code, ...(r.code === 200 ? JSON.parse(r.text) : {}) }; };
  const view = async () => JSON.parse((await ask(port, '/welcome/state', { headers: page })).text);
  const session = { 'x-talk-key': talkKey(p.project) };
  const wait = () => ask(port, '/talk/wait', { headers: session }).then((r) => JSON.parse(r.text));
  const answer = (id, text) => ask(port, '/talk/answer', { method: 'POST', headers: session, body: JSON.stringify({ id, text }) });
  return { srv, port, key, own, page, post, view, wait, answer, session };
}
const until = async (f) => { for (let i = 0; i < 100; i++) { if (await f()) return; await new Promise((r) => setTimeout(r, 20)); } assert.fail('did not happen'); };

// every way the code has of looking at a file or folder; a touch of anything that is the person's is written down
function watch(p) {
  // read with / on every system
  const touched = [], slashed = (f) => f.replaceAll('\\', '/'), theirs = [path.join(p.project, '.claude'), p.home].map(slashed);
  const names = ['openSync', 'readFileSync', 'readdirSync', 'opendirSync', 'createReadStream', 'open', 'readFile', 'readdir'];
  const real = names.map((n) => [fs, n, fs[n]]).concat(['open', 'readFile', 'readdir'].map((n) => [fs.promises, n, fs.promises[n]]));
  for (const [on, name, fn] of real) on[name] = function (f, ...rest) { if (typeof f === 'string' && theirs.some((d) => slashed(f).startsWith(d))) touched.push(`${name} ${slashed(f)}`); return fn.call(this, f, ...rest); };
  return { touched, stop: () => real.forEach(([on, name, fn]) => { on[name] = fn; }) };
}

test('before a yes no agent file and no record is opened, whatever is asked for', async (t) => {
  const p = makeProject(3); mainLog(p); run(p, 'helper-1');
  put(path.join(p.home, '.claude/agents/mine.md'), '---\nname: mine\ndescription: Keeps the books\n---\n');
  const w = watch(p);
  try {
    const o = await office(p, t);
    const first = await ask(o.port, '/?k=' + o.key); assert.equal(first.headers.location, '/#k=' + o.key);
    assert.equal((await ask(o.port, '/')).headers.location, '/welcome');
    for (const u of ['/welcome', '/welcome.js', '/look.css']) assert.equal((await ask(o.port, u)).code, 200, u);
    assert.equal((await ask(o.port, '/welcome/state')).code, 403);
    for (const u of ['/state.json', '/sound.json']) assert.equal((await ask(o.port, u, { headers: o.page })).code, 409, u);
    const change = { method: 'POST', headers: { ...o.page, origin: o.own, 'content-type': 'application/json' }, body: '{"agent":"helper-1","action":"shuffle"}' };
    for (const u of ['/look', '/seat', '/source']) assert.equal((await ask(o.port, u, change)).code, 409, u);
    for (const a of ['next', 'no']) await o.post({ a });
    for (const a of ['done', 'open', 'job', 'seat', 'say', 'surprise', 'claude']) assert.equal((await o.post({ a, agent: 'helper-1', words: 'x' })).code, 400, a);
    const v = await o.view(); assert.equal(v.read, false); assert.equal(v.agents, undefined); assert.equal(v.floor, undefined);
    await new Promise((r) => setTimeout(r, 100));
    assert.deepEqual(w.touched, []);
    // "Show me the files first": names from the folders, not one file opened
    const got = await o.post({ a: 'files' });
    assert.deepEqual(got.files.shown, ['this project: helper-1.md', 'this project: helper-2.md', 'this project: helper-3.md', 'your home folder: mine.md']);
    assert.ok(w.touched.every((x) => /^readdirSync .*agents$/.test(x)), w.touched.join('\n'));
    // and the watch does see the reading once there is a yes
    w.touched.length = 0;
    assert.equal((await o.post({ a: 'yes' })).view.agents.length, 4);
    assert.ok(w.touched.some((x) => /helper-1\.md$/.test(x)) && w.touched.some((x) => x.includes('.claude/projects')), 'the watch sees nothing');
  } finally { w.stop(); }
});

test('the steps: rooms and a move, looks that fit, a stopped welcome goes on, and then the office opens straight away', async (t) => {
  const p = makeProject(2, (i) => ['Keeps the invoices and the budget', 'Fixes pipes and orders parts'][i - 1]); mainLog(p);
  let o = await office(p, t);
  await o.post({ a: 'next' }); let v = (await o.post({ a: 'yes' })).view;
  assert.equal(v.sentence, 'I found 2 agents besides your main assistant.'); assert.equal(v.agents[0].room, 'money');
  v = (await o.post({ a: 'move', agent: 'helper-1', room: 'planning' })).view; assert.equal(v.agents[0].room, 'planning');
  assert.equal((await o.post({ a: 'move', agent: 'helper-1', room: 'cellar' })).code, 400);
  assert.equal((await o.post({ a: 'move', agent: 'nobody', room: 'money' })).code, 400);
  o.srv.close(); o.srv.closeAllConnections(); o = await office(p, t);
  assert.equal((await o.view()).step, 'work');
  session(p); assert.deepEqual((await o.view()).running, []);
  run(p, 'helper-1', { id: 'now' }); assert.equal((await o.view()).running.length, 1);
  await o.post({ a: 'open' });
  const dir = path.join(p.project, '.office');
  assert.equal(saved(dir, 'helper-1').cloth, 'waistcoat'); assert.equal(saved(dir, 'helper-2').cloth, 'dungarees');
  assert.equal((await ask(o.port, '/')).headers.location, '/welcome');
  await o.post({ a: 'done' });
  assert.equal((await ask(o.port, '/')).code, 200);
  await o.post({ a: 'again' }); assert.deepEqual(state(p.project), { step: 'hello', read: false });
  assert.equal((await ask(o.port, '/')).headers.location, '/welcome');
});

test('forty agents are said in two sentences; none is said kindly and can still be opened', async (t) => {
  const p = makeProject(40); mainLog(p);
  for (let i = 1; i <= 40; i++) {
    const from = path.join(p.project, `.claude/agents/helper-${i}.md`);
    put(path.join(p.home, `.claude/agents/helper-${i}.md`), fs.readFileSync(from, 'utf8')); fs.unlinkSync(from);
  }
  for (let i = 1; i <= 11; i++) past(p, `helper-${i}`, 1);
  const o = await office(p, t);
  const v = (await o.post({ a: 'yes' })).view;
  assert.match(v.sentence, /^I found 40 agents besides your main assistant\. 11 worked here in the last 30 days\. I'll seat \d+ and list the other \d+\.$/);
  const none = makeProject(0); mainLog(none);
  const n = await office(none, t), w = (await n.post({ a: 'yes' })).view;
  assert.deepEqual([w.sentence, w.agents.length], ['', 0]);
  await n.post({ a: 'open' }); await n.post({ a: 'done' });
  assert.equal(JSON.parse((await ask(n.port, '/state.json', { headers: n.page })).text).facts.seated, 0);
});

test('only one look or one room from the lists is taken from the answer', () => {
  assert.deepEqual(accept('{"room":"money"}'), { room: 'money' });
  assert.deepEqual(accept('{"look":{"cloth":"scarf","glasses":true}}'), { look: { cloth: 'scarf', glasses: true } });
  for (const bad of ['', 'sure!', '{}', 'null', '[]', '{"look":{}}', '{"room":"cellar"}', '{"room":"__proto__"}', '{"look":{"cloth":"<svg>"}}', '{"look":{"hat":"cap"}}', '{"look":{"glasses":"true"}}', '{"room":"money","run":"ls"}', '{"look":{"cloth":"scarf"},"room":"money"}']) assert.equal(accept(bad), null, bad);
  for (const [k, v] of Object.entries(fit('a', 'Sends emails'))) assert.ok(LISTS[k].includes(v), k);
});

test('a sentence reaches the waiting session, its answer is checked, and nobody listening is said', async (t) => {
  const p = makeProject(1); mainLog(p);
  const o = await office(p, t);
  await o.post({ a: 'yes' }); await o.post({ a: 'open' });
  let v = (await o.post({ a: 'say', agent: 'helper-1', words: 'a red scarf' })).view;
  assert.equal(v.listening, false); assert.match(v.note.text, /No Claude session is listening/);
  const waiting = o.wait(); await until(async () => (await o.view()).listening);
  await o.post({ a: 'say', agent: 'helper-1', words: '$(rm -rf /) a red scarf' });
  const got = await waiting;
  assert.equal(got.words, '$(rm -rf /) a red scarf'); assert.equal(got.kind, 'look'); assert.ok(got.parts.cloth.includes('scarf') && got.rooms.includes('money'));
  const before = saved(path.join(p.project, '.office'), 'helper-1');
  assert.equal((await o.answer(got.id + 1, '{"room":"money"}')).code, 409);
  await o.answer(got.id, '{"run":"ls"}');
  assert.match((await o.view()).note.text, /only change a look or a room/); assert.deepEqual(saved(path.join(p.project, '.office'), 'helper-1'), before);
  const next = o.wait(); await until(async () => (await o.view()).listening);
  await o.post({ a: 'claude', agent: 'helper-1' });
  await o.answer((await next).id, '{"look":{"cloth":"scarf"}}');
  v = await o.view(); assert.equal(v.note.keep, true); assert.equal(saved(path.join(p.project, '.office'), 'helper-1').cloth, 'scarf');
  await o.post({ a: 'takeback' }); assert.deepEqual(saved(path.join(p.project, '.office'), 'helper-1'), before);
  const last = o.wait(); await until(async () => (await o.view()).listening);
  await o.post({ a: 'done' }); assert.deepEqual(await last, { done: true });
});

test('the page cannot use the session\'s door, nor another site the page\'s', async (t) => {
  const p = makeProject(1); mainLog(p);
  const o = await office(p, t);
  const page = (await ask(o.port, '/welcome')).text + (await ask(o.port, '/welcome.js')).text;
  assert.ok(!page.includes(o.key) && !page.includes(talkKey(p.project)) && !page.includes('helper-1'));
  for (const headers of [{}, o.page, { 'x-talk-key': o.key }, { ...o.session, origin: o.own }, { ...o.session, 'sec-fetch-site': 'same-origin' }]) assert.equal((await ask(o.port, '/talk/wait', { headers })).code, 403, JSON.stringify(Object.keys(headers)));
  const send = (headers) => ask(o.port, '/welcome/do', { method: 'POST', headers, body: '{"a":"yes"}' });
  const good = { ...o.page, origin: o.own, 'content-type': 'application/json' };
  for (const bad of [{ ...good, origin: 'http://evil.example' }, { ...good, 'content-type': 'text/plain' }, { ...good, 'sec-fetch-site': 'cross-site' }, { ...good, 'x-office-key': 'no' }, { ...good, host: 'evil.example' }]) assert.equal((await send(bad)).code, 403);
  assert.equal(state(p.project).read, false);
});

test('the session\'s script waits, prints one line and posts what it reads from standard input', async (t) => {
  const p = makeProject(1); mainLog(p);
  const port = 47000 + (process.pid % 900);
  process.env.OFFICE_PORT = String(port);
  const srv = await serve({ project: p.project, home: p.home, port, welcome: true });
  t.after(() => { delete process.env.OFFICE_PORT; srv.close(); srv.closeAllConnections(); });
  const script = fileURLToPath(new URL('../skill/office/talk.mjs', import.meta.url));
  const cmd = (args, input, env = {}) => new Promise((ok) => { const c = spawn(process.execPath, [script, ...args], { env: { ...process.env, OFFICE_PORT: String(port), ...env } }); let out = ''; c.stdout.on('data', (d) => { out += d; }); c.on('close', (code) => ok({ out: out.trim(), code })); c.stdin.end(input || ''); });
  assert.equal((await cmd(['wait', p.project], '', { OFFICE_WAIT_MS: '300' })).out, '{"again":true}');
  assert.equal((await cmd(['say', p.project, '9'], '{}')).code, 1);
});

// Alfred is the only name of ours the office may hold. The others are kept as fingerprints, so this file holds none.
const OURS = new Set('46bfd24db0c82c9e f7f376a1fcd0d0e1 2cab1cd098150d44 037d390cd4ef796e 81b637d8fcd2c6da b8d8a9b672985b1d 8ec98ed17b2fba4b 9ce00b27299cbd84 70f368c31301d0dd 254ac4523be56a1a bb527b1ed178e754 c7f6d322bc205f26 b1e3c2ec1a80a8cc c5220b3c4266890f a5e9802f4621108b 09cf980b5ff304ac'.split(' '));
test('no name of ours but Alfred is in the pages or the code', async (t) => {
  const p = makeProject(1); mainLog(p);
  const o = await office(p, t);
  const texts = [['welcome', (await ask(o.port, '/welcome')).text]];
  const root = fileURLToPath(new URL('../', import.meta.url));
  for (const d of ['src', 'skill', 'bin', 'assets', 'examples', 'kit']) for (const e of fs.readdirSync(path.join(root, d), { recursive: true, withFileTypes: true })) if (e.isFile() && !e.name.endsWith('.woff2') && !e.name.startsWith('OFL')) texts.push([e.name, fs.readFileSync(path.join(e.parentPath, e.name), 'utf8')]);
  texts.push(['README.md', fs.readFileSync(path.join(root, 'README.md'), 'utf8')]);
  // our ready-made agents are shipped: their names, and only theirs, may stand where they are defined and told of
  const shipped = ['fran', 'margot', 'ash', 'vera', 'wren', 'bob', 'ivy', 'cora', 'nash'], there = { 'ours.mjs': shipped, 'README.md': shipped, 'welcome-script.js': ['nash'] };
  for (const [name, text] of texts) for (const w of new Set(text.toLowerCase().match(/[a-z]+/g))) assert.ok(there[name]?.includes(w) || !OURS.has(createHash('sha256').update(w).digest('hex').slice(0, 16)), `${name}: a name of ours`);
});

// In a real browser, when OFFICE_PLAYWRIGHT names a Playwright already on this computer.
const lib = process.env.OFFICE_PLAYWRIGHT;
test('keyboard alone, with less motion: from the first word to the open office', { skip: !lib }, async (t) => {
  const p = makeProject(2); mainLog(p);
  const o = await office(p, t);
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ reducedMotion: 'reduce', viewport: { width: 390, height: 844 } }), errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`${o.own}/#k=${o.key}`);
  const press = async (a) => { await page.locator(`#box [data-a="${a}"]`).focus(); await page.keyboard.press('Enter'); };
  const on = () => page.evaluate(() => document.activeElement.getAttribute('data-a'));
  await page.waitForSelector('#box [data-a="next"]'); await page.keyboard.press('Tab'); assert.equal(await on(), 'next'); await page.keyboard.press('Enter');
  await page.waitForSelector('#box [data-a="no"]'); await press('no');
  await page.waitForFunction(() => /read nothing/.test(document.querySelector('#speech').textContent));
  await press('back'); await page.waitForSelector('#box [data-a="files"]'); await press('files');
  await page.waitForFunction(() => /helper-1\.md/.test(document.querySelector('#box').textContent));
  await press('yes'); await page.waitForSelector('#box [data-a="skipwork"]'); await press('skipwork'); await page.waitForSelector('#box [data-a="skipsee"]'); await press('skipsee'); await page.waitForSelector('#box summary[data-fold="rooms"]');
  assert.equal(await on(), 'open');
  await page.locator('summary[data-fold="rooms"]').focus(); await page.keyboard.press('Enter');
  await page.locator('select[data-move="helper-1"]').focus(); await page.keyboard.press('p'); await page.keyboard.press('Tab');
  await page.waitForFunction(() => document.querySelector('select[data-move="helper-1"]')?.value === 'planning');
  await press('open'); await page.waitForSelector('#office svg');
  await page.locator('summary[data-fold="looks"]').focus(); await page.keyboard.press('Enter'); await page.waitForSelector('#words');
  await page.fill('#words', 'half a sentence'); await page.waitForTimeout(1500);
  assert.equal(await page.inputValue('#words'), 'half a sentence');
  await page.keyboard.press('Enter'); await page.waitForFunction(() => /No Claude session is listening/.test(document.querySelector('.note')?.textContent));
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('#ptr')).transitionDuration), '0s');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= 390), 'wider than the phone');
  assert.ok(await page.locator('#ptr').isVisible(), 'the drawn pointer');
  await press('done'); await page.waitForSelector('#floor svg');
  assert.deepEqual(errors, []);
});

test('an agent keeps the same figure from the moment they are shown: before and after the office is opened', async (t) => {
  const p = makeProject(3); mainLog(p); run(p, 'helper-1'); run(p, 'helper-2');
  const o = await office(p, t);
  for (const b of [{ a: 'next' }, { a: 'yes' }, { a: 'work', work: '' }, { a: 'see', cards: [] }]) await o.post(b);
  // the colours each agent is drawn with, in the order they are drawn
  const figures = (view) => Object.fromEntries([...view.floor.svg.matchAll(/data-agent-id="([^"]+)"([\s\S]*?)(?=data-agent-id=|$)/g)]
    .filter(([, id]) => !id.endsWith(':main')).map(([, id, body]) => [id, (body.match(/fill="#[0-9A-Fa-f]{6}"/g) || []).slice(0, 12).join(' ')]));
  const team = await o.view(); assert.equal(team.step, 'team');
  const before = figures(team);
  assert.ok(Object.keys(before).length >= 2);
  await o.post({ a: 'open' });
  assert.deepEqual(figures(await o.view()), before);
});

test('the ground behind the card before the yes is the same whatever the project holds', async (t) => {
  const seen = [];
  for (const n of [0, 5]) {
    const p = makeProject(n); mainLog(p);
    const o = await office(p, t);
    await o.post({ a: 'next' });
    seen.push((await o.view()).ground.svg);
  }
  assert.equal(seen[0], seen[1]);
});
