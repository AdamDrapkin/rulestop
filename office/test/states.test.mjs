// The one line each team keeps in STATE at the root of its branch, read from a throwaway repository.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { execFileSync } from 'node:child_process';
import { states } from '../src/work/states.mjs';

const NOW = Date.parse('2026-12-24T22:00:00Z');
const temp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'states-'));
function repo() {
  const dir = temp();
  const git = (args, input, env) => execFileSync('git', ['-C', dir, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args], { input, env: { ...process.env, ...env }, encoding: 'utf8' }).trim();
  git(['init', '-q']);
  // a commit whose only file is STATE, put straight on a ref: no checkout, no hooks
  const put = (ref, text, date = '2026-12-24T12:00:00Z', name = 'STATE') => {
    const blob = git(['hash-object', '-w', '--stdin'], text), tree = git(['mktree'], `100644 blob ${blob}\t${name}\n`);
    const id = git(['commit-tree', tree, '-m', 'x'], undefined, { GIT_COMMITTER_DATE: date });
    git(['update-ref', ref.startsWith('refs/') ? ref : `refs/heads/${ref}`, id]);
  };
  return { dir, git, put };
}
const read = (p, now = NOW) => states({ project: p.dir, now });
const of = (p, now) => Object.fromEntries(read(p, now).lines.map((l) => [l.branch, l]));

test('a good line, with each word and each way of writing the time', () => {
  const p = repo();
  p.put('a', 'WORKING | J-1 | 2026-12-24T21:57Z | on the lift\nsecond line is not read\n');
  p.put('b', 'TESTING | J-2 | 2026-12-24T22:30:15+01:00 | \r\n');
  p.put('c', 'BLOCKED |  | 21:57 | waiting');
  p.put('d', 'READY TO CLEAR | J-4 | 23:00 |');
  p.put('team/e', 'NO JOB | | 22:01 | a | b\n');
  assert.deepEqual(read(p).wrong, []);
  const got = of(p);
  assert.deepEqual(got.a, { branch: 'a', word: 'WORKING', job: 'J-1', at: Date.parse('2026-12-24T21:57Z'), note: 'on the lift' });
  assert.deepEqual([got.b.word, got.b.at, got.b.note], ['TESTING', Date.parse('2026-12-24T21:30:15Z'), '']);
  assert.deepEqual([got.c.job, got.c.at], ['', Date.parse('2026-12-24T21:57Z')]);
  assert.deepEqual([got.d.word, got.d.at], ['READY TO CLEAR', Date.parse('2026-12-23T23:00Z')]); // later than now: yesterday
  assert.deepEqual([got['team/e'].at, got['team/e'].note], [Date.parse('2026-12-24T22:01Z'), 'a | b']); // a minute ahead is allowed
});
test('anything else is ignored, silently', () => {
  const p = repo();
  const bad = ['', 'hello', 'working | J | 21:00 | x', 'DONE | J | 21:00 | x', ' WORKING | J | 21:00 | x', '\nWORKING | J | 21:00 | x',
    'WORKING|J|21:00|x', 'WORKING | J | 21:00', 'WORKING | J |  | x', 'WORKING | J | soon | x', 'WORKING | J | 24:00 | x', 'WORKING | J | 9:00 | x',
    'WORKING | J | 2026-12-24 | x', 'WORKING | J | 2026-12-24T21:00 | x', 'WORKING | J | 2026-02-30T21:00Z | x', 'WORKING | J | 2026-13-01T21:00Z | x',
    'WORKING | J | 2026-12-24T22:02Z | x', 'WORKING | J | 21:00 | ' + 'x'.repeat(1000)];
  bad.forEach((text, i) => p.put(`bad-${i}`, text));
  p.put('other-file', 'WORKING | J | 21:00 | x', undefined, 'NOTES');
  assert.deepEqual(read(p), { lines: [], wrong: [] });
});
test('kept short, control characters gone, and hostile words stay words', () => {
  const p = repo(), long = 'n'.repeat(70) + '/x';
  p.put('a', `WORKING | ${'j'.repeat(50)} | 21:00 | ${'w'.repeat(90)}`);
  p.put(long, 'WORKING | a\u001b[31m\tb\u202e | 21:00 | $(touch pwned) `id` <b>');
  const got = of(p), cut = got[long.slice(0, 60)];
  assert.deepEqual([got.a.job.length, got.a.note.length], [40, 80]);
  assert.deepEqual([cut.job, cut.note], ['a[31mb', '$(touch pwned) `id` <b>']);
  assert.equal(fs.existsSync(path.join(p.dir, 'pwned')), false);
});
test('a branch here and on a remote is one line, the newest time', () => {
  const p = repo();
  p.put('x', 'WORKING | old | 20:00 | here');
  p.put('refs/remotes/origin/x', 'TESTING | new | 21:00 | there');
  p.put('y', 'WORKING | new | 21:00 | here');
  p.put('refs/remotes/origin/y', 'TESTING | old | 20:00 | there');
  p.put('refs/remotes/origin/only', 'NO JOB | | 20:00 |');
  p.git(['symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/only']);
  assert.deepEqual(read(p).lines.map((l) => [l.branch, l.job]).sort(), [['only', ''], ['x', 'new'], ['y', 'new']]);
});
test('git is not asked again within a few seconds, then sees the change', () => {
  const p = repo();
  p.put('a', 'WORKING | 1 | 21:00 |');
  assert.equal(of(p).a.job, '1');
  p.put('a', 'WORKING | 2 | 21:00 |');
  assert.equal(of(p, NOW + 1000).a.job, '1');
  assert.equal(of(p, NOW + 5000).a.job, '2');
  assert.equal(of(p, NOW + 10000).a.job, '2');
});
test('at most 100 refs, newest commit first', () => {
  const p = repo();
  p.put('oldest', 'WORKING | | 21:00 |', '2026-01-01T00:00:00Z');
  p.put('n0', 'WORKING | | 21:00 |');
  const id = p.git(['rev-parse', 'n0']);
  p.git(['update-ref', '--stdin'], Array.from({ length: 99 }, (_, i) => `create refs/heads/n${i + 1} ${id}\n`).join(''));
  const got = of(p);
  assert.equal(Object.keys(got).length, 100);
  assert.equal(got.oldest, undefined);
});
test('no repository, no folder or no git: empty, never an error', () => {
  const none = { lines: [], wrong: [] };
  assert.deepEqual(read({ dir: temp() }), none);
  assert.deepEqual(read({ dir: path.join(temp(), 'gone') }), none);
  const p = repo(), was = process.env.PATH;
  p.put('a', 'WORKING | | 21:00 |');
  process.env.PATH = temp();
  try { assert.deepEqual(read(p), none); } finally { process.env.PATH = was; }
});
