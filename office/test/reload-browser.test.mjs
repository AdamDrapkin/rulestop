// An open page loads itself again once the office behind it is another one, and not while the person types or has a card
// open. Runs only when OFFICE_PLAYWRIGHT names a Playwright. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;
test('the page is told which office it came from, and loads again when that changes, but not over typing or an open card', { skip: !lib, timeout: 90e3 }, async (t) => {
  const p = makeProject(1); session(p); mainLog(p); sayYes(p.project);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const page = await chrome.newPage({ viewport: { width: 1440, height: 900 } }); page.setDefaultTimeout(8000);
  let updated = false, loads = 0; const seen = [];
  await page.route('**/state.json', async (route) => {
    const r = await route.fetch(), d = await r.json(); seen.push(d.made);
    await route.fulfill({ response: r, json: updated ? { ...d, made: 'another' } : d });
  });
  page.on('load', () => loads++);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor [data-agent-id]');
  await page.waitForTimeout(2500);
  assert.match(seen[0], /^[0-9a-f]{12}$/); assert.equal(loads, 1, 'the same office: no reload');
  await page.evaluate(() => { const i = document.createElement('input'); i.id = 'typing'; document.body.append(i); i.focus(); });
  updated = true; await page.waitForTimeout(2500);
  assert.equal(loads, 1, 'not while typing');
  await page.evaluate(() => { document.getElementById('typing').remove(); document.querySelector('#slab [data-card], #floor [data-card]').dispatchEvent(new MouseEvent('click', { bubbles: true })); });
  await page.waitForSelector('#pop:not([hidden])'); await page.waitForTimeout(2500);
  assert.equal(loads, 1, 'not while a card is open');
  updated = false; const again = page.waitForEvent('load');
  updated = true; await page.keyboard.press('Escape'); await again;
  assert.equal(loads, 2);
});
