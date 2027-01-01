// The made-up office goes through every state, and reads nothing from the person's home.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { put, temp } from './make.mjs';

test('node bin/demo.mjs shows every sign, reads nothing of the person\'s and leaves nothing behind', { timeout: 30e3 }, async (t) => {
  const home = temp('oo-mine-'), tmp = temp('oo-tmp-');
  put(path.join(home, '.claude/agents/mine.md'), '---\nname: my-own-agent\ndescription: Writes the docs\n---\n');
  const child = spawn(process.execPath, [fileURLToPath(new URL('../bin/demo.mjs', import.meta.url))], { env: { ...process.env, HOME: home, USERPROFILE: home, TMPDIR: tmp, TEMP: tmp, TMP: tmp, OFFICE_DEMO_STEP: '900' } });
  t.after(() => child.kill('SIGKILL'));
  const [, origin, key] = await new Promise((ok) => child.stdout.on('data', (d) => { const m = String(d).match(/(http:\/\/127\.0\.0\.1:\d+)\/#k=(\w+)/); if (m) ok(m); }));
  const seen = new Set();
  for (let i = 0; i < 80 && seen.size < 5; i++) {
    const s = await (await fetch(origin + '/state.json', { headers: { 'x-office-key': key } })).text();
    assert.ok(!s.includes('my-own-agent'));
    for (const m of s.matchAll(/tag sg sg-(\w+)/g)) seen.add(m[1]);
    await new Promise((r) => setTimeout(r, 150));
  }
  assert.deepEqual([...seen].sort(), ['done', 'error', 'need', 'silent', 'stopped']);
  // Windows cannot send Ctrl+C to another program (kill ends it at once), so the tidying up is not checked there
  if (process.platform === 'win32') return;
  const gone = new Promise((ok) => child.on('exit', ok));
  child.kill('SIGINT'); await gone;
  assert.deepEqual(fs.readdirSync(tmp), []);
});
