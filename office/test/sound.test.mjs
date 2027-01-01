import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs'; import http from 'node:http'; import vm from 'node:vm';
import { serve, keyOf } from '../src/server.mjs';
import { page } from '../src/page.mjs';
import { sounds, MOST_VOICE } from '../src/sound.mjs';
import { makeProject, run, mainLog, session, asked, put } from './make.mjs';

const get = (port, url, key) => new Promise((ok, no) => {
  http.get({ host: '127.0.0.1', port, path: url, headers: key ? { 'x-office-key': key } : {} }, (r) => { const b = []; r.on('data', (d) => b.push(d)); r.on('end', () => ok({ code: r.statusCode, body: Buffer.concat(b).toString(), type: r.headers['content-type'] })); }).on('error', no);
});
async function office(p, fn) {
  const srv = await serve({ ...p, port: 0 });
  try { return await fn((u, k = keyOf(p.project)) => get(srv.address().port, u, k)); } finally { srv.closeAllConnections(); srv.close(); }
}
const lines = (p, j) => put(path.join(p.project, '.office/voices/lines.json'), typeof j === 'string' ? j : JSON.stringify(j));

test('without sound files the page is as it was', async () => {
  const p = makeProject(2); mainLog(p);
  await office(p, async (g) => {
    assert.equal((await g('/', '')).body, page);
    assert.equal((await g('/sound.json')).code, 404);
  });
});
test('with a file the page loads sound.js, and the list asks for the key', async () => {
  const p = makeProject(2); mainLog(p); session(p); asked(p);
  lines(p, { main: { needsYou: 'A question for you.' }, 'helper-1': { finished: { say: 'Done.', sound: 'done.wav' } } });
  put(path.join(p.project, '.office/voices/done.wav'), 'RIFF');
  put(path.join(p.project, '.office/music/quiet.mp3'), 'ID3');
  run(p, 'helper-1', { finished: true, last: ['assistant', 'end_turn'] }); run(p, 'helper-2');
  await office(p, async (g) => {
    assert.match((await g('/', '')).body, /page\.js"><\/script><script src="\/sound\.js"/);
    assert.equal((await g('/sound.json', '')).code, 403);
    const j = JSON.parse((await g('/sound.json')).body);
    assert.equal(j.voices, true); assert.equal(j.music, 'quiet.mp3'); assert.deepEqual(j.wrong, []);
    assert.deepEqual(j.events.map((e) => [e.id, e.say, e.sound]).sort(), [['done:agent-helper-1', 'Done.', 'done.wav'], ['needs:AskUserQuestion', 'A question for you.', '']]);
    assert.ok(j.working.includes('done:agent-helper-2'));
    const w = await g('/sound/voices/done.wav'); assert.equal(w.code, 200); assert.equal(w.type, 'audio/wav');
    assert.equal((await g('/sound/music/quiet.mp3')).code, 200);
    assert.equal((await g('/sound/music/quiet.mp3', '')).code, 403);
  });
});
test('a path, a link that leads outside, another kind, a too large file and a broken lines.json are left out and named', async () => {
  const p = makeProject(1); mainLog(p);
  const v = path.join(p.project, '.office/voices');
  put(path.join(p.root, 'outside.mp3'), 'ID3'); put(path.join(v, 'notes.txt'), 'x'); put(path.join(v, 'big.mp3'), Buffer.alloc(MOST_VOICE + 1));
  fs.symlinkSync(path.join(p.root, 'outside.mp3'), path.join(v, 'link.mp3'));
  lines(p, { 'helper-1': { finished: { say: 'a', sound: '../../outside.mp3' } }, a: { finished: { sound: 'link.mp3' } }, b: { finished: { sound: 'big.mp3' } }, c: { finished: { sound: 'notes.txt' } }, d: { finished: 7 } });
  const got = sounds(p.project);
  assert.equal(got.wrong.length, 5, got.wrong.join(' | '));
  assert.equal(got.lines.get('helper-1').finished.sound, ''); assert.equal(got.lines.get('helper-1').finished.say, 'a');
  await office(p, async (g) => {
    for (const u of ['/sound/voices/link.mp3', '/sound/voices/big.mp3', '/sound/voices/notes.txt', '/sound/voices/..%2F..%2F..%2Foutside.mp3', '/sound/voices/lines.json', '/sound/other/link.mp3']) assert.equal((await g(u)).code, 404, u);
  });
  lines(p, '{ not json');
  assert.equal(sounds(p.project).wrong.length, 1); assert.equal(sounds(p.project).lines.size, 0);
});
test('a voices folder that is a link to outside gives nothing', () => {
  const p = makeProject(1); const out = path.join(p.root, 'elsewhere'); put(path.join(out, 'a.mp3'), 'ID3'); put(path.join(out, 'lines.json'), '{"x":{"finished":"hi"}}');
  fs.mkdirSync(path.join(p.project, '.office')); fs.symlinkSync(out, path.join(p.project, '.office/voices'));
  const got = sounds(p.project);
  assert.equal(got.lines.size, 0); assert.equal(got.wrong.length, 1);
});

// The page's part, run against a stand-in for the browser and its voice.
function browser(answers, stored = {}) {
  const spoken = [], els = [], ticks = [], timers = [];
  const el = (tag) => ({ tag, children: [], attrs: {}, textContent: '', hidden: false, on: {}, style: {}, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(k, f) { this.on[k] = f; }, append(...c) { this.children.push(...c); }, insertBefore(c) { this.children.unshift(c); }, set className(v) { this.attrs.class = v; } });
  const places = { '#top .right': el('div'), main: el('main'), body: el('body') };
  const ctx = {
    spoken, els, places, timers,
    document: { querySelector: (s) => places[s] || null, createElement: (t) => { const e = el(t); els.push(e); return e; }, addEventListener() {}, body: places.body },
    sessionStorage: { getItem: (k) => stored[k] ?? null, setItem: (k, v) => { stored[k] = String(v); } },
    speechSynthesis: { getVoices: () => [], speak: (u) => spoken.push(u), cancel() {} },
    SpeechSynthesisUtterance: function (t) { this.text = t; },
    fetch: async () => { const a = answers[0]; return { ok: true, json: async () => a }; },
    setInterval: (f) => ticks.push(f), setTimeout: (f, ms) => timers.push({ f, ms }), clearTimeout(i) { if (timers[i - 1]) timers[i - 1].f = () => {}; }, encodeURIComponent,
  };
  ctx.window = ctx;
  ctx.officeFetch = ctx.fetch; // the key check of key.js, tried in attack3-page.test.mjs
  vm.runInNewContext(fs.readFileSync(new URL('../src/sound.js', import.meta.url), 'utf8'), ctx);
  ctx.tick = async () => { for (const f of ticks) f(); await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r)); };
  ctx.button = (w) => els.find((e) => e.tag === 'button' && e.textContent.startsWith(w));
  return ctx;
}
const ev = (id, say) => ({ id, say, sound: '' });
const state = (events, working = []) => ({ voices: true, music: '', wrong: [], events, working });
test('off at first; on, a new event is spoken once, one at a time, never an old one', async () => {
  const a = [state([ev('done:a', 'old')])], stored = {}, b = browser(a, stored);
  await b.tick();
  assert.equal(b.spoken.length, 0);
  b.button('Sound').on.click(); await b.tick();
  assert.equal(b.spoken.length, 0, 'what had happened before is not spoken');
  a[0] = state([ev('done:a', 'old'), ev('done:b', 'B is done'), ev('done:c', '<b>C</b>')]); await b.tick(); await b.tick();
  assert.deepEqual(b.spoken.map((u) => u.text), ['B is done'], 'never two at a time');
  b.spoken[0].onend(); assert.deepEqual(b.spoken.map((u) => u.text), ['B is done', '<b>C</b>']);
  b.spoken[1].onend(); await b.tick(); assert.equal(b.spoken.length, 2);
  a[0] = state([], ['done:b']); await b.tick(); a[0] = state([ev('done:b', 'B is done')]); await b.tick();
  assert.equal(b.spoken.length, 3, 'a new finish after working again is spoken');
  assert.equal(stored['office-sound'], '1');
});
test('a tab that had sound on keeps it, and says nothing about the past', async () => {
  const b = browser([state([ev('done:a', 'old')])], { 'office-sound': '1' });
  await b.tick(); await b.tick();
  assert.equal(b.spoken.length, 0); assert.equal(b.button('Sound').attrs['aria-pressed'], 'true');
});
test('a wrong file and a spoken line are two lines; the spoken one goes after a few seconds', async () => {
  const a = [{ ...state([]), wrong: ['gone.mp3 is not there.'] }], b = browser(a, { 'office-sound': '1' });
  await b.tick();
  a[0] = { ...a[0], events: [ev('done:b', 'B is done')] }; await b.tick();
  const note = b.els.find((e) => /soundnote/.test(e.attrs.class)), [wrong, said] = note.children;
  assert.equal(wrong.textContent, 'gone.mp3 is not there.'); assert.equal(said.textContent, 'Said: B is done');
  const t = b.timers.find((x) => x.ms >= 3000 && x.ms <= 10000); assert.ok(t, 'a timer of a few seconds'); t.f();
  assert.equal(said.hidden, true); assert.equal(wrong.hidden, false); assert.equal(note.hidden, false);
});
