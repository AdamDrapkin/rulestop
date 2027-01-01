// A card named like a word every object has is no card. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
test('a built-in word opens no card, a real card still opens', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch();
  const p = makeProject(2); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await browser.newPage();
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  const press = (name) => page.evaluate((n) => {
    const b = document.createElement('button'); b.dataset.card = n; document.body.append(b); b.click(); b.remove();
    const pop = document.getElementById('pop'); return pop.hidden ? null : pop.textContent;
  }, name);
  for (const name of ['constructor', '__proto__', 'toString', 'hasOwnProperty']) assert.equal(await press(name), null, name);
  assert.match(await press('limits'), /limit/i);
});
