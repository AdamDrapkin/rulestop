// cloud workers: the office knows of them only from what whoever started them wrote down
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { CSS } from '../src/cloud.mjs';
import { note } from '../src/cloudfile.mjs';

const bin = fileURLToPath(new URL('../skill/office/cloud.mjs', import.meta.url));
const T = new Date(2026, 11, 20, 14, 5).getTime(), MIN = 60e3;
function place(t) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'cloudfolk-')));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const project = path.join(root, 'work', 'p'), home = path.join(root, 'home');
  fs.mkdirSync(project, { recursive: true }); fs.mkdirSync(home);
  return { project, home };
}
const see = (at, p) => snapshot({ ...p, now: at });
const two = (p) => {
  note(p.project, 'start', { name: 'Nora', job: 'build the booking form', senior: true, lead: 'Pia' }, T);
  note(p.project, 'start', { name: 'Theo', job: 'write the help page' }, T);
};
const card = (s, name) => s.cards[`p:@cloud:${name}`];

test('a cloud session written down is a figure with a small cloud, and a senior wears a crown', (t) => {
  const p = place(t); two(p);
  const s = see(T + 5 * MIN, p);
  assert.equal(s.floor.svg.match(/class="cloudmark"/g)?.length, 2);
  assert.equal(s.floor.svg.match(/class="crown"/g)?.length, 1);
  assert.equal(s.floor.svg.match(/class="[^"]*\bincloud\b/g)?.length, 2);
  assert.match(card(s, 'Nora'), /Started 2:05 PM, last news 2:05 PM/);
  assert.match(card(s, 'Nora'), /Claude(’|&#39;|')s cloud only\. It draws on the same plan\./);
  assert.match(card(s, 'Nora'), /Pia/);
  assert.match(s.lists.running.map((r) => r.who).join(), /Nora/);
});

test('working only while the news is fresh, then "Can\'t tell", then gone', (t) => {
  const p = place(t); two(p);
  note(p.project, 'news', { name: 'Nora' }, T + 35 * MIN);
  const state = (at, name) => see(at, p).facts.people.find((m) => m.key === `@cloud:${name}`);
  assert.equal(state(T + 40 * MIN, 'Nora').state, 'working');
  assert.match(card(see(T + 40 * MIN, p), 'Nora'), /last news 2:40 PM/);
  assert.equal(state(T + 40 * MIN, 'Theo').state, 'unknown');
  assert.match(card(see(T + 40 * MIN, p), 'Theo'), /Can(’|&#39;|')t tell right now/);
  assert.doesNotMatch(see(T + 40 * MIN, p).lists.running.map((r) => r.who).join(), /Theo/);
  assert.equal(state(T + 5 * 3600e3, 'Theo'), undefined);
});

test('an ended session is not shown working, and leaves', (t) => {
  const p = place(t); two(p);
  note(p.project, 'end', { name: 'Theo' }, T + 2 * MIN);
  assert.match(card(see(T + 3 * MIN, p), 'Theo'), /Ended 2:07 PM/);
  assert.equal(card(see(T + 13 * MIN, p), 'Theo'), undefined);
});

test('nothing but the named fields is kept, and no address or key', (t) => {
  const p = place(t);
  for (const [i, job] of ['see https://claude.ai/code/x', 'claude.ai/code/session_0123456789', 'key sk-ant-api03-' + 'a'.repeat(40)].entries()) {
    note(p.project, 'start', { name: `Ann${i}`, job }, T);
    assert.doesNotMatch(fs.readFileSync(path.join(p.project, '.office', 'cloud.jsonl'), 'utf8'), /claude|sk-ant|session_/);
  }
  assert.throws(() => note(p.project, 'news', { name: 'Nobody' }, T), /No cloud session/);
  note(p.project, 'start', { name: 'Kim', job: 'tidy', url: 'https://x.example' }, T);
  assert.doesNotMatch(fs.readFileSync(path.join(p.project, '.office', 'cloud.jsonl'), 'utf8'), /x\.example/);
});

test('the command takes its words from standard input', (t) => {
  const p = place(t);
  execFileSync(process.execPath, [bin, p.project, 'start'], { input: '{"name":"Sam","job":"check the invoices"}' });
  assert.ok(card(see(Date.now(), p), 'Sam'));
  execFileSync(process.execPath, [bin, p.project, 'end'], { input: '{"name":"Sam"}' });
  assert.match(card(see(Date.now(), p), 'Sam'), /Ended/);
  assert.notEqual(spawnSync(process.execPath, [bin, p.project, 'start'], { input: 'no json' }).status, 0);
});

test('the cloud stands still for a person who asked for less motion', () => {
  assert.match(CSS, /prefers-reduced-motion[^{]*\{[^}]*\.cloudmark \.puff\{animation:none\}/);
});
