// Made-up lines in the shape scripts/record.py writes, and made-up log lines in the shape lib.log writes. No real tool.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { snapshot } from '../src/model.mjs';
import { makeProject, run, mainLog, put, SECRET } from './make.mjs';

const file = (p) => path.join(p.project, '.rulestop/state/session-record.jsonl');
const line = (tool, { ago = 0, session = 's-' + tool, name = 'Bash', failed = false } = {}) =>
  JSON.stringify({ t: Math.floor(Date.now() / 1000) - ago, tool, session, name, what: { command: SECRET }, failed }) + '\n';
const rec = (p, ...lines) => put(file(p), lines.join(''));
const see = (p) => snapshot({ project: p.project, home: p.home });
const desks = (s) => s.facts.people.filter((x) => x.key.startsWith('@tool:'));
const names = (s) => desks(s).map((x) => s.cards[s.desks[x.key]].match(/<h3>(.*?)<\/h3>/)[1]).sort();
const clean = (s) => { const { built, clock, ...rest } = s; return JSON.stringify(rest).replace(/"at":\d+|data-built=\\"\d+\\"/g, ''); };

test('each of five tools gets a desk under its own name while it works; no command text', () => {
  const p = makeProject(0);
  rec(p, ...['cursor', 'antigravity', 'gemini', 'grok', 'copilot'].map((t) => line(t)));
  const s = see(p);
  assert.deepEqual(names(s), ['Antigravity', 'Copilot', 'Cursor', 'Gemini', 'Grok']);
  assert.ok(desks(s).every((x) => x.state === 'working'));
  assert.ok(!JSON.stringify(s).includes(SECRET));
});
test('silence is unknown, and after a long silence the desk is gone', () => {
  const p = makeProject(0);
  rec(p, line('grok', { ago: 4000 }), line('cursor', { ago: 600 }));
  const s = see(p);
  assert.deepEqual(names(s), ['Cursor']);
  assert.equal(desks(s)[0].state, 'unknown');
});
test('a tool in the record says nothing about Claude Code', () => {
  const p = makeProject(2); rec(p, line('cursor'));
  const s = see(p);
  assert.ok(s.facts.people.filter((x) => !x.key.startsWith('@tool:')).every((x) => x.state === 'unknown'));
});
test('a missing, broken, huge or unreadable record leaves the office as it was; only the end is read', () => {
  const p = makeProject(1); mainLog(p); run(p, 'helper-1');
  const before = clean(see(p));
  for (const body of ['', '{"t": 1, "tool":', 'null\n[]\n{"t":"x","tool":"cursor"}\n', 'x'.repeat(6 << 20)]) {
    put(file(p), body); assert.equal(clean(see(p)), before);
  }
  fs.rmSync(file(p)); fs.mkdirSync(file(p)); assert.equal(clean(see(p)), before);
  fs.rmSync(file(p), { recursive: true });
  rec(p, line('cursor'), 'y'.repeat(1 << 20) + '\n', line('grok'));
  assert.deepEqual(names(see(p)), ['Grok']);
});
test('one session, one desk: a session its own reader shows is not shown again from the record', () => {
  const p = makeProject(0); mainLog(p, { last: ['assistant', 'tool_use'] });
  rec(p, line('claude-code', { session: 'sess1' }), line('codex', { session: 'cx' }));
  assert.deepEqual(names(see(p)), ['Codex']); // Claude Code is read from its own records; Codex has none here
});
test('one session, one desk: a tool that also runs another tool\'s hook writes two lines for one session', () => {
  const p = makeProject(0);
  rec(p, line('grok', { session: 'g1', ago: 1 }), line('claude-code', { session: 'g1' }), line('codex', { session: 'g1' }));
  assert.deepEqual(names(see(p)), ['Grok']);
});
test('failed steps are counted where the record says so; the record tells of no end, so none is said', () => {
  const p = makeProject(0);
  rec(p, line('gemini', { failed: true }), line('gemini', { failed: 'result not given' }), line('gemini', { failed: true }), line('gemini'), line('copilot', { ago: 300 }));
  const s = see(p), card = (who) => s.cards[s.desks['@tool:' + who]];
  assert.match(card('gemini'), /Failed steps<\/dt><dd>2 lately</);
  assert.ok(!card('copilot').includes('Failed steps') && !/finished|refused/i.test(card('copilot')));
  assert.equal(s.lists.done.length, 0);
  assert.deepEqual(desks(s).map((x) => x.state).sort(), ['unknown', 'working']); // quiet after the set time
});
test('the one that cannot be told about is named, not only counted', () => {
  const p = makeProject(0); mainLog(p); rec(p, line('gemini'), line('copilot', { ago: 300 }));
  const s = see(p);
  assert.match(s.said, /Can't tell about Copilot right now\./);
});
const day = (ms) => { const d = new Date(ms), p = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
const said = (result, text, ago = 0) => { const t = Date.now() - ago * 1000; return { t, line: JSON.stringify({ time: new Date(t).toISOString().slice(0, 19) + 'Z', group: 'adapter', result, text }) + '\n' }; };
const log = (p, ...entries) => put(path.join(p.project, '.rulestop/log', day(Date.now()) + '.jsonl'), entries.map((e) => e.line).join(''));
const waiting = (s) => desks(s).filter((x) => s.cards[s.desks[x.key]].includes('<dt>Now</dt><dd>Needs you')).length;

test('a tool told to ask the person shows it is waiting, with who is asked', () => {
  const p = makeProject(0); rec(p, line('cursor', { ago: 30 }));
  log(p, said('asked', 'cursor | shell', 5));
  const s = see(p);
  assert.equal(waiting(s), 1); assert.equal(s.needs, 1);
  assert.equal(desks(s)[0].state, 'idle'); assert.ok(!/about Cursor|about 2/.test(s.said), 'one who waits for you is not one we cannot tell about');
  assert.match(s.slab, /Cursor was told to ask you\./); assert.match(s.slab, /Answer it in Cursor\./);
  assert.equal(s.lists.needs[0].card, 'p:@tool:cursor');
});
test('a first action that is a question has a desk too', () => {
  const p = makeProject(0); log(p, said('asked', 'grok | shell'));
  assert.equal(waiting(see(p)), 1);
});
test('nothing is made up: answered, moved on, too old, a file question Cursor cannot ask, or a broken log', () => {
  for (const [ago, lines] of [
    [0, [said('asked', 'cursor | shell', 20)]],                          // an action ran after it
    [60, [said('asked', 'cursor | shell', 30), said('allowed', 'cursor | file', 2)]],
    [1200, [said('asked', 'cursor | shell', 900)]],
    [60, [said('asked', 'cursor | file', 5)]],                           // there Cursor is refused, not asked
    [60, [{ line: 'null\n{"group":"adapter","result":"asked"\n' }]],
  ]) {
    const p = makeProject(0); rec(p, line('cursor', { ago })); log(p, ...lines);
    assert.equal(waiting(see(p)), 0, lines.map((l) => l.line).join(''));
  }
});
test('Codex cannot ask from a hook: the words say it names a line to run', () => {
  const p = makeProject(0); log(p, said('asked', 'codex | shell'));
  assert.match(see(p).slab, /Codex was refused until you run the line it names\./);
});
test('a tool name the office does not know gets a plain desk, cleaned and cut', () => {
  const p = makeProject(0);
  rec(p, line('openclaw'), line('hermes'), line('new tool'), line('<img src=x>\u0007#:' + 'z'.repeat(500)), line('  '), line('constructor'), line('claude-code'));
  const s = see(p);
  assert.deepEqual(names(s), ['Claude Code', 'Hermes', 'OpenClaw', 'constructor', 'img src=x' + 'z'.repeat(15), 'new tool']);
  assert.ok(desks(s).every((x) => !/[<>#\u0000-\u001f]/.test(x.key) && x.key.length < 80));
});
test('however many names are written, only so many desks are made', () => {
  const p = makeProject(0); rec(p, ...Array.from({ length: 200 }, (_, i) => line('t' + i)));
  assert.equal(desks(see(p)).length, 12);
});
