// One test or more for each fault the check found, numbered as in its report.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { makeProject, put, run, mainLog, session, SECRET } from './make.mjs';
import { snapshot } from '../src/model.mjs';
import { serve, keyOf } from '../src/server.mjs';

const look = (p) => snapshot({ project: p.project, home: p.home });
const person = (d, key) => d.facts.people.find((x) => x.key === key);
const text = (html) => String(html).replace(/<p class="looks">.*/, '').replace(/<[^>]+>/g, ' ');
const read = (f) => fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let t = ''; res.on('data', (d) => { t += d; }); res.on('end', () => ok({ code: res.statusCode, text: t, headers: res.headers })); });
  r.on('error', no); r.end(body);
});
// a helper's record: a tool call, its result, the last words
function ran(p, agent, title, { error = false, kind } = {}) {
  run(p, agent, { title });
  const say = (type, content, stop = null, more = {}) => JSON.stringify({ type, ...more, message: { role: type, stop_reason: stop, content } });
  put(path.join(p.records, 'sess1/subagents', `agent-${agent}.jsonl`), [say('assistant', [{ type: 'tool_use', name: 'Bash', input: { command: SECRET } }], 'tool_use'),
    say('user', [{ type: 'tool_result', is_error: error, content: SECRET }], null, kind ? { toolDenialKind: kind } : {}), say('assistant', [{ type: 'text', text: SECRET }], 'end_turn')].join('\n') + '\n');
}

test('no file is written through a link', () => {
  for (const name of ['found.json', 'settings.json', 'key', 'looks.json', '.gitignore']) {
    const p = makeProject(1), victim = path.join(p.root, 'victim');
    fs.writeFileSync(victim, 'mine'); fs.mkdirSync(path.join(p.project, '.office')); fs.symlinkSync(victim, path.join(p.project, '.office', name));
    look(p); keyOf(p.project);
    assert.equal(fs.readFileSync(victim, 'utf8'), 'mine', name);
  }
});
test('a folder standing where a file goes does not stop the office', () => {
  const p = makeProject(1); fs.mkdirSync(path.join(p.project, '.office/found.json'), { recursive: true });
  assert.equal(look(p).facts.found, 1);
});

test('no address, header or body ends the program', async () => {
  const p = makeProject(1); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port, key = keyOf(p.project), wide = encodeURIComponent('é'.repeat(48));
  try {
    const own = `http://127.0.0.1:${port}`, post = { origin: own, 'content-type': 'application/json', 'x-office-key': key };
    assert.equal((await ask(port, '/?k=' + wide)).code, 403);
    assert.equal((await ask(port, '/state.json', { headers: { 'x-office-key': 'é'.repeat(48) } })).code, 403);
    for (const u of ['//', '/%', '/?k=%E0%A4%A', 'http://[', '*']) assert.ok((await ask(port, u)).code < 600, u);
    for (const body of ['null', '[]', '{', '"x"', '', 'x'.repeat(5000)]) await ask(port, '/look', { method: 'POST', headers: post, body }).catch(() => {});
    assert.equal((await ask(port, '/state.json', { headers: { 'x-office-key': key } })).code, 200);
  } finally { srv.close(); }
});

