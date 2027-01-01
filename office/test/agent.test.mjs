// Opening and closing the office for a project, as the skill does it. The browser is a stand-in that records the address.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { makeProject, mainLog } from './make.mjs';

const PORT = 46000 + (process.pid % 500) * 4;
const script = fileURLToPath(new URL('../skill/office/office.mjs', import.meta.url));
const files = (d) => fs.readdirSync(d, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.join(e.parentPath, e.name));
function stage() {
  const p = makeProject(1); mainLog(p);
  p.opened = path.join(p.root, 'opened'); p.opener = path.join(p.root, 'opener.sh');
  fs.writeFileSync(p.opener, `#!/bin/sh\necho "$1" >> "${p.opened}"\n`, { mode: 0o755 });
  return p;
}
const env = (p) => ({ ...process.env, HOME: p.home, CLAUDE_CONFIG_DIR: '', OFFICE_OPENER: p.opener, OFFICE_PORT: String(PORT) });
const cmd = (p, what, dir = p.project) => spawnSync(process.execPath, [script, what, dir], { encoding: 'utf8', timeout: 20000, env: env(p) });
const address = (r) => r.stdout.match(/http:\/\/127\.0\.0\.1:(\d+)\/#k=[0-9a-f]{48}/);
const up = (port) => new Promise((ok) => { http.get({ host: '127.0.0.1', port, path: '/', agent: false }, (r) => { r.resume(); ok(true); }).on('error', () => ok(false)); });

test('open starts one program for a project, gives the same address again, and close stops only that one', async () => {
  const a = stage(), b = stage();
  try {
    const first = cmd(a, 'open'), again = cmd(a, 'open'), other = cmd(b, 'open');
    assert.equal(first.status, 0, first.stderr); assert.ok(address(first), first.stdout);
    assert.equal(address(again)[0], address(first)[0]); assert.match(again.stdout, /already running/);
    assert.notEqual(address(other)[1], address(first)[1]);
    // Windows cannot start a shell script as a program, so what the opener got is checked on the Mac and Linux
    if (process.platform !== 'win32') assert.deepEqual(fs.readFileSync(a.opened, 'utf8').trim().split('\n'), [address(first)[0], address(first)[0]]);
    for (const f of files(a.project)) assert.ok(!/#k=|127\.0\.0\.1:\d/.test(fs.readFileSync(f, 'utf8')), f);
    const closed = cmd(a, 'close');
    assert.match(closed.stdout, /closed/); assert.equal(await up(+address(first)[1]), false); assert.equal(await up(+address(other)[1]), true);
    assert.match(cmd(a, 'close').stdout, /No office is running/);
  } finally { cmd(a, 'close'); cmd(b, 'close'); }
});
test('close on a project that never had an office writes nothing into it', () => {
  const p = stage(); const r = cmd(p, 'close');
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /No office is running/); assert.ok(!fs.existsSync(path.join(p.project, '.office')));
});
test('another program on the port is left alone and is never sent the key', async () => {
  const p = stage(), seen = [];
  const other = http.createServer((q, s) => { seen.push(JSON.stringify(q.headers) + q.url); s.end('{"proof":"nonsense"}'); });
  await new Promise((ok) => other.listen(PORT, '127.0.0.1', ok));
  const { spawn } = await import('node:child_process');
  const go = (what) => new Promise((ok) => { const c = spawn(process.execPath, [script, what, p.project], { env: env(p) }); let out = ''; c.stdout.on('data', (d) => { out += d; }); c.on('close', () => ok({ stdout: out })); });
  try {
    const r = await go('open'); assert.notEqual(address(r)?.[1], String(PORT)); assert.ok(address(r), r.stdout);
    await go('close');
    const key = fs.readFileSync(path.join(p.project, '.office/key'), 'utf8').trim();
    assert.ok(seen.length && !seen.join().includes(key));
  } finally { await go('close'); other.close(); }
});
test('the skill is named office, says the two sentences, and the address is not to be saved', () => {
  const s = fs.readFileSync(new URL('../skill/office/SKILL.md', import.meta.url), 'utf8');
  for (const w of [/^---\nname: office\n/, /open my agent office/i, /close my agent office/i, /office\.mjs" open/, /never write the address/i]) assert.match(s, w);
});
test('an opener that cannot be started at all does not stop the office from being given', async () => {
  const p = stage();
  // no #! line: the system refuses it at once, where a missing program is only reported later
  fs.writeFileSync(p.opener, 'not a program\n', { mode: 0o755 });
  try {
    const r = cmd(p, 'open');
    assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /did not open; use the address/); assert.ok(address(r), r.stdout);
  } finally { cmd(p, 'close'); }
});
