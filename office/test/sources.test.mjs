// The office with agents from several places: who sits, what can be said about them, and the list of where they come from.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { snapshot } from '../src/model.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { change, settings } from '../src/store.mjs';
import { makeProject, run, mainLog, session, put, SECRET } from './make.mjs';

const NOW = Date.now();
const whole = (p) => JSON.stringify(snapshot({ ...p, now: NOW })).replace(/data-built=\\"\d+\\"/g, '');
const md = (name, description) => `---\nname: ${name}\ndescription: ${description}\n---\n${SECRET}\n`;
const at = (p, f, t) => put(path.join(p.project, f), t);
const codexRun = (p, role, body = 'task_started', ageSec = 0) => {
  const file = path.join(p.home, '.codex/sessions/2026/01/02', `rollout-${role}.jsonl`);
  const line = (type, payload) => JSON.stringify({ type, payload }) + '\n';
  put(file, line('session_meta', { id: role, cwd: p.project, source: { subagent: { thread_spawn: { agent_role: role } } } }) + line('event_msg', { type: body }));
  const t = new Date(Date.now() - ageSec * 1000); fs.utimesSync(file, t, t);
};
const mixed = () => {
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1'); run(p, 'helper-2', { finished: true, last: ['assistant', 'end_turn'] });
  at(p, '.codex/agents/r.toml', 'name = "reviewer"\ndescription = "Reviews code"\n');
  at(p, '.cursor/agents/h.md', md('helper-1', 'Writes the docs'));
  at(p, '.office/business.json', JSON.stringify({ others: [{ name: 'Night line', what: 'Answers calls', where: 'a phone provider' }] }));
  return p;
};
const who = (s) => Object.fromEntries(s.facts.people.map((x) => [x.key, x]));
const title = (s, key) => s.cards[s.desks[key]].match(/<h3>(.*?)<\/h3>/)[1];

test('no other tool has agents: the whole page state is as without them', () => {
  const p = makeProject(3); session(p); mainLog(p); run(p, 'helper-1');
  const before = whole(p);
  at(p, '.cursor/agents/notes.txt', 'x'); fs.mkdirSync(path.join(p.home, '.gemini/agents'), { recursive: true }); at(p, '.office/business.json', '{"others":[]}');
  assert.equal(whole(p), before);
  assert.ok(!/Where your agents come from|Claude Code\)|data-source/.test(before));
});
test('one name in two tools gives two people, each marked; Claude Code\'s records and rooms stay', () => {
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  const before = snapshot(p);
  at(p, '.cursor/agents/h.md', md('helper-1', 'Writes the docs'));
  const s = snapshot(p);
  assert.deepEqual([title(s, 'helper-1'), title(s, '@cursor:helper-1'), title(s, 'helper-2')], ['helper-1 (Claude Code)', 'helper-1 (Cursor)', 'helper-2']);
  for (const k of ['helper-1', 'helper-2', ':main']) assert.deepEqual(who(s)[k], who(before)[k]);
  assert.equal(who(s)['@cursor:helper-1'].state, 'unknown'); assert.equal(who(s)['@cursor:helper-1'].room, 'writing');
});
test('only Claude Code and Codex light a desk; the others say they cannot be told', () => {
  const p = mixed();
  let s = snapshot(p);
  assert.equal(who(s)['@codex:reviewer'].state, 'unknown'); // no Codex records yet
  codexRun(p, 'reviewer');
  s = snapshot(p);
  assert.equal(who(s)['@codex:reviewer'].state, 'working'); assert.ok(!who(s)['codex reviewer'], 'seated once');
  assert.equal(who(s)['@cursor:helper-1'].state, 'unknown'); assert.equal(who(s)['@others:Night line'].state, 'unknown');
  assert.equal(who(s)['helper-1'].state, 'working');
  const card = s.cards[s.desks['@others:Night line']];
  assert.match(card, /a phone provider/); assert.match(card, /cannot see it working/); assert.match(card, /Can&#?\w*;t tell|Can't tell/);
  assert.match(s.cards[s.desks['@cursor:helper-1']], /does not read Cursor/);
  assert.ok(!JSON.stringify(s).includes(SECRET));
  codexRun(p, 'reviewer', 'turn_aborted');
  assert.equal(who(snapshot(p))['@codex:reviewer'].state, 'idle');
});
test('the list: each source, how many, what is read, whether work is seen; a wrong file is named', () => {
  const p = mixed(); at(p, '.gemini/agents/bad.md', 'no header');
  const s = snapshot(p), list = s.cards.sources;
  assert.match(s.slab, /data-card="sources">Where your agents come from</);
  for (const [id, label, n] of [['claude', 'Claude Code', 2], ['codex', 'Codex', 1], ['cursor', 'Cursor', 1], ['gemini', 'Gemini command', 0], ['others', 'Added by you', 1]]) {
    assert.match(list, new RegExp(`data-src="${id}"><h4>${label}</h4><p>${n} found`), id);
  }
  assert.equal((list.match(/data-src="/g) || []).length, 5);
  assert.match(list, /<p class="also">Also looked for: GitHub Copilot, OpenCode\.<\/p>/); // none found, nothing wrong: one line
  assert.match(list, /this project: bad\.md: no header at the top/);
  assert.equal((list.match(/data-source="/g) || []).length, 4, 'a switch for each source with agents');
});
test('hiding a source takes its people and helpers off the floor, is kept, and comes back', async () => {
  const p = mixed(); codexRun(p, 'reviewer'); codexRun(p, 'explorer');
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), port = srv.address().port, own = `http://127.0.0.1:${port}`;
  const post = (body) => fetch(own + '/source', { method: 'POST', headers: { 'x-office-key': keyOf(p.project), origin: own, 'content-type': 'application/json' }, body: JSON.stringify(body) });
  try {
    assert.equal((await post({ source: 'nothing', hide: true })).status, 400);
    let s = await (await post({ source: 'codex', hide: true })).json();
    assert.deepEqual(settings(p.project).hidden, ['codex']);
    assert.ok(!s.facts.people.some((x) => /codex/.test(x.key))); assert.match(s.cards.sources, /data-source="codex" aria-pressed="true"/);
    await post({ source: 'claude', hide: true });
    s = await (await post({ source: 'codex', hide: false })).json();
    assert.deepEqual(s.facts.people.map((x) => x.key).sort(), [':main', '@codex:reviewer', '@cursor:helper-1', '@others:Night line', 'codex explorer']);
    assert.ok(!s.lists.done.some((d) => d.who === 'helper-2'));
  } finally { srv.close(); srv.closeAllConnections(); }
});
test('forty agents and forty others, with a most of 30 seats', () => {
  const p = makeProject(40); mainLog(p); run(p, 'helper-7');
  const others = Array.from({ length: 40 }, (_, i) => ({ name: 'line ' + i, what: 'Answers calls', where: 'a provider' }));
  at(p, '.office/business.json', JSON.stringify({ others }));
  let s = snapshot(p); assert.equal(s.facts.seated, 80); assert.equal(s.facts.found, 80); assert.ok(!/undefined|NaN/.test(s.floor.svg + s.slab));
  at(p, '.office/business.json', JSON.stringify({ others, seats: 30 }));
  s = snapshot(p); assert.equal(s.facts.seated, 30); assert.equal(s.facts.listed.length, 50); assert.ok(who(s)['helper-7']);
  change(p.project, { hidden: ['others', 'claude'] });
  assert.ok(!/No agent files/.test(snapshot(p).slab));
});
