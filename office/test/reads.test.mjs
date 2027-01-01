// The promise: every file the office opens is covered by a sentence the person saw before the yes.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { READS, covered, promise } from '../src/reads.mjs';
import { snapshot } from '../src/model.mjs';
import { welcome } from '../src/onboarding.mjs';
import { makeProject, mainLog, run, put, session, past } from './make.mjs';

function everything() {
  const p = makeProject(2), head = (n) => `---\nname: ${n}\ndescription: Keeps the books\n---\n`, c = path.join(p.home, '.claude');
  mainLog(p); run(p, 'helper-1'); session(p); past(p, 'helper-2', 1);
  put(path.join(p.project, '.cursor/agents/cur.md'), head('cur'));
  put(path.join(p.home, '.codex/agents/cx.toml'), 'name = "cx"\ndescription = "Reads"\n');
  const plug = path.join(c, 'plugins/cache/m/tools');
  put(path.join(plug, 'agents/pl.md'), head('pl'));
  put(path.join(c, 'plugins/installed_plugins.json'), JSON.stringify({ plugins: { 'tools@m': [{ scope: 'user', installPath: plug }] } }));
  put(path.join(c, 'settings.json'), JSON.stringify({ enabledPlugins: { 'tools@m': true } }));
  put(path.join(p.project, '.claude/settings.local.json'), '{}');
  put(path.join(p.home, '.codex/sessions/2026/12/22/rollout-a.jsonl'), JSON.stringify({ type: 'session_meta', payload: { id: 'a', cwd: p.project, source: 'cli' } }) + '\n');
  put(path.join(p.project, '.rulestop/log/x.jsonl'), '');
  put(path.join(p.project, '.rulestop/state/session-record.jsonl'), '');
  put(path.join(p.project, 'tickets/01-sign.md'), 'Status: open\n'); put(path.join(p.project, 'DECISIONS.md'), '- 2026-12-01: x\n'); put(path.join(p.project, 'handovers/a.md'), '## Next step\nx\n');
  const decoys = [path.join(p.project, 'README.md'), path.join(p.project, 'tickets/photo.png'), path.join(p.project, 'docs/plan.md'), path.join(p.project, '.rulestop/enforcement.json'), path.join(p.project, 'private.txt'), path.join(p.project, 'src/code.js'), path.join(c, 'keys.json'), path.join(c, 'history.jsonl'), path.join(c, 'projects/-other/s.jsonl'), path.join(p.home, '.codex/keys.json')];
  for (const f of decoys) put(f, 'no');
  return { p, decoys };
}
// every way of opening a file or listing a folder under the made-up root
function watch(root) {
  const opened = new Set(), names = ['openSync', 'readFileSync', 'readdirSync', 'opendirSync', 'createReadStream'];
  const real = names.map((n) => [n, fs[n]]);
  for (const [name, fn] of real) fs[name] = function (f, flag, ...rest) { if (typeof f === 'string' && f.startsWith(root) && !/^[wa]/.test(String(flag))) opened.add(f); return fn.call(this, f, flag, ...rest); };
  return { opened, stop: () => real.forEach(([n, fn]) => { fs[n] = fn; }) };
}

test('every file opened is in the list the welcome shows, and nothing beside it is opened', () => {
  const { p, decoys } = everything(), w = watch(p.root);
  let v;
  try {
    v = snapshot({ project: p.project, home: p.home });
    welcome({ project: p.project, home: p.home, look: () => v, past: () => {} }).act({ a: 'files' });
  } finally { w.stop(); }
  assert.deepEqual([...w.opened].filter((f) => !covered(f, p.project, p.home)), []);
  for (const f of decoys) { assert.ok(!w.opened.has(f), 'opened ' + f); assert.equal(covered(f, p.project, p.home), null, f); }
  for (const r of READS) assert.ok([...w.opened].some((f) => covered(f, p.project, p.home) === r.id), 'the made-up project never touches ' + r.id);
  assert.ok(v.facts.found >= 5);
});

test('the card before the yes names every entry of the list, and "Show me the files first" the other files too', () => {
  const { p } = everything(), g = welcome({ project: p.project, home: p.home, look: () => null, past: () => {} });
  g.act({ a: 'next' });
  const card = g.view().promise;
  for (const r of READS) assert.ok(card.includes(r.card), r.id);
  assert.equal(card, promise());
  for (const word of ['Cursor', 'settings.local.json', 'can hold keys', 'installed plugins', 'open sessions', 'first line']) assert.ok(card.includes(word), word);
  const f = g.act({ a: 'files' }).files;
  assert.ok(f.shown.includes('this project, Cursor: cur.md'), f.shown.join());
  assert.ok(f.shown.includes('your home folder, Codex: cx.toml'));
  for (const word of ["Your project's notes: DECISIONS.md, handovers/a.md, tickets/01-sign.md"]) assert.ok(f.also.join('\n').includes(word), f.also.join('\n'));
  for (const word of ['installed_plugins.json', 'settings.local.json', 'Open sessions', "Codex's records", "Claude Code's records"]) assert.ok(f.also.join('\n').includes(word), word);
});

test('with no plugin installed the settings files stay closed', () => {
  const p = makeProject(1), f = path.join(p.home, '.claude/settings.json'); put(f, '{}');
  const w = watch(p.root); try { snapshot({ project: p.project, home: p.home }); } finally { w.stop(); }
  assert.ok(!w.opened.has(f));
});

test('the records card says that who a message went to is read', () => {
  assert.match(READS.find((r) => r.id === 'records').card, /who a message went to/);
});
