// bin/demo.mjs says it reads and writes nothing of yours: after Ctrl+C the home folder is as empty as before.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { spawn } from 'node:child_process'; import { fileURLToPath } from 'node:url';

const demo = fileURLToPath(new URL('../bin/demo.mjs', import.meta.url));

test('the demo office leaves no file in the home folder', async () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'demo-home-'));
  const env = { ...process.env, HOME: home, USERPROFILE: home };
  delete env.RULESTOP_MEMORY; delete env.CLAUDE_CONFIG_DIR;
  const child = spawn(process.execPath, [demo], { env });
  try {
    await new Promise((ok, no) => { child.stdout.on('data', (d) => String(d).includes('made-up office') && ok()); child.on('exit', () => no(new Error('the demo ended early'))); });
    const gone = new Promise((ok) => child.on('exit', ok));
    child.kill('SIGINT'); await gone;
    assert.deepEqual(fs.readdirSync(home, { recursive: true }), []);
  } finally { child.kill('SIGKILL'); fs.rmSync(home, { recursive: true, force: true }); }
});
