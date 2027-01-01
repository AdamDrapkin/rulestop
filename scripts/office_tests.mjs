#!/usr/bin/env node
// The office tests in one command: each file of office/test is a part of its own, several side by side.
//   node scripts/office_tests.mjs [--jobs N] [--timeout SECONDS] [--dir FOLDER] [FILE ...]
// Each part has its own temporary folder, port and time limit. The folders stay, for looking into.
// This file is also the reporter that each part's `node --test` writes its results with.
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export default async function* report(events) {
  for await (const { type, data } of events) {
    if (type !== 'test:pass' && type !== 'test:fail') continue;
    const error = data.details?.error;
    yield JSON.stringify({
      ok: type === 'test:pass', name: data.name, nesting: data.nesting, suite: data.details?.type === 'suite',
      skip: data.skip, todo: data.todo, kind: error?.failureType,
      why: error ? String(error.cause?.message ?? error.message).split('\n')[0].slice(0, 200) : undefined,
    }) + '\n';
  }
  yield '{"done":true}\n';
}

const me = fileURLToPath(import.meta.url), root = path.dirname(path.dirname(me));
const windows = process.platform === 'win32';
// these pick ports of their own from ranges that overlap, so no two of them run at the same time
const SHARE_PORTS = new Set(['agent', 'audit-planted-office', 'audit-port-relay', 'last', 'onboarding', 'opening']
  .map((n) => `${n}.test.mjs`));

function options(argv) {
  const o = { files: [], dir: path.join(root, 'office', 'test'), timeout: 300, jobs: 0 };
  for (let i = 0; i < argv.length; i++) {
    const [flag, joined] = argv[i].split(/=(.*)/s);
    if (!argv[i].startsWith('--')) { o.files.push(argv[i]); continue; }
    const value = joined ?? argv[++i];
    if (flag === '--dir' && value) o.dir = path.resolve(value);
    else if ((flag === '--jobs' || flag === '--timeout') && Number(value) > 0) o[flag.slice(2)] = Number(value);
    else throw new Error(`not understood: ${argv[i]} (use --jobs N, --timeout SECONDS, --dir FOLDER, file names)`);
  }
  // a part with a browser wants about 2 GB, one without about 1
  const each = (process.env.OFFICE_PLAYWRIGHT ? 2 : 1) * 2 ** 30;
  o.jobs ||= Math.max(1, Math.min(os.availableParallelism(), Math.floor(os.totalmem() / each)));
  return o;
}

// named files, or every test file; longest first where scripts/office_test_times.json ({"name": seconds}) says so
function queue({ files, dir }) {
  const all = files.length
    ? files.map((f) => [path.resolve(f), path.join(dir, f)].find((p) => fs.existsSync(p))
        ?? (() => { throw new Error(`no such test file: ${f}`); })())
    : fs.readdirSync(dir).filter((f) => f.endsWith('.test.mjs')).sort().map((f) => path.join(dir, f));
  if (!all.length) throw new Error(`no test files in ${dir}`);
  let times = {};
  try { times = JSON.parse(fs.readFileSync(path.join(root, 'scripts', 'office_test_times.json'), 'utf8')); } catch { /* none */ }
  const time = (f) => times[path.basename(f)] ?? 0;
  return [...new Set(all)].sort((a, b) => time(b) - time(a));
}

const free = (port) => new Promise((ok) => {
  const s = net.createServer();
  s.once('error', () => ok(false));
  s.listen(port, '127.0.0.1', () => s.close(() => ok(true)));
});

// a block of 20 ports (office/src/running.mjs tries OFFICE_PORT and the 19 after it), below the ranges the tests pick
let next = 20000 + (process.pid % 200) * 20;
async function ports() {
  for (let tries = 0; tries < 500; tries++) {
    const first = next;
    next = next + 20 >= 32000 ? 20000 : next + 20;
    let all = true;
    for (let p = first; all && p < first + 20; p++) all = await free(p);
    if (all) return first;
  }
  throw new Error('no free ports');
}