test('the key is not a cookie, leaves the address, and is asked for as a header', async () => {
  const p = makeProject(1); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port, key = keyOf(p.project);
  try {
    const first = await ask(port, '/?k=' + key), shell = await ask(port, '/');
    assert.equal(first.headers['set-cookie'], undefined); assert.equal(first.headers.location, '/#k=' + key);
    assert.equal(shell.headers['referrer-policy'], 'no-referrer'); assert.ok(!shell.text.includes(key) && !shell.text.includes('helper-1'));
    assert.equal((await ask(port, '/state.json')).code, 403);
    assert.equal((await ask(port, '/state.json', { headers: { cookie: `office${port}=${key}` } })).code, 403);
    assert.equal((await ask(port, '/state.json', { headers: { 'x-office-key': key } })).code, 200);
    assert.match(read('src/page-script.js'), /replaceState/); assert.match(read('bin/office.mjs'), /#k=/);
  } finally { srv.close(); }
});

test('an action that was refused is not told as simply finished', () => {
  const p = makeProject(2); ran(p, 'helper-1', 'Run git push origin main', { error: true, kind: 'permission-rule' }); ran(p, 'helper-2', 'Build the booking form');
  const d = look(p);
  assert.deepEqual(d.lists.done.map((x) => x.what).sort(), ['Build the booking form: finished', 'Run git push origin main: finished, one step was refused']);
  assert.ok(!/ready/.test(text(d.cards['p:helper-1']))); assert.ok(!d.slab.includes(SECRET) && !JSON.stringify(d).includes(SECRET));
});

test('an unfinished step that went silent is never ready', () => {
  const p = makeProject(1); run(p, 'helper-1', { title: 'Build the booking form', ageSec: 3600 });
  const d = look(p), card = text(d.cards['p:helper-1']);
  assert.equal(person(d, 'helper-1').state, 'unknown'); assert.match(card, /Can't tell right now/); assert.ok(!/ready|No live news/.test(card + d.slab), card);
  assert.equal(d.lists.done.length, 0);
});

test('Enter on a row opens the card and the same key press does not close it', () => {
  assert.match(read('src/page-script.js'), /e\.key==='Enter'[^\n]*preventDefault/);
});

test('the project\'s own agents are always seated; the 30-day rule is for the rest', () => {
  const p = makeProject(3); mainLog(p);
  for (let i = 1; i <= 14; i++) put(path.join(p.home, '.claude/agents', `home-${i}.md`), `---\nname: home-${i}\ndescription: Writes the docs\n---\n`);
  const d = look(p);
  assert.equal(d.facts.seated, 3); assert.equal(d.facts.listed.length, 14);
});

test('Alfred is drawn on the phone', () => {
  const p = makeProject(1); mainLog(p);
  assert.match(look(p).floor.css, /\[data-far\] #world \.alfred [^{]*\.ppl[^{]*\{display:inline\}/);
});

test('a title that makes no good sentence is shown as it is', () => {
  const p = makeProject(1); session(p); run(p, 'helper-1', { title: 'Check site prices against prices.csv' });
  assert.equal(person(look(p), 'helper-1').job, 'Check site prices against prices.csv');
});

test('the main session says its present step, or only Working', () => {
  const step = (tool) => { const p = makeProject(1); session(p); put(path.join(p.records, 'sess1.jsonl'), JSON.stringify({ type: 'assistant', message: { stop_reason: 'tool_use', content: [{ type: 'tool_use', name: tool, input: { a: SECRET } }] } }) + '\n'); return person(look(p), ':main').job; };
  assert.equal(step('Read'), 'Reading files'); assert.equal(step('Bash'), 'Running a command'); assert.equal(step('mcp__x__y'), 'Working');
  const p = makeProject(1); session(p); mainLog(p); assert.equal(person(look(p), ':main').job, 'Working');
});

test('two agents with one name both sit, told apart by where they come from', () => {
  const p = makeProject(0); put(p.project + '/.claude/agents/a.md', '---\nname: twin\ndescription: Writes the docs\n---\n'); put(p.home + '/.claude/agents/z.md', '---\nname: twin\ndescription: Audits security\n---\n');
  const d = look(p);
  assert.equal(d.facts.seated, 2); const whos = Object.values(d.cards).map((c) => c.match(/<h3>([^<]*)/)[1]).filter((w) => w.startsWith('twin'));
  assert.deepEqual(whos.sort(), ['twin (this project)', 'twin (your home folder)']);
});

test('look: a person who does nothing leaves the desk, the bottom strip is full width, no sun tint ours does not have', () => {
  const p = makeProject(2); session(p); run(p, 'helper-1', {}); ran(p, 'helper-2', 'Build the booking form');
  const d = look(p), st = (k) => d.floor.svg.match(new RegExp(`data-agent-id="${k}" data-state="(\\w+)"`))[1];
  assert.equal(st('helper-1'), 'working'); assert.equal(st('helper-2'), 'done');
  assert.ok(!/#strip\{[^}]*width:auto/.test(read('src/page.mjs'))); assert.ok(!read('src/page.mjs').includes('/light.js'));
});

test('words: the new ones are used and a wrong folder gives one plain sentence', () => {
  const src = read('src/model.mjs') + read('src/page-script.js') + read('README.md');
  assert.ok(!/No live news|Stuck or failed/.test(src));
  for (const [bin, args] of [['office', ['/no/such/folder']], ['set', ['/no/such/folder', 'name', 'x']], ['look', ['/no/such/folder', 'x', 'roll']]]) {
    const r = spawnSync(process.execPath, [fileURLToPath(new URL(`../bin/${bin}.mjs`, import.meta.url)), ...args], { encoding: 'utf8', timeout: 5000 });
    assert.equal(r.status, 1, bin); assert.equal(r.stderr.trim().split('\n').length, 1); assert.match(r.stderr, /There is no folder at/); assert.ok(!/ENOENT/.test(r.stderr), bin);
  }
  assert.match(read('README.md'), /cd ~\/rulestop\/office/);
});

test('keyboard: a room opens as the list of who is in it', () => {
  const p = makeProject(2); session(p); run(p, 'helper-1', {});
  assert.match(look(p).cards['r:lead'], /data-card="p::main" tabindex="0"/); assert.match(look(p).floor.svg, /data-plate="lead"/);
  assert.match(read('src/page-script.js'), /g\[data-plate\]/);
});
