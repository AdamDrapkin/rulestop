// Opening, when something is wrong or unusual: what is said is what happened, and a folder's name does not matter.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { makeProject, mainLog } from './make.mjs';

const PORT = 45000 + (process.pid % 500) * 2;
process.env.OFFICE_PORT = String(PORT);
const { start } = await import('../src/running.mjs');

test('a program that dies as it starts is said in its own words, not as a port that is taken', async (t) => {
  const p = makeProject(1), fault = path.join(p.root, 'fault.cjs'), before = process.env.NODE_OPTIONS;
  fs.writeFileSync(fault, "if (process.argv[1]?.endsWith('office.mjs')) throw new Error('made-up fault');\n");
  process.env.NODE_OPTIONS = `--require "${fault.replaceAll('\\', '/')}"`;
  t.after(() => { if (before === undefined) delete process.env.NODE_OPTIONS; else process.env.NODE_OPTIONS = before; });
  await assert.rejects(start(p.project), (e) => { assert.match(e.message, /It stopped as it was opening.*Error: made-up fault/); assert.doesNotMatch(e.message, /free|\n/); return true; });
  assert.deepEqual(fs.readdirSync(path.join(p.project, '.office')).sort(), ['.gitignore', 'key']);
});

test('the office opens from and for folders with a space and a non-English letter in their names', () => {
  const p = makeProject(1); mainLog(p);
  const here = path.join(p.root, 'Zoë’s büro', 'office'), project = path.join(p.root, 'my café, año 2');
  // not fs.cpSync: on Windows, Node 22 can write it to another name than a non-English one that was asked for
  const copy = (from, to) => {
    if (!fs.statSync(from).isDirectory()) return fs.copyFileSync(from, to);
    fs.mkdirSync(to, { recursive: true });
    for (const name of fs.readdirSync(from)) copy(path.join(from, name), path.join(to, name));
  };
  for (const d of ['src', 'bin', 'skill', 'assets', 'package.json']) { fs.mkdirSync(here, { recursive: true }); copy(fileURLToPath(new URL('../' + d, import.meta.url)), path.join(here, d)); }
  copy(p.project, project);
  // an opener that is not there: no browser is started
  const env = { ...process.env, HOME: p.home, USERPROFILE: p.home, CLAUDE_CONFIG_DIR: '', OFFICE_OPENER: path.join(p.root, 'none'), OFFICE_PORT: String(PORT + 30) };
  const cmd = (what) => spawnSync(process.execPath, [path.join(here, 'skill/office/office.mjs'), what, project], { encoding: 'utf8', timeout: 20000, env });
  try {
    const r = cmd('open');
    assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /#k=[0-9a-f]{48}/);
  } finally { const r = cmd('close'); assert.match(r.stdout, /closed|No office/, `exit ${r.status} ${r.error || ''} ${r.stderr}`); }
});

test('a program that is up and never answers is not said to be a port that is taken', async (t) => {
  const p = makeProject(1), fault = path.join(p.root, 'silent.cjs'), before = process.env.NODE_OPTIONS;
  fs.writeFileSync(fault, "if (process.argv[1]?.endsWith('office.mjs')) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 30000);\n");
  process.env.NODE_OPTIONS = `--require "${fault.replaceAll('\\', '/')}"`;
  t.after(() => { if (before === undefined) delete process.env.NODE_OPTIONS; else process.env.NODE_OPTIONS = before; });
  await assert.rejects(start(p.project), /started and did not answer/);
});
