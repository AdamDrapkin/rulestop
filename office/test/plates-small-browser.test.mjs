// A name plate shows over a face that can be read, and only there.
import test from 'node:test'; import assert from 'node:assert/strict';
import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { officeDir } from '../src/store.mjs';
import { makeProject, put, run, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
let browser;
test.after(() => browser?.close());

async function open(t, width, height) {
  const p = makeProject(3); mainLog(p, { last: ['user', null] }); run(p, 'helper-1');
  put(path.join(p.records, 'sess1.jsonl'), JSON.stringify({ type: 'user', message: { role: 'user', content: [{ type: 'text', text: '[Request interrupted by user]' }] } }) + '\n');
  const chat = (id, startedAt, status) => put(path.join(p.home, '.claude/sessions', id + '.json'),
    JSON.stringify({ cwd: p.project, pid: process.pid, status, sessionId: id, startedAt }));
  chat('sess1', 1000, 'idle'); chat('sess2', 2000, 'busy');
  put(path.join(officeDir(p.project), 'looks.json'), JSON.stringify({ 'helper-1': { role: 'Counter' } }));
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' }), page = await context.newPage();
  page.setDefaultTimeout(20000);
  t.after(() => context.close());
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#tags .tag.rp', { state: 'attached' });
  const tall = (sel) => page.$$eval(sel, (l) => l.map((e) => e.getBoundingClientRect().height).filter(Boolean));
  return { page, tall };
}

test('names stay over faces that can be read when only the second lead is at work', skip, async (t) => {
  const { page, tall } = await open(t, 1000, 700);
  // the size this test is about: a face is big enough to read, a number plate alone would not pass the same mark
  const [faces, first] = [await tall('#scene .head'), await tall('#scene .head, #scene .badge')];
  assert.ok(Math.min(...faces) >= 9 && first[0] < 9, `faces ${faces[0]}, first ${first[0]}`);
  assert.ok(await page.locator('#tags .tag.rp:visible').count(), 'no name plate is shown');
});

test('no name plate is left over faces too small to read', skip, async (t) => {
  const { page, tall } = await open(t, 800, 700);
  assert.ok(Math.max(...await tall('#scene .head')) < 9);
  assert.equal(await page.locator('#tags .tag.rp:visible').count(), 0);
});
