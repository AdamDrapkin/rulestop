// A port that is taken: when an office holds it, an older one too, it is named, so nobody reads the old one as the new.
import test from 'node:test'; import assert from 'node:assert/strict';
import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { execFile } from 'node:child_process'; import { fileURLToPath } from 'node:url';

const bin = fileURLToPath(new URL('../bin/office.mjs', import.meta.url));

async function started(t, headers, status = 200, body = 'here') {
  const holder = http.createServer((req, res) => { res.writeHead(status, headers); res.end(body); });
  await new Promise((r) => holder.listen(0, '127.0.0.1', r));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'office-port-'));
  t.after(() => { holder.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const port = holder.address().port;
  const { code, err } = await new Promise((r) => execFile(process.execPath, [bin, dir, String(port)],
    { env: { ...process.env, OFFICE_HOME: dir }, timeout: 30000 }, (e, out, err) => r({ code: e?.code, err })));
  assert.equal(code, 1);
  assert.match(err, new RegExp(`Port ${port} is taken`));
  return err;
}

test('a port held by an office names the office and says to close it', async (t) => {
  const err = await started(t, { 'x-office': '1' });
  assert.match(err, /office is already open there/);
  assert.match(err, /older/);
  assert.match(err, /did not start/);
  assert.match(err, /[Cc]lose it/);
});

test('a port held by something else is not called an office', async (t) => {
  assert.doesNotMatch(await started(t, {}), /office is already open/);
});

// the office of 0.1.0 sends no mark of its own: its page, or its step to the welcome page, is what tells
for (const [what, status, headers, body] of [['page', 200, {}, '<title>Office</title><script src="/page.js"></script>'], ['welcome step', 302, { location: '/welcome' }, '']])
  test(`an older office with no mark is named by its ${what}`, async (t) => {
    assert.match(await started(t, headers, status, body), /office is already open there/);
  });
