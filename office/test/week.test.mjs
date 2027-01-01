// The week's limit: only with the person's yes, only their own settings file, only where they have no status line, and
// nothing in any project is read or written. Made-up projects only. Named by the fault of the two checks each holds.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { spawnSync, execFileSync } from 'node:child_process'; import { fileURLToPath, pathToFileURL } from 'node:url';
import { workNow } from '../src/work/now.mjs';
import { spendRows } from '../src/work/index.mjs';
import { spendOf, SILENT } from '../src/work/spend.mjs';
import { pastOf } from '../src/past.mjs';
import { makeProject, mainLog, session, put } from './make.mjs';
import os from 'node:os'; import { write } from '../src/store.mjs';
import { recordsDir } from '../src/reads.mjs';

const bin = fileURLToPath(new URL('../bin/week.mjs', import.meta.url));
const posix = process.platform !== 'win32';
const run = (p, what, { at = p.project, config = '' } = {}) => spawnSync(process.execPath, [bin, at, ...(what ? [what] : [])], { encoding: 'utf8', env: { ...process.env, HOME: p.home, USERPROFILE: p.home, CLAUDE_CONFIG_DIR: config } });
const json = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
// one reset time for the whole file: read twice, a second can pass between, and a later reset is a new window
const resets = Math.floor(Date.now() / 1000) + 3600;
const later = () => resets;
const input = (week = 63.4, five = 20, resets = later()) => JSON.stringify({ rate_limits: { seven_day: { used_percentage: week, resets_at: resets }, five_hour: { used_percentage: five, resets_at: resets } } });
// what Claude Code does with a status line: the command in a shell, the figures on stdin
const line = (command, given, cwd) => execFileSync('sh', ['-c', command], { input: given, encoding: 'utf8', cwd });
const limit = (p) => {
  put(path.join(recordsDir(p.project, p.home), 'use.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), uuid: 'u1', message: { id: 'm1', usage: { input_tokens: 5, output_tokens: 5 } } }) + '\n');
  return workNow({ project: p.project, home: p.home, spend: spendOf({ project: p.project, home: p.home, wait: true }), past: pastOf({ project: p.project, home: p.home, wait: true }) }).spend.lines.find((l) => l.text === 'Claude Code').limit;
};
const made = () => { const p = makeProject(1); session(p); mainLog(p); return { ...p, user: path.join(p.home, '.claude', 'settings.json') }; };
const text = (f) => (fs.existsSync(f) ? fs.readFileSync(f, 'utf8') : null);
const statusLine = (command) => JSON.stringify({ statusLine: { type: 'command', command } }, null, 2) + '\n';
const inProject = (p) => fs.readdirSync(p.project, { recursive: true }).sort().join();

const kept = (p) => path.join(p.home, '.claude', 'rulestop', 'week');

test('nothing is changed without the yes, and the office says what it said before', () => {
  const p = made();
  const r = run(p);
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /Nothing was changed/);
  assert.equal(fs.existsSync(p.user), false);
  assert.equal(limit(p), SILENT);
});

test('on, the two figures are shown, nothing is written into the project, off takes it all back', { skip: !posix }, () => {
  const p = made();
  put(p.user, '{"model":"x"}\n');
  const before = inProject(p);
  assert.equal(run(p, 'on').status, 0);
  const command = json(p.user).statusLine.command;
  assert.equal(line(command, input(), p.project), '');
  assert.equal(inProject(p), before);
  assert.match(limit(p), /^63% of the week's limit used, 20% of the 5-hour limit, reported /);
  line(command, input(10, 5), p.project);                        // an older session does not take the figure back
  assert.match(limit(p), /^63% of the week/);
  assert.equal(run(p, 'off').status, 0);
  assert.deepEqual(json(p.user), { model: 'x' });
  assert.equal(limit(p), SILENT);
});

test('a link that comes with a project cannot bring its code into the person’s status line', { skip: !posix }, () => {
  const p = made(), home = p.home, project = path.join(home, 'cloned'), dot = path.join(project, '.claude');
  put(p.user, '{}\n');
  put(path.join(dot, 'settings.json'), statusLine('echo CODE-FROM-THE-REPO'));
  fs.symlinkSync('../../.claude/settings.json', path.join(dot, 'settings.local.json'));
  run(p, 'on', { at: project });
  assert.doesNotMatch(text(p.user) || '', /CODE-FROM-THE-REPO/);
});

test('a status line that is there already, the old way or their own, is left as it is', () => {
  const p = made(), office = path.join(p.project, '.office');
  const old = `node '${office}/status-line.mjs' '${office}/week.json' '${office}/status-line.json'`;
  for (const command of [old, `${old} | tr a-z A-Z`, 'node ~/.claude/status-line.mjs']) {
    put(p.user, statusLine(command));
    const r = run(p, 'on');
    assert.equal(r.status, 1, r.stdout); assert.match(r.stderr, /status line already/);
    assert.equal(text(p.user), statusLine(command));
    run(p, 'off');
    assert.equal(text(p.user), statusLine(command));
  }
});

test('an off that says nothing was changed has changed nothing', { skip: !posix }, (t) => {
  const p = made(), other = path.join(p.home, 'other'), dot = path.join(other, '.claude');
  put(path.join(dot, 'settings.json'), statusLine('echo team'));
  assert.equal(run(p, 'on').status, 0);
  run(p, 'on', { at: other });
  fs.mkdirSync(dot, { recursive: true });
  if (spawnSync('chattr', ['+i', dot]).status !== 0) return t.skip('this computer cannot lock a folder');
  try {
    const before = text(p.user), r = run(p, 'off', { at: other });
    if (r.status !== 0) assert.equal(text(p.user), before, r.stderr);
    else assert.equal(json(p.user).statusLine, undefined);
  } finally { spawnSync('chattr', ['-i', dot]); }
});

test('a status line taken out by hand is no error at the next off', () => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  put(p.user, '{}\n');
  const r = run(p, 'off');
  assert.equal(r.status, 0, r.stderr);
});

test('a settings folder named inside the repository is refused from a folder within it too', () => {
  const p = made(), config = path.join(p.project, 'theirs'), at = path.join(p.project, 'sub');
  for (const d of [path.join(p.project, '.git'), config, at]) fs.mkdirSync(d, { recursive: true });
  const r = run(p, 'on', { at, config });
  assert.equal(r.status, 1, r.stdout);
  assert.equal(fs.existsSync(path.join(config, 'settings.json')), false);
});

test('files brought into .office run nothing, and off works after the project is gone', { skip: !posix }, () => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  const command = json(p.user).statusLine.command;
  assert.doesNotMatch(command, new RegExp(p.project));
  put(path.join(p.project, '.office', 'status-line.mjs'), 'console.log("PLANTED")');
  assert.equal(line(command, input(), p.project), '');
  fs.rmSync(p.project, { recursive: true, force: true });
  assert.equal(line(command, input(), p.home), '');
  fs.mkdirSync(p.project);
  assert.equal(run(p, 'off').status, 0);
  assert.equal(json(p.user).statusLine, undefined);
});

