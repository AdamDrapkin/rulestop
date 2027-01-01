// Paper airplanes in a real page. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, mainLog, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(async () => (await browser)?.close());
const chrome = () => (browser ||= import(lib).then((m) => m.default.chromium.launch()));
// the tests of this file share one browser and run side by side: each has its own office, server and context
test.describe('side by side', { concurrency: 3 }, () => {
for (const [width, height] of [[1440, 900], [390, 844]]) test(`an order flies once, not on first load, not with less motion (${width})`, skip, async (t) => {
  const p = makeProject(4); session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  const order = (n) => { run(p, 'helper-' + n);
    put(path.join(p.records, 'sess1/subagents', `agent-helper-${n}.meta.json`), JSON.stringify({ agentType: 'helper-' + n, description: 'a job', toolUseId: 't' + n }));
    fs.appendFileSync(path.join(p.records, 'sess1.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't' + n, name: 'Task', input: {} }] } }) + '\n'); };
  order(1);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await (await chrome()).newContext({ viewport: { width, height } });
  t.after(() => context.close());
  const page = await context.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg #walkers', { state: 'attached' });
  await page.waitForTimeout(2000);
  assert.equal(await page.locator('.plane').count(), 0, 'nothing flies on the first look');
  order(2);
  await page.waitForSelector('.plane', { state: 'attached', timeout: 8000 });
  assert.equal(await page.locator('.plane').getAttribute('data-to'), 'helper-2');
  await page.waitForSelector('.plane', { state: 'detached', timeout: 8000 });
  await page.waitForTimeout(2500);
  assert.equal(await page.locator('.plane').count(), 0, 'never twice');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  order(3); await page.waitForTimeout(2500);
  assert.equal(await page.locator('.plane').count(), 0, 'less motion: nothing flies');
  assert.deepEqual(errors, []);
});

test('a plane in the air stays on the floor when the floor is drawn anew', skip, async (t) => {
  const p = makeProject(4); session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  const order = (n) => { run(p, 'helper-' + n);
    put(path.join(p.records, 'sess1/subagents', `agent-helper-${n}.meta.json`), JSON.stringify({ agentType: 'helper-' + n, description: 'a job', toolUseId: 't' + n }));
    fs.appendFileSync(path.join(p.records, 'sess1.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't' + n, name: 'Task', input: {} }] } }) + '\n'); };
  order(1);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await (await chrome()).newContext({ viewport: { width: 1440, height: 900 } });
  t.after(() => context.close());
  const page = await context.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg #walkers', { state: 'attached' });
  await page.waitForTimeout(2000);
  for (let n = 2; n <= 9; n++) order(n);
  await page.waitForSelector('.plane', { state: 'attached', timeout: 8000 });
  await page.evaluate(() => { window.__old = document.querySelector('#scene #world'); });
  for (let n = 10; n <= 30; n++) run(p, 'helper-' + n);
  // the drawing is another one, and a plane is on it
  await page.waitForFunction(() => { const w = document.querySelector('#scene #world'); return w && w !== window.__old && w.querySelector('.plane'); }, null, { timeout: 8000, polling: 'raf' });
  await page.waitForSelector('.plane', { state: 'detached', timeout: 10000 });
  assert.deepEqual(errors, []);
});
});
