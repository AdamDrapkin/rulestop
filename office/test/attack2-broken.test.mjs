// Broken, huge and hostile records: none may stop the office, hold it up, or lead it out of the project.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { spawnSync, execFileSync } from 'node:child_process';
import { makeProject, put } from './make.mjs';

const src = (f) => new URL('../src/' + f, import.meta.url).href;
const posix = process.platform !== 'win32';
const fifo = (f) => { fs.mkdirSync(path.dirname(f), { recursive: true }); execFileSync('mkfifo', [f]); };
// in a program of its own, so that a hang or a throw fails the test and does not stop the run
function apart(code, ms = 8000) {
  const got = spawnSync(process.execPath, ['--input-type=module', '-e', `${code}`], { timeout: ms, encoding: 'utf8', maxBuffer: 1 << 24 });
  assert.equal(got.signal, null, 'it hung');
  assert.equal(got.status, 0, got.stderr.slice(0, 600));
  return JSON.parse(got.stdout || 'null');
}
const call = (mod, expr, ms) => apart(`import * as m from ${JSON.stringify(src(mod))}; process.stdout.write(JSON.stringify((${expr}) ?? null));`, ms);
const s = JSON.stringify;

test('a pipe or an endless device where the office\'s own file is expected does not hang it', { skip: !posix }, () => {
  const p = makeProject(0), o = path.join(p.project, '.office');
  fifo(path.join(o, 'settings.json')); fs.symlinkSync('/dev/zero', path.join(o, 'looks.json')); fifo(path.join(o, 'past.json'));
  assert.deepEqual(call('store.mjs', `[m.settings(${s(p.project)}), m.read(${s(path.join(o, 'looks.json'))})]`), [{}, {}]);
  assert.equal(call('past.mjs', `m.pastOf({ project: ${s(p.project)}, home: ${s(p.home)}, wait: true }).look().reading`), false);
});

test('a link in .office that leads out of the project is not followed, nothing of it is copied, and it is said', { skip: !posix }, () => {
  const p = makeProject(0), o = path.join(p.project, '.office'), away = path.join(p.root, 'away');
  put(away, 'PRIVATE-WORDS not json'); put(path.join(p.root, 'away.json'), '{"name":"Away"}'); fs.mkdirSync(o);
  fs.symlinkSync(away, path.join(o, 'looks.json')); fs.symlinkSync(path.join(p.root, 'away.json'), path.join(o, 'settings.json'));
  const got = spawnSync(process.execPath, ['--input-type=module', '-e', `import * as m from ${s(src('store.mjs'))}; process.stdout.write(JSON.stringify([m.settings(${s(p.project)}), m.read(${s(path.join(o, 'looks.json'))})]));`], { encoding: 'utf8' });
  assert.deepEqual(JSON.parse(got.stdout), [{}, {}]);
  assert.equal(fs.existsSync(path.join(o, 'looks.json.broken')), false);
  assert.match(got.stderr, /settings\.json.*leads out of this project/);
  // a link that stays inside the project is the person's own and is followed
  const q = makeProject(0); put(path.join(q.project, 'kept/settings.json'), '{"name":"Mine"}'); fs.mkdirSync(path.join(q.project, '.office'));
  fs.symlinkSync('../kept/settings.json', path.join(q.project, '.office/settings.json'));
  assert.equal(call('store.mjs', `m.officeName(${s(q.project)})`), 'Mine');
});

const EVIL = '{"toString":1,"valueOf":1}';
test('an object where words are expected leaves that entry out and nothing else', () => {
  const p = makeProject(0), o = path.join(p.project, '.office');
  put(path.join(o, 'settings.json'), `{"name":${EVIL}}`);
  put(path.join(o, 'business.json'), `{"agents":{"a":${EVIL}},"rooms":[{"name":"Shop"}]}`);
  put(path.join(o, 'records/a.json'), `{"name":"A","kind":"list","at":${EVIL},"entries":[]}`);
  put(path.join(o, 'voices/lines.json'), `{"main":{"needsYou":{"say":"hi","sound":${EVIL}}}}`);
  put(path.join(p.project, '.rulestop/budget.json'), `[{"id":${EVIL},"tokens":5,"for":${EVIL},"approved_by":${EVIL}}]`);
  assert.equal(call('store.mjs', `m.officeName(${s(p.project)})`), 'proj');
  assert.equal(call('business.mjs', `m.business(${s(p.project)}).wrong.length`), 1);
  assert.equal(call('records.mjs', `m.list(${s(p.project)}).parts.length`), 1);
  assert.equal(call('sound.mjs', `m.sounds(${s(p.project)}).lines.size`), 1);
  assert.equal(call('work/budget.mjs', `m.budget({ project: ${s(p.project)} }).lines.length`), 1);
  assert.equal(call('readers/claude-code.mjs', `m.cleanTitle(${EVIL})`), '');
});

