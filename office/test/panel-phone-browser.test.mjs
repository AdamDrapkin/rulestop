// The side panel on a phone, in a real browser: long names and long words stay on the screen. Runs only when OFFICE_PLAYWRIGHT
// names a Playwright.
import { run } from './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { snapshot } from '../src/model.mjs';
import { smallBusiness, note } from './companies.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, NAME = 'delivery-and-wholesale-coordinator';
function shop() {
  const p = smallBusiness();
  run(p, NAME, { id: 'd1', title: 'plan the Saturday deliveries' });
  note(p, 'tickets/09-shed.md', `Status: stuck\nOwner: ${NAME}\nReason: See https://example.com/${'A'.repeat(60)}\n\n## Goal\nBook the shed service\n`, 0.2);
  return p;
}

test('a name too long to show whole is marked as cut', () => {
  assert.match(snapshot(shop()).slab, /<b>delivery-and-wholesale-coordin…<\/b>/);
});

test('at 390 nothing in the side panel is wider than the screen, and a long heading leaves the title whole', { skip: !lib, timeout: 60e3 }, async (t) => {
  const p = shop(), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); }); // before the browser: one that cannot start must still end
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce' }), errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-p="w-finished"]').waitFor();
  const out = await page.evaluate(() => [...document.querySelectorAll('#slab .row > *, #slab .head > *')]
    .filter((e) => e.getBoundingClientRect().right > e.closest('.row, .head').getBoundingClientRect().right + 1 || e.scrollWidth > e.clientWidth + 1 && e.clientWidth).map((e) => e.textContent));
  assert.deepEqual(out, []);
  assert.equal(await page.locator('[data-p="w-finished"] h2').evaluate((e) => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight))), 1, 'the title is on one line');
  const tall = (b) => Math.round(b.getBoundingClientRect().height);
  assert.ok(await page.locator('[data-p="w-stuck"] .row b', { hasText: /^Mia$/ }).evaluate(tall) < 30, 'a short name is not broken up');
  assert.deepEqual(errors, []);
});
