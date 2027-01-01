// A test process takes its own made-up folders with it when it ends, also after a failed test.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { makeProject } from './make.mjs';

test('the folders a test process made are gone when it ends, and only those', () => {
  const mine = makeProject(0).root; // this process's: the child must leave it
  const code = `import test from 'node:test'; import { makeProject, temp } from ${JSON.stringify(new URL('./make.mjs', import.meta.url).href)};
    test('fails', () => { console.log('MADE ' + JSON.stringify([makeProject(2).root, temp('oo-x-')])); throw new Error('on purpose'); });`;
  const env = { ...process.env }; delete env.NODE_TEST_CONTEXT;
  const r = spawnSync(process.execPath, ['--input-type=module', '-e', code], { env, encoding: 'utf8' });
  assert.equal(r.status, 1, r.stdout + r.stderr);
  const made = JSON.parse(r.stdout.match(/MADE (\[.*\])/)[1]);
  for (const d of made) assert.ok(!fs.existsSync(d), d);
  assert.ok(fs.existsSync(mine));
});
