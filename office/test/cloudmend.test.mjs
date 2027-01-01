// the faults found in the showing of cloud workers, each held here
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const bin = path.join(root, 'skill/office/cloud.mjs');
const MIN = 60e3;
function place(t) {
  const top = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'cloudmend-')));
  t.after(() => fs.rmSync(top, { recursive: true, force: true }));
  const project = path.join(top, 'work', 'p'), home = path.join(top, 'home');
  fs.mkdirSync(path.join(project, '.office'), { recursive: true }); fs.mkdirSync(home);
  return { project, home };
}
const file = (p) => path.join(p.project, '.office', 'cloud.jsonl');
const run = (p, event, said) => spawnSync(process.execPath, [bin, p.project, event], { input: JSON.stringify(said), encoding: 'utf8' });
const ok = (p, event, said) => { const r = run(p, event, said); assert.equal(r.status, 0, r.stdout + r.stderr); return r.stdout; };
const see = (p, later = 0) => snapshot({ ...p, now: Date.now() + later });
const card = (s, name) => s.cards[`p:@cloud:${name}`];
const hand = (p, ...lines) => fs.appendFileSync(file(p), lines.map((l) => JSON.stringify({ at: new Date().toISOString(), ...l }) + '\n').join(''));

test('nothing a browser loads reaches a module that reads the disk', () => {
  const entries = new Set();
  for (const dir of ['bin', 'src']) for (const f of fs.readdirSync(path.join(root, dir), { recursive: true })) {
    if (!/\.m?js$/.test(f)) continue;
    for (const m of fs.readFileSync(path.join(root, dir, f), 'utf8').matchAll(/(?:\bfrom|\bimport)\s*\(?\s*['"]\/(src\/[\w./-]+)['"]/g)) entries.add(path.join(root, m[1]));
  }
  assert.ok([...entries].some((e) => e.endsWith('towers.mjs')), 'the plans page is followed');
  const seen = new Set(), bad = [], todo = [...entries];
  while (todo.length) {
    const at = todo.pop(); if (seen.has(at)) continue; seen.add(at);
    for (const m of fs.readFileSync(at, 'utf8').matchAll(/^\s*(?:import|export)\b[^'";]*?\bfrom\s*['"]([^'"]+)['"]|^\s*import\s*['"]([^'"]+)['"]|\bimport\(\s*['"]([^'"]+)['"]/gm)) {
      const to = m[1] || m[2] || m[3];
      if (to.startsWith('.')) todo.push(path.resolve(path.dirname(at), to));
      else if (to.startsWith('/src/')) todo.push(path.join(root, to));
      else bad.push(`${path.relative(root, at)} loads ${to}`);
    }
  }
  assert.deepEqual(bad, []);
});

test('news does not bring an ended session back; start does', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: 'fix form' }); ok(p, 'end', { name: 'Nora' });
  for (const event of ['news', 'waiting', 'end']) {
    const r = run(p, event, { name: 'Nora' });
    assert.equal(r.status, 1); assert.match(r.stdout, /that session has ended; use start/);
  }
  hand(p, { event: 'news', name: 'Nora' });
  assert.match(card(see(p), 'Nora'), /Ended/);
  ok(p, 'start', { name: 'Nora', job: 'fix form' });
  assert.match(card(see(p), 'Nora'), /Working/);
});

test('the pages say when a cloud session shows and how to begin', () => {
  for (const f of ['README.md', '../README.md']) assert.match(fs.readFileSync(path.join(root, f), 'utf8'), /once the office skill has run in that chat and Claude writes/);
  assert.match(fs.readFileSync(path.join(root, 'README.md'), 'utf8'), /To begin, run `\/office` in the chat/);
});

