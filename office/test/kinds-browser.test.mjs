// The name box on the welcome's office step is filled from the project folder. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, computerKey } from '../src/server.mjs';
import { plumber } from './kinds-offices.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;
test('a business types nothing to give its office the name of its folder', { skip: !lib, timeout: 120e3 }, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = plumber();
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await browser.newPage(); page.setDefaultTimeout(20000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  for (const s of ['[data-a=next]', '[data-a=yes]', '[data-a=skipwork]', '[data-a=skipsee]', '[data-a=open]']) await page.locator(s).click();
  await page.locator('#brandfold > summary').click();
  const box = page.locator('#brandq [data-b=name]');
  await box.waitFor();
  assert.equal(await box.inputValue(), 'Rosa Plumbing');
  await page.locator('#brandq [data-b=save]').click();
  await page.locator('#brandq [role=status]').filter({ hasText: /\S/ }).waitFor();
  await page.locator('[data-a=done]').click();
  await page.locator('#top .name').filter({ hasText: 'Rosa Plumbing' }).waitFor();
});
