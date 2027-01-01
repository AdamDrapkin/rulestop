// The bell in the top bar, and the hello of a second main chat. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, HELLO = 'Main lead 2 says hello and is excited to get started.';
let browser;
test.after(() => browser?.close());

for (const [width, bell] of [[1440, '#bell'], [390, '#bell2']]) test(`a bell at ${width}: it counts the hello once, and not again after a reload`, { skip: !lib, timeout: 90e3 }, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(1, () => 'Coordinates the team'); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 500 ? 844 : 900 } }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(12000);
  const ready = () => page.waitForFunction(() => window.officeAlerts && window.officeEvents);
  const label = () => page.getAttribute(bell, 'aria-label'), says = (words) => page.waitForFunction(([b, w]) => document.querySelector(b).getAttribute('aria-label') === w, [bell, words]);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`); await ready();
  await says('Alerts, none new');
  assert.equal(await page.locator(`${bell} svg`).count(), 1, 'the button is a bell');
  assert.ok(await page.locator(bell).isVisible());
  put(path.join(p.home, '.claude/sessions/aaaa.json'), JSON.stringify({ cwd: p.project, pid: process.pid, status: 'idle', sessionId: 'aaaa', startedAt: Date.now() }));
  await says('Alerts, 1 new');
  if (process.env.OFFICE_SHOTS) await page.screenshot({ path: `${process.env.OFFICE_SHOTS}/bell-${width}.png` });
  await page.click(bell);
  const list = await page.innerText('#alerts');
  assert.ok(list.includes(HELLO) && list.includes('Hello'), list);
  assert.doesNotMatch(list, /Stuck|Needs you/);
  if (process.env.OFFICE_SHOTS) await page.screenshot({ path: `${process.env.OFFICE_SHOTS}/hello-${width}.png` });
  await page.keyboard.press('Escape');
  await page.reload(); await ready(); await says('Alerts, none new');
  // the chat is away for longer than a flicker and comes back: it has said hello already
  await page.evaluate(() => { const real = Date.now, hello = window.officeEvents; window.officeTake([]); Date.now = () => real() + 120000; window.officeTake([]); window.officeTake(hello); });
  assert.equal(await label(), 'Alerts, none new');
});
