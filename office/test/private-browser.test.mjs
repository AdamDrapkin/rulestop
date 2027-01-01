// The page over the private network's plain http, in a real browser at a phone's size. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import os from 'node:os';
import { serve, keyOf } from '../src/server.mjs';
import { privateName } from '../src/phone.mjs';
import { change } from '../src/store.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, MINE = Object.values(os.networkInterfaces()).flat().map((a) => a.address).find((a) => privateName(a));
test('through the private address: the welcome and the page work, and nothing the phone does is refused', { skip: !lib || !MINE, timeout: 60e3 }, async (t) => {
  const p = makeProject(1); session(p); mainLog(p); change(p.project, { private: MINE });
  sayYes(p.project); // the person's yes on this computer: before it the address is not listened on
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), own = `http://${MINE}:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const page = await chrome.newPage({ viewport: { width: 390, height: 844 } }), refused = [], broke = []; page.setDefaultTimeout(8000);
  page.on('response', (r) => { if (r.status() === 403) refused.push(r.url()); });
  page.on('pageerror', (e) => broke.push(e.message));
  await page.goto(`${own}/welcome#k=${keyOf(p.project)}`);
  await page.click('[data-a="next"]'); await page.click('[data-a="yes"]');
  await page.click('[data-a="skipwork"]'); await page.click('[data-a="skipsee"]');
  await page.click('[data-a="open"]');
  await Promise.all([page.waitForResponse((r) => r.url() === `${own}/state.json` && r.status() === 200), page.click('text=Go to my office')]);
  // what the page's own script sends is taken: its origin is the one the office asks for
  assert.equal(await page.evaluate(async () => (await fetch('/records', { method: 'POST', headers: { 'content-type': 'application/json', 'x-office-key': sessionStorage.getItem('office-key') }, body: JSON.stringify({ a: 'card', name: 'Jobs', kind: 'list' }) })).status), 200);
  assert.equal(await page.evaluate(() => isSecureContext), false, 'plain http, as the README says');
  assert.deepEqual(refused, []); assert.deepEqual(broke, []);
});