// the part and everything it started, browsers in process groups of their own included
function kill(pid) {
  if (windows) {
    try { execFileSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore' }); } catch { /* gone */ }
    return;
  }
  const under = new Map();
  try {
    for (const line of execFileSync('ps', ['-A', '-o', 'pid=,ppid='], { encoding: 'utf8' }).split('\n')) {
      const [child, parent] = line.trim().split(/\s+/).map(Number);
      if (child) under.set(parent, [...(under.get(parent) ?? []), child]);
    }
  } catch { /* no ps: the group below still goes */ }
  const tree = [pid];
  for (const p of tree) tree.push(...(under.get(p) ?? []));
  for (const p of tree) for (const target of [-p, p]) try { process.kill(target, 'SIGKILL'); } catch { /* gone */ }
}

const running = new Set();

async function part(file, folder, timeout) {
  fs.mkdirSync(folder);
  const results = path.join(folder, 'results.jsonl'), log = path.join(folder, 'output.log');
  const env = { ...process.env, TMPDIR: folder, TMP: folder, TEMP: folder, OFFICE_PORT: String(await ports()) };
  delete env.NODE_TEST_CONTEXT;
  const out = fs.openSync(log, 'w'), start = Date.now();
  let late = false;
  const code = await new Promise((done) => {
    const child = spawn(process.execPath, ['--test', `--test-reporter=${pathToFileURL(me).href}`,
      `--test-reporter-destination=${results}`, file], { cwd: root, env, stdio: ['ignore', out, out], detached: !windows });
    running.add(child.pid);
    const timer = setTimeout(() => { late = true; kill(child.pid); }, timeout * 1000);
    const end = (c) => {
      clearTimeout(timer);
      running.delete(child.pid);
      if (!windows) try { process.kill(-child.pid, 'SIGKILL'); } catch { /* nothing left over */ }
      done(c);
    };
    child.once('error', () => end(-1));
    child.once('exit', (c, signal) => end(signal ?? c));
  });
  fs.closeSync(out);
  return { file, code, late, log, results, seconds: (Date.now() - start) / 1000 };
}

function count(total, { file, code, late, log, results, seconds }, timeout) {
  const name = path.basename(file);
  let lines = [];
  try { lines = fs.readFileSync(results, 'utf8').split('\n'); } catch { /* none written */ }
  let seen = 0, done = false, failed = 0;
  const fail = (what, why) => { failed++; total.failures.push(`${name}: ${what}${why ? ` (${why})` : ''}`); };
  let needsBrowser;
  for (const line of lines) {
    let r;
    try { r = JSON.parse(line); } catch { continue; }
    if (r.done) { done = true; continue; }
    // node reports the file itself as a test when it fails to load or ends badly, or has no test in it
    if (r.nesting === 0 && path.resolve(root, r.name) === file) {
      if (!r.ok && !failed) { total.failed++; fail('the file itself failed', r.why); }
      continue;
    }
    const skipped = r.skip !== undefined && r.skip !== false, todo = r.todo !== undefined && r.todo !== false;
    if (r.suite && !skipped) {
      if (!r.ok && r.kind !== 'subtestsFailed') { total.failed++; fail(r.name, r.why); }
      continue;
    }
    seen++;
    if (skipped) {
      needsBrowser ??= !process.env.OFFICE_PLAYWRIGHT && fs.readFileSync(file, 'utf8').includes('OFFICE_PLAYWRIGHT');
      const why = typeof r.skip === 'string' && r.skip ? r.skip.replace(/\s+/g, ' ')
        : needsBrowser ? `no reason given, in ${name}, which needs OFFICE_PLAYWRIGHT, not set` : `no reason given, in ${name}`;
      total.skipped++;
      total.skips.set(why, (total.skips.get(why) ?? 0) + 1);
    } else if (todo) total.todo++;
    else if (r.ok) total.passed++;
    else {
      total.failed++;
      if (r.kind === 'cancelledByParent' || r.kind === 'testAborted') total.cancelled++;
      fail(r.name, r.why);
    }
  }
  // whatever the tests said, a part that did not end well is a failure
  const bad = late ? `ran over ${timeout} s and was killed` : !done || !seen && !failed ? `no results (ended with ${code})`
    : code !== 0 && !failed ? `ended with ${code}` : '';
  if (bad) { total.failed++; fail(bad); }
  console.log(`${failed ? 'FAILED' : 'ok    '} ${name} (${seconds.toFixed(1)} s)${failed ? `, output: ${log}` : ''}`);
}

async function main() {
  const o = options(process.argv.slice(2)), files = queue(o);
  if (!process.env.OFFICE_PLAYWRIGHT) console.log('OFFICE_PLAYWRIGHT is not set: the browser tests will be SKIPPED.');
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'ot-'));
  console.log(`${files.length} test files, ${o.jobs} side by side, ${o.timeout} s each at most; folders in ${base}`);
  for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(signal, () => { running.forEach(kill); process.exit(130); });
  const total = { passed: 0, failed: 0, skipped: 0, todo: 0, cancelled: 0, failures: [], skips: new Map() };
  const waiting = files.map((file, i) => ({ file, i })), busy = new Set();
  let shared = false, wake = () => {};
  while (waiting.length || busy.size) {
    const at = busy.size < o.jobs ? waiting.findIndex((w) => !(shared && SHARE_PORTS.has(path.basename(w.file)))) : -1;
    if (at < 0) { await new Promise((ok) => { wake = ok; }); continue; }
    const [{ file, i }] = waiting.splice(at, 1), alone = SHARE_PORTS.has(path.basename(file));
    if (alone) shared = true;
    const job = part(file, path.join(base, `p${i}`), o.timeout).then((r) => {
      count(total, r, o.timeout);
      busy.delete(job);
      if (alone) shared = false;
      wake();
    });
    busy.add(job);
  }
  if (total.failures.length) console.log(`\nFailed:\n  ${total.failures.join('\n  ')}`);
  const reasons = [...total.skips].sort((a, b) => b[1] - a[1]).map(([why, n]) => `${why}: ${n}`);
  if (reasons.length) console.log(`\nSkipped, by reason:\n  ${reasons.join('\n  ')}`);
  console.log(`\ntests ${total.passed + total.failed + total.skipped + total.todo}, passed ${total.passed}, `
    + `failed ${total.failed}, skipped ${total.skipped}${reasons.length ? ` (${reasons.join('; ')})` : ''}, `
    + `todo ${total.todo}, cancelled ${total.cancelled}`);
  process.exitCode = total.failed ? 1 : 0;
}

// run as a command, not when node loads this file as a reporter
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(me)) {
  main().catch((e) => { console.error(e.message); process.exitCode = 2; });
}
