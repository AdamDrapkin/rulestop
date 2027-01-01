// The faults of the third check, each shown first.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot, MAIN } from '../src/model.mjs';
import { sentence } from '../src/sentences.mjs';
import { execFileSync } from 'node:child_process';
import { makeProject, run, mainLog, session, past, put, SECRET } from './make.mjs';

const user = (text) => ({ type: 'user', timestamp: new Date().toISOString(), message: { role: 'user', content: [{ type: 'text', text }] } });
const apiError = () => ({ type: 'assistant', isApiErrorMessage: true, timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'stop_sequence', content: [{ type: 'text', text: `API Error: 500 ${SECRET}` }] } });
const rec = (p, id) => path.join(p.records, 'sess1', 'subagents', `agent-${id}.jsonl`);
const add = (file, entry) => fs.appendFileSync(file, JSON.stringify(entry) + '\n');
const who = (s, key) => s.facts.people.find((x) => x.key === key);
const ENDS = [['[Request interrupted by user]', () => user('[Request interrupted by user]'), 'Stopped'],
  ['[Request interrupted by user for tool use]', () => user('[Request interrupted by user for tool use]'), 'Stopped'],
  ['an API error', apiError, 'Stopped by an error']];

for (const [name, entry, words] of ENDS) test(`a helper ending in ${name} was stopped: not working, not finished, and working again after a new entry`, () => {
  const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1', { title: 'Build the form' });
  add(rec(p, 'helper-1'), entry());
  let s = snapshot(p);
  assert.equal(who(s, 'helper-1').state, 'idle');
  assert.equal(s.lists.running.filter((r) => r.who === 'helper-1').length, 0);
  assert.equal(s.lists.done.length, 0);
  assert.ok(s.cards['p:helper-1'].includes(`<dt>Now</dt><dd>${words}</dd>`), s.cards['p:helper-1']);
  assert.ok(!/finished/i.test(s.cards['p:helper-1']));
  assert.ok(!JSON.stringify(s).includes(SECRET));
  // long after, it is still stopped, not "quiet" or "silent"
  const t = new Date(Date.now() - 25 * 60e3); fs.utimesSync(rec(p, 'helper-1'), t, t);
  s = snapshot(p);
  assert.equal(who(s, 'helper-1').state, 'idle'); assert.equal(s.lists.stuck.length, 0);
  add(rec(p, 'helper-1'), { type: 'assistant', message: { role: 'assistant', stop_reason: 'tool_use', content: [] } });
  assert.equal(who(snapshot(p), 'helper-1').state, 'working');
});

for (const [name, entry, words] of ENDS) test(`the person's own session ending in ${name} is not working`, () => {
  for (const open of [true, false]) {
    const p = makeProject(1); mainLog(p, { last: ['assistant', 'tool_use'] }); if (open) session(p);
    add(path.join(p.records, 'sess1.jsonl'), entry());
    let s = snapshot(p);
    assert.equal(who(s, MAIN).state, 'idle', `open ${open}`);
    assert.ok(s.cards['p:' + MAIN].includes(`<dt>Now</dt><dd>${words}</dd>`), s.cards['p:' + MAIN]);
    add(path.join(p.records, 'sess1.jsonl'), user('carry on'));
    assert.equal(who(snapshot(p), MAIN).state, 'working', `open ${open}`);
  }
});

test('an interrupted past job is no finished job in the count', () => {
  const p = makeProject(1); mainLog(p);
  for (let i = 0; i < 6; i++) { past(p, 'helper-1', i, { end: false, pauseMin: 40 }); add(path.join(p.records, 'old', 'subagents', `agent-helper-1-${i}.jsonl`), user('[Request interrupted by user]')); }
  assert.ok(!/helper-1/.test(snapshot(p).cards.limits));
});

test('a half-written note of a helper keeps the last good reading, and with none it cannot be told', () => {
  const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1', { title: 'Build the form' });
  const meta = rec(p, 'helper-1').replace(/jsonl$/, 'meta.json'), whole = fs.readFileSync(meta, 'utf8');
  assert.equal(who(snapshot(p), 'helper-1').state, 'working');
  fs.writeFileSync(meta, '{"agentType":"hel');
  let s = snapshot(p);
  assert.equal(who(s, 'helper-1').state, 'working'); assert.match(who(s, 'helper-1').job, /form/);
  // still half-written the next time it is looked at
  assert.equal(who(snapshot(p), 'helper-1').state, 'working');
  fs.writeFileSync(meta, whole); assert.equal(who(snapshot(p), 'helper-1').state, 'working');
  const q = makeProject(1); session(q); mainLog(q); run(q, 'helper-1');
  fs.writeFileSync(rec(q, 'helper-1').replace(/jsonl$/, 'meta.json'), '{"agentType":"hel');
  s = snapshot(q);
  assert.equal(who(s, 'helper-1').state, 'unknown');
  assert.match(s.said, /Can't tell/);
});

const SAID = [
  ['Build the form', 'The form is being built', 'Silent: build the form'],
  ['Check the sign-up page', 'The sign-up page is being checked', 'Silent: check the sign-up page'],
  ['Checker: sign-up page', 'The sign-up page is being checked', 'Silent: checker: sign-up page'],
  ['Design the menu', 'The menu is being designed', 'Silent: design the menu'],
  ['Review the invoices', 'The invoices are being reviewed', 'Silent: review the invoices'],
  ['Research the market', 'The market is being looked into', 'Silent: research the market'],
  ['Write the install guide', 'The install guide is being written', 'Silent: write the install guide'],
  ['Fix the login fault', 'The login fault is being fixed', 'Silent: fix the login fault'],
  ['API notes', 'API notes', 'Silent: API notes'],
];
for (const [title, running, stuck] of SAID) test(`what is said of "${title}", running and stuck`, () => {
  assert.equal(sentence(title), running);
  assert.equal(sentence(title, 'stuck'), stuck);
});

test('a person who has CODEX_HOME set can run the tests: they clear it for themselves', () => {
  const seen = execFileSync(process.execPath, ['--input-type=module', '-e', `await import(${JSON.stringify(new URL('./make.mjs', import.meta.url).href)}); process.stdout.write(String(process.env.CODEX_HOME));`], { env: { ...process.env, CODEX_HOME: '/made-up/codex' } });
  assert.equal(String(seen), 'undefined');
});
