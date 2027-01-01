// What a search hit carries: no key in any field, also not in its id, and it still names the line it came from.
// And the STATE lines of branches: keys cut short, and a git that hangs.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { collect } from '../src/search/collect.mjs';
import { states } from '../src/work/states.mjs';
import { makeProject, run, put, temp, mainLog } from './make.mjs';

test('no field of an entry carries a secret, the id included', () => {
  const p = makeProject(2); mainLog(p);
  run(p, 'agent-1', { title: 'password: Hunterxyzzy', finished: true });
  put(path.join(p.project, 'DECISIONS.md'), [
    '- 2026-12-01 The login is token=abcdqrst for now',
    '- 2026-12-02 The cache is at redis://:Vellum7pass@cache.example:6379',
    '- 2026-12-03 Notes are kept in /home/someperson/notes',
    '- 2026-12-04 Choose oak for the counter'].join('\n') + '\n');
  const all = collect({ project: p.project, home: p.home });
  const text = JSON.stringify(all);
  assert.ok(all.some((e) => e.id.startsWith('work:helper:')), 'the helper job is found');
  for (const s of ['Hunterxyzzy', 'abcdqrst', 'Vellum7pass', 'someperson']) assert.ok(!text.includes(s), s);
  // the ordinary line beside them: as written, and it still says where it is
  const oak = all.find((e) => e.title === 'Choose oak for the counter');
  assert.deepEqual([oak.id, oak.where], ['decision:DECISIONS.md:4', { view: 'decisions', ref: 'DECISIONS.md:4' }]);
});

function repo(dir = temp('a3-states-')) {
  const git = (args, input) => execFileSync('git', ['-C', dir, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args], { input, encoding: 'utf8' }).trim();
  git(['init', '-q']);
  const put = (branch, line) => {
    const blob = git(['hash-object', '-w', '--stdin'], line), tree = git(['mktree'], `100644 blob ${blob}\tSTATE\n`);
    git(['update-ref', `refs/heads/${branch}`, git(['commit-tree', tree, '-m', 'x'])]);
  };
  return { dir, put };
}
const NOW = Date.parse('2026-12-24T22:00:00Z');

test('a key that the length limit would cut in half is blanked first', () => {
  const p = repo(), key = 'ghp_A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6';
  p.put('a', `BLOCKED | ${'j'.repeat(25)} ${key} | 21:00 | ${'w'.repeat(60)} ${key}`);
  p.put(`${'b'.repeat(40)}/${key}`, 'BLOCKED | J | 21:00 | x');
  p.put('plain', 'BLOCKED | the password reset page | 21:00 | waiting on the design of the token list');
  const got = states({ project: p.dir, now: NOW }).lines;
  assert.ok(!JSON.stringify(got).includes('ghp_'), JSON.stringify(got));
  const plain = got.find((l) => l.branch === 'plain');
  assert.deepEqual([plain.job, plain.note], ['the password reset page', 'waiting on the design of the token list']);
});

test('a git that hangs is not waited for again at once', { timeout: 30000 }, () => {
  const bin = temp('a3-git-'), count = path.join(bin, 'count'), path0 = process.env.PATH;
  fs.writeFileSync(path.join(bin, 'git'), `#!/bin/sh\necho x >> '${count}'\nPATH='${path0}' exec sleep 20\n`, { mode: 0o755 });
  process.env.PATH = `${bin}:${path0}`;
  try {
    assert.deepEqual(states({ project: bin, now: NOW }).lines, []);
    assert.deepEqual(states({ project: bin, now: NOW + 10000 }).lines, []);
    assert.equal(fs.readFileSync(count, 'utf8'), 'x\n');
    // after a minute it is tried again
    states({ project: bin, now: NOW + 70000 });
    assert.equal(fs.readFileSync(count, 'utf8'), 'x\nx\n');
  } finally { process.env.PATH = path0; }
});