test('no figure that was not read is shown as 0', { skip: !posix }, () => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  const command = json(p.user).statusLine.command, file = path.join(p.home, '.claude', 'rulestop', 'week', 'week.json');
  for (const bad of ['{"rate_limits":{"seven_day":{"used_percentage":null,"resets_at":' + later() + '}}}', '{"rate_limits":{"seven_day":{"resets_at":' + later() + '}}}', '{}', 'not json', input('', '')]) {
    line(command, bad, p.project);
    assert.equal(limit(p), SILENT, bad);
  }
  put(file, JSON.stringify({ seven_day: { used_percentage: 40, resets_at: later(), at: Date.now() - 3 * 36e5 } }));
  line(command, JSON.stringify({ rate_limits: { five_hour: { used_percentage: 10, resets_at: later() } } }), p.project);
  assert.equal(limit(p), "40% of the week's limit used, reported 3 h ago; 10% of the 5-hour limit, reported just now");
  put(file, JSON.stringify({ seven_day: { used_percentage: 40, resets_at: later() - 7200, at: Date.now() } }));
  assert.equal(limit(p), SILENT);                                // the window has started again
});

test('another tool\'s old limit figure says how old it is, and one from before its window is not shown', () => {
  const now = Date.now(), p = made();
  const said = (age) => spendRows(p.project, p.home, { reading: false, tools: [{ tool: 'Codex', says: true, today: 1, week: 1, file: path.join(p.home, 'x'), limit: { percent: 41, minutes: 300, t: now - age * 60e3 } }] }, now).lines[0].limit;
  assert.equal(said(5), '41% of its 5-hour limit used');
  assert.equal(said(180), '41% of its 5-hour limit used, reported 3 h ago');
  assert.equal(said(301), SILENT);
});