const PRIVATE = ['jane@example.org', '192.168.1.20:4173', 'localhost:4173', 'fd00::1a', '3f2b8c1e-9a4d-4f6b-8c2a-1d9e7b5a3c10', '01ARZ3NDEKTSV4RRFFQ69G5FAV',
  `glpat-${'Ab1'.repeat(7)}`, `npm_${'aB3x'.repeat(9)}`, 'ab12'.repeat(8), '~jane/x', '0113 496 0000', 'jane@build-box', `sk-ant-api03-${'a'.repeat(40)}\u200b`,
  'https://localhost/x', 'claude.ai/code/session_0123456789', 'ja\u00adne', 'ｊａｎｅ＠box'];

test('private-looking words are three dots, when written and when read', (t) => {
  for (const word of PRIVATE) {
    const p = place(t);
    ok(p, 'start', { name: 'Kim', job: `tidy ${word} today`, lead: word, room: word });
    hand(p, { event: 'start', name: `Lee ${word}`, job: `tidy ${word}`, lead: word, room: word });
    const written = fs.readFileSync(file(p), 'utf8').split('\n')[0], s = see(p);
    const shown = JSON.stringify([s.cards, s.floor, s.lists, s.facts.people]);
    const bit = word;
    assert.ok(!written.includes(bit), `written: ${word}`);
    assert.ok(!shown.includes(bit), `shown: ${word}`);
    assert.match(card(s, 'Kim'), /\.\.\./);
  }
});

test('ordinary words are left as they are', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: "build the booking form for 2 rooms, then Theo's page.", lead: 'your main assistant' });
  assert.match(fs.readFileSync(file(p), 'utf8'), /build the booking form for 2 rooms, then Theo's page\./);
});

test('a half written last line does not swallow the next one', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: 'fix form' });
  fs.appendFileSync(file(p), '{"event":"news');
  ok(p, 'end', { name: 'Nora' });
  assert.match(card(see(p), 'Nora'), /Ended/);
});

test('one that waits shows as waiting for the person, not as working', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: 'fix form' }); ok(p, 'waiting', { name: 'Nora' });
  const s = see(p, 45 * MIN);
  assert.match(card(s, 'Nora'), /Waiting for you/);
  assert.doesNotMatch(s.lists.running.map((r) => r.who).join(), /Nora/);
  assert.match(JSON.stringify(s), /Nora is waiting for you/);
  ok(p, 'news', { name: 'Nora' });
  assert.match(card(see(p), 'Nora'), /Working/);
});

test('two of one name are told apart, and ending one leaves the other', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: 'fix form' });
  assert.match(ok(p, 'start', { name: 'Nora', job: 'write page' }), /as Nora 2/);
  ok(p, 'end', { name: 'Nora 2' });
  const s = see(p);
  assert.match(card(s, 'Nora'), /Working/); assert.match(card(s, 'Nora 2'), /Ended/);
});

test('a file over 4 MB says so on the page', (t) => {
  const p = place(t);
  ok(p, 'start', { name: 'Nora', job: 'fix form' });
  fs.appendFileSync(file(p), `${'x'.repeat(4 << 20)}\n`);
  assert.match(JSON.stringify(see(p)), /file of cloud sessions is over 4 MB/);
  assert.match(run(p, 'news', { name: 'Nora' }).stdout, /over 4 MB/);
});

test('of more than a hundred the newest are shown', (t) => {
  const p = place(t);
  for (let i = 0; i < 105; i++) hand(p, { event: 'start', name: `W${i}`, job: 'tidy', at: new Date(Date.now() - (105 - i) * 1000).toISOString() });
  const s = see(p);
  assert.ok(card(s, 'W104')); assert.equal(card(s, 'W0'), undefined);
});

test('a link in place of the file is not read', (t) => {
  const p = place(t), other = path.join(p.home, 'other.jsonl');
  fs.writeFileSync(other, JSON.stringify({ event: 'start', name: 'Eve', job: 'tidy', at: new Date().toISOString() }) + '\n');
  fs.symlinkSync(other, file(p));
  assert.equal(card(see(p), 'Eve'), undefined);
});