test('one bad line in the record of actions or in the log does not lose the others', () => {
  const p = makeProject(0), now = Date.now(), t = Math.floor(now / 1000), d = new Date(now), two = (n) => String(n).padStart(2, '0');
  put(path.join(p.project, '.rulestop/state/session-record.jsonl'), `{"t":${t},"tool":"cursor","session":"s","name":${EVIL}}\n{"t":${t},"tool":"cursor","session":"s","name":"Edit"}\n`);
  put(path.join(p.project, `.rulestop/log/${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}.jsonl`), `{"result":"block","why":${EVIL}}\n{"result":"block","why":"Not that","tried":"x"}\n`);
  assert.equal(call('readers/record.mjs', `m.record.read({ project: ${s(p.project)}, now: ${now} }).runs.length`), 1);
  assert.equal(call('stopped.mjs', `m.stoppedToday(${s(p.project)}, ${now}).length`), 2);
});

test('long hostile lines in notes are read in a moment', () => {
  const p = makeProject(0), N = 200000;
  put(path.join(p.project, 'tickets/01-a.md'), `# ${'['.repeat(N)}\nStatus: ${'*'.repeat(N)}x\n## ${' '.repeat(N)}x\n## Goal\n${'[]('.repeat(N / 3)}\n`);
  put(path.join(p.project, 'PROGRESS.md'), `- 2026-01-02 ${'['.repeat(N)}\n`);
  assert.equal(call('work/tickets.mjs', `m.tickets({ project: ${s(p.project)} }).list.length`, 5000), 1);
  assert.equal(call('work/progress.mjs', `m.progress({ project: ${s(p.project)} }).lines.length`, 5000), 1);
  assert.equal(call('readers/claude-code.mjs', `m.cleanTitle('a'.repeat(200) + '.'.repeat(${N * 5}) + 'b').length`, 5000), 100);
});

test('a budget file with very many lines is read in a moment and says how many it left out', () => {
  const p = makeProject(0);
  put(path.join(p.project, '.rulestop/budget.json'), '[' + Array.from({ length: 20000 }, (_, i) => `{"id":"${i}","tokens":1}`).join(',\n') + ']');
  const got = call('work/budget.mjs', `m.budget({ project: ${s(p.project)} })`, 5000);
  assert.equal(got.lines.length, 1000); assert.match(got.wrong[0], /19000 more/);
});

test('a pipe among the tools\' records does not hang the office', { skip: !posix }, () => {
  const p = makeProject(0), sub = path.join(p.records, 'sess1/subagents');
  put(path.join(sub, 'agent-a.meta.json'), '{"agentType":"a"}'); fifo(path.join(sub, 'agent-a.jsonl'));
  fifo(path.join(sub, 'agent-b.meta.json')); fifo(path.join(p.home, '.claude/sessions/x.json'));
  assert.equal(call('readers/claude-code.mjs', `m.claudeCode.read({ project: ${s(p.project)}, home: ${s(p.home)}, now: Date.now() }).runs.length`), 1);
  assert.equal(call('limits.mjs', `m.times(${s(path.join(sub, 'agent-a.jsonl'))})`), null);
});

test('one very long line in a record does not hold up the count of what was used', () => {
  const p = makeProject(0), f = path.join(p.records, 'sess1.jsonl');
  put(f, 'x'.repeat(100 << 20) + '\n' + JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { id: 'm', usage: { output_tokens: 7 } } }) + '\n');
  assert.equal(call('work/spend.mjs', `m.spendOf({ project: ${s(p.project)}, home: ${s(p.home)}, wait: true }).look().tools[0].today`, 6000), 7);
});

test('settings of the wrong shape, however deep, do not stop the floor or the dashboard', () => {
  const deep = '['.repeat(100000) + ']'.repeat(100000);
  for (const bad of [`{"hidden":${deep}}`, `{"officeOpened":${EVIL},"phone":${EVIL},"hidden":[${EVIL},"codex"]}`, `{"sky":{"a":${deep}},"seatAll":${deep}}`]) {
    const p = makeProject(1); put(path.join(p.project, '.office/settings.json'), bad);
    assert.equal(apart(`import { snapshot } from ${s(src('model.mjs'))}; import { phoneOf } from ${s(src('phone.mjs'))}; snapshot({ project: ${s(p.project)}, home: ${s(p.home)} }); phoneOf(${s(p.project)}); process.stdout.write('1');`), 1);
  }
});