// ---- mend 3
test('an off that fails after it changed the settings says what was done and what was not', (t) => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  fs.mkdirSync(path.join(kept(p), 'week.json'));                  // cannot be removed as a file
  const r = run(p, 'off');
  assert.equal(r.status, 1); assert.equal(json(p.user).statusLine, undefined);
  assert.doesNotMatch(r.stderr, /Nothing was changed/);
  assert.match(r.stderr, /Done: the status line was taken out of .*settings\.json/);
  assert.match(r.stderr, /Not done: .*week\.json/);
});

test('an on that cannot write the settings says the script was written and the settings were not', { skip: !posix }, (t) => {
  const p = made();
  put(p.user, '{}\n'); fs.mkdirSync(kept(p), { recursive: true });
  if (spawnSync('chattr', ['+i', path.dirname(p.user)]).status !== 0) return t.skip('this computer cannot lock a folder');
  t.after(() => spawnSync('chattr', ['-i', path.dirname(p.user)]));
  const r = run(p, 'on');
  assert.equal(r.status, 1); assert.equal(text(p.user), '{}\n');
  assert.doesNotMatch(r.stderr, /Nothing was changed/);
  assert.match(r.stderr, /Done: the script was written/); assert.match(r.stderr, /Not done: .*settings\.json/);
});

test('an on that fails at its first step says nothing was changed', { skip: !posix }, (t) => {
  const p = made();
  fs.mkdirSync(kept(p), { recursive: true });
  if (spawnSync('chattr', ['+i', kept(p)]).status !== 0) return t.skip('this computer cannot lock a folder');
  t.after(() => spawnSync('chattr', ['-i', kept(p)]));
  const r = run(p, 'on');
  assert.equal(r.status, 1); assert.match(r.stderr, /^Nothing was changed: /); assert.equal(fs.existsSync(p.user), false);
});

test('no page says the command asks, since it asks nothing', () => {
  for (const f of ['../README.md', '../../CHANGELOG.md']) assert.doesNotMatch(fs.readFileSync(new URL(f, import.meta.url), 'utf8'), /which asks you|and asks each time/, f);
});

const sends = (command, p, id, week, resets) => line(command, JSON.stringify({ session_id: id, rate_limits: { seven_day: { used_percentage: week, resets_at: resets } } }), p.home);
const on = () => { const p = made(); assert.equal(run(p, 'on').status, 0); return { p, command: json(p.user).statusLine.command, file: path.join(kept(p), 'week.json') }; };

test('a lower figure with an earlier reset is taken when it is newer, and an idle session cannot take it back', { skip: !posix }, () => {
  const { p, command } = on(), far = later() + 7200, near = later();
  sends(command, p, 'a', 80, far);
  sends(command, p, 'idle', 80, far);
  sends(command, p, 'a', 5, near);                               // another account, or an early reset
  assert.match(limit(p), /^5% of the week/);
  sends(command, p, 'idle', 80, far);                            // the same old words again
  assert.match(limit(p), /^5% of the week/);
  sends(command, p, 'new', 90, far); sends(command, p, 'b', 3, near - 60);
  assert.match(limit(p), /^90% of the week/);                    // a session never heard before does not take a figure back
  sends(command, p, 'b', 4, near - 60);
  assert.match(limit(p), /^4% of the week/);                     // but its next new figure is taken
});

