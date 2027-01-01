import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs'; import http from 'node:http';
import { snapshot } from '../src/model.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { stoppedToday } from '../src/stopped.mjs';
import { makeProject, run, mainLog, session, asked, put, DOES, SECRET } from './make.mjs';
const nine = (i) => DOES[(i - 1) % DOES.length];
const panels = (s) => [...(s.slab + s.strip).matchAll(/<h2>(?:<span[^>]*><\/span>)?([^<]+)<\/h2>/g)].map((m) => m[1]);

test('no agents: the lead room, Alfred, the main session, and it says there are none', () => {
  const p = makeProject(0); mainLog(p);
  const s = snapshot(p);
  assert.deepEqual(s.facts.rooms.map((r) => r.id), ['lead']);
  assert.match(s.floor.svg, /class="alfred/); assert.match(s.slab, /No agent files/);
  assert.ok(!/undefined|NaN/.test(s.floor.svg + s.floor.tags + s.slab + s.strip));
});
for (const n of [1, 7, 40]) test(`${n} agents: everyone once, numbered in their room, nothing broken`, () => {
  const p = makeProject(n, nine); mainLog(p); session(p);
  for (let i = 1; i <= n; i++) run(p, `helper-${i}`); // at their desks: someone who does nothing leaves an empty chair
  change(p.project, { seatAll: true });
  const s = snapshot(p), seated = s.facts.rooms.flatMap((r) => r.members);
  assert.equal(seated.length, n + 1); assert.equal(new Set(seated).size, n + 1);
  assert.equal((s.floor.svg.match(/data-badge=/g) || []).length, n + 1);
  assert.ok(s.facts.rooms.length <= 9);
  assert.ok(!/undefined|NaN/.test(s.floor.svg + s.floor.tags + s.slab + s.strip));
  assert.ok(!JSON.stringify(s).includes(SECRET));
});
test('forty: those who worked here in the last 30 days are seated, the rest listed, and seat everyone works', () => {
  const p = makeProject(40, nine); fs.renameSync(path.join(p.project, '.claude'), path.join(p.home, '.claude')); mainLog(p); // the 30-day rule is for the home folder's
  for (let i = 1; i <= 11; i++) run(p, `helper-${i}`, { finished: true, ageSec: i * 2 * 86400, last: ['assistant', 'end_turn'] });
  run(p, 'helper-20', { finished: true, ageSec: 45 * 86400 });
  let s = snapshot(p);
  assert.equal(s.facts.seated, 11); assert.equal(s.facts.listed.length, 29); assert.ok(s.facts.listed.includes('helper-20'));
  assert.match(s.slab, /Seat everyone/);
  change(p.project, { seatAll: true }); s = snapshot(p);
  assert.equal(s.facts.seated, 40); assert.equal(s.facts.listed.length, 0);
});
test('panels: only what has a source; no example figures', () => {
  const none = snapshot(makeProject(2));
  assert.deepEqual(panels(none), ['No records yet']); assert.equal(none.strip, ''); assert.equal(none.said, 'Nothing waits for you.'); // nothing to read and nothing failed
  const p = makeProject(2); mainLog(p);
  const s = snapshot(p);
  assert.deepEqual(panels(s), ['Running now', 'Silent']); assert.ok(!/stopped by a rule/i.test(s.strip));
  assert.ok(!/Spend|Business|Emails|Needs you/.test(s.slab + s.strip));
});
test('running, stuck, done today and needs you come from the records', () => {
  const p = makeProject(3); session(p); asked(p);
  run(p, 'helper-1', { title: 'Checker: sign-up page' }); run(p, 'helper-2', { title: 'Build the form', ageSec: 1500 });
  run(p, 'helper-3', { finished: true, title: 'Write the docs', last: ['assistant', 'end_turn'] });
  const s = snapshot(p);
  assert.match(s.slab, /The sign-up page is being checked/); assert.match(s.slab, /Needs you/); assert.match(s.slab, /asked you a question/);
  assert.equal(s.lists.stuck.length, 1); assert.match(s.lists.stuck[0].tail, /^no word 25 min/); assert.equal(s.lists.done.length, 1); assert.equal(s.lists.done[0].who, 'helper-3');
  assert.match(s.floor.svg, /class="sign"/);
});
test('copies of one agent sit side by side; a helper with no file sits only while working', () => {
  const p = makeProject(1); mainLog(p);
  run(p, 'helper-1', { id: 'a', title: 'first job' }); run(p, 'helper-1', { id: 'b', title: 'second job' });
  run(p, 'general-purpose'); run(p, 'Explore', { finished: true, last: ['assistant', 'end_turn'] });
  const s = snapshot(p), keys = s.facts.people.map((x) => x.key);
  assert.equal(keys.filter((k) => k.startsWith('helper-1#')).length, 2); assert.ok(keys.includes('general-purpose')); assert.ok(!keys.includes('Explore'));
  assert.equal(s.lists.done[0].who, 'Explore');
});
test('the office name is the folder until changed, and a moved agent stays moved', () => {
  const p = makeProject(1);
  assert.equal(snapshot(p).name, 'proj');
  change(p.project, { name: 'Night shift', rooms: { 'helper-1': 'money' } });
  const s = snapshot(p); assert.equal(s.name, 'Night shift'); assert.ok(s.facts.rooms.some((r) => r.id === 'money'));
});
test('stopped today: from the rules log, the reason only', () => {
  const p = makeProject(0), d = new Date(), day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  assert.equal(stoppedToday(p.project, Date.now()), null);
  const e = { time: d.toISOString(), group: 'safety', result: 'block', check: 'safety/delete-outside', text: 'x', tried: 'rm ' + SECRET, why: 'it deletes outside the project folder (../old)' };
  put(path.join(p.project, '.rulestop/log', day + '.jsonl'), [e, e, { ...e, result: 'would-block', tried: 'y' }].map((x) => JSON.stringify(x)).join('\n') + '\nnot json\n');
  const got = stoppedToday(p.project, Date.now());
  assert.deepEqual(got.map((g) => g.what), ['It deletes outside the project folder']);
  assert.match(snapshot(p).strip, /action stopped by a rule today/); assert.ok(!JSON.stringify(snapshot(p)).includes(SECRET));
});
test('writes only in .office, and never through a link', () => {
  const p = makeProject(3); mainLog(p);
  const list = (d) => fs.readdirSync(d, { recursive: true }).filter((f) => !String(f).startsWith('.office')).sort();
  const before = [list(p.project), list(p.home)];
  snapshot(p); keyOf(p.project);
  assert.deepEqual([list(p.project), list(p.home)], before);
  const q = makeProject(1); fs.symlinkSync(q.home, path.join(q.project, '.office'));
  assert.throws(() => snapshot(q));
});
const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers }, (res) => { let t = ''; res.on('data', (d) => { t += d; }); res.on('end', () => ok({ code: res.statusCode, text: t, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
test('the server answers this computer, with the key, and changes only for its own page', async () => {
  const p = makeProject(1); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port, key = keyOf(p.project);
  try {
    assert.equal(srv.address().address, '127.0.0.1');
    for (const u of ['/state.json', '/?k=wrong']) assert.equal((await ask(port, u)).code, 403, u);
    const first = await ask(port, '/?k=' + key); assert.equal(first.code, 302);
    const mine = { 'x-office-key': key };
    for (const u of ['/', '/state.json', '/look.css', '/page.js']) assert.equal((await ask(port, u, { headers: mine })).code, 200, u);
    assert.equal((await ask(port, '/state.json', { headers: { ...mine, host: 'evil.example' } })).code, 403);
    for (const u of ['/welcome', '/town', '/../key']) assert.equal((await ask(port, u, { headers: mine })).code, 404, u);
    const post = (origin, body) => ask(port, '/look', { method: 'POST', headers: { ...mine, origin, 'content-type': 'application/json' }, body: JSON.stringify(body) });
    const own = `http://127.0.0.1:${port}`;
    assert.equal((await post('http://evil.example', { agent: 'helper-1', action: 'shuffle' })).code, 403);
    assert.equal((await post(own, { agent: 'nobody', action: 'shuffle' })).code, 400);
    assert.equal((await post(own, { agent: 'helper-1', action: 'shuffle' })).code, 200);
    assert.ok(fs.existsSync(path.join(p.project, '.office/looks.json')));
  } finally { srv.close(); }
});
test('ten changes in a made-up record, each in what the page fetches within 2 seconds', async (t) => {
  const p = makeProject(2); session(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port;
  try {
    const mine = { 'x-office-key': keyOf(p.project) };
    let slowest = 0;
    for (let i = 1; i <= 10; i++) {
      const title = `change number ${'abcdefghij'[i - 1]}`, from = Date.now();
      run(p, 'helper-1', { id: 'live', title });
      while (!(await ask(port, '/state.json', { headers: mine })).text.includes('Change number ' + 'abcdefghij'[i - 1])) { assert.ok(Date.now() - from < 2000, title); await new Promise((r) => setTimeout(r, 50)); }
      slowest = Math.max(slowest, Date.now() - from);
    }
    t.diagnostic(`slowest ${slowest} ms (server only)`);
  } finally { srv.close(); }
});
test('forbidden folder stays clean: nothing in the code reaches the internet', () => {
  // two addresses, each in one file and each off until the person turns it on: the weather service, and the radio button's page
  const may = { 'weather.mjs': 'https://api.weather.gov', 'sky.js': 'https://clau.de/radio' };
  for (const f of fs.readdirSync(new URL('../src/', import.meta.url), { recursive: true }).filter((f) => f.endsWith('js'))) {
    let text = fs.readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
    if (may[f]) text = text.replaceAll(`'${may[f]}'`, "''");
    assert.ok(!/https?:\/\/(?!127\.0\.0\.1|www\.w3\.org|' \+)[a-z]/i.test(text), f);
  }
});