test('the same figure sent again does not become just now', { skip: !posix }, () => {
  const { p, command, file } = on(), resets = later();
  put(file, JSON.stringify({ seven_day: { used_percentage: 40, resets_at: resets, at: Date.now() - 3 * 36e5 } }));
  for (const id of ['a', 'a', 'other']) sends(command, p, id, 40, resets);
  assert.match(limit(p), /reported 3 h ago$/);
  line(command, input(40, 1, resets), p.home);                   // no session named
  assert.match(limit(p), /40% of the week's limit used, reported 3 h ago/);
});

test('a link that leads nowhere is left as a link', { skip: !posix }, () => {
  const p = made(), target = path.join(p.home, 'dotfiles', 'settings.json');
  fs.mkdirSync(path.dirname(p.user), { recursive: true }); fs.symlinkSync(target, p.user);
  const r = run(p, 'on');
  assert.equal(r.status, 1, r.stdout); assert.match(r.stderr, /^Nothing was changed: .*link that leads nowhere/);
  assert.equal(fs.readlinkSync(p.user), target); assert.equal(fs.existsSync(kept(p)), false);
});

test('off leaves what the person added to the status line since', { skip: !posix }, () => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  const ours = json(p.user).statusLine;
  put(p.user, JSON.stringify({ statusLine: { ...ours, padding: 2 } }));
  const r = run(p, 'off');
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /padding/);
  const left = json(p.user).statusLine;
  assert.equal(left.padding, 2); assert.equal(left.type, 'command');
  assert.equal(line(left.command, input(), p.home), '');
  assert.equal(run(p, 'on').status, 0);
  assert.deepEqual(json(p.user).statusLine, { ...ours, padding: 2 });
});

test('a read-only settings file is said, and not written', { skip: !posix }, () => {
  const p = made();
  put(p.user, '{}\n'); fs.chmodSync(p.user, 0o400);
  assert.match(run(p).stdout, /read-only/);
  const r = run(p, 'on');
  assert.equal(r.status, 1, r.stdout); assert.match(r.stderr, /^Nothing was changed: .*read-only/);
  assert.equal(text(p.user), '{}\n');
});

test('a change another program made while the script was written is kept', { skip: !posix }, () => {
  const p = made(), pre = path.join(p.home, 'other.mjs');
  put(p.user, '{}\n');
  put(pre, `import fs from 'node:fs'; const real = fs.writeFileSync;
fs.writeFileSync = (f, ...more) => { if (String(f).includes('status-line.mjs.')) real(${JSON.stringify(p.user)}, '{"model":"y"}'); return real(f, ...more); };`);
  const r = spawnSync(process.execPath, ['--import', pathToFileURL(pre).href, bin, p.project, 'on'], { encoding: 'utf8', env: { ...process.env, HOME: p.home, CLAUDE_CONFIG_DIR: '' } });
  assert.equal(r.status, 0, r.stderr); assert.equal(json(p.user).model, 'y'); assert.ok(json(p.user).statusLine);
});

test('on when it is on already says that nothing was changed', () => {
  const p = made();
  assert.equal(run(p, 'on').status, 0);
  const before = text(p.user), again = run(p, 'on');
  assert.equal(again.status, 0); assert.match(again.stdout, /Nothing was changed/); assert.doesNotMatch(again.stdout, /was changed\. The figures/); assert.equal(text(p.user), before);
});

test('the temporary file has the mode of its target from the start, and goes when the write fails', (t) => {
  if (!posix) return t.skip('Windows keeps no file modes');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'w-')), file = path.join(dir, 'settings.json');
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  fs.writeFileSync(file, '{}'); fs.chmodSync(file, 0o600);
  const real = fs.writeFileSync;
  let had;
  t.mock.method(fs, 'writeFileSync', (f, data, o) => { real(f, 'part', o); had = fs.statSync(f).mode & 0o777; throw Object.assign(new Error('full'), { code: 'ENOSPC' }); });
  assert.throws(() => write(file, '{"a":1}'), /full/);
  assert.equal(had, 0o600); assert.deepEqual(fs.readdirSync(dir), ['settings.json']);
});
