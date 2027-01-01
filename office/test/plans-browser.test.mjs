// The page that adds one office at a time, in a browser.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert';
import { serve } from '../bin/plans.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;
test('the plans page draws the counts asked for, and names lie on no other name', { skip: !lib, timeout: 300e3 }, async (t) => {
  const server = await serve();
  t.after(() => server.close());
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: width > 600 ? 900 : 844 } }), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    for (const [n, raised, people] of [[1, 0, 1], [9, 1, 1], [25, 4, 12], [60, 2, 40], [65, 1, 1], [500, 4, 1]]) {
      await page.goto(`http://127.0.0.1:${server.address().port}/?n=${n}&raised=${raised}&people=${people}`);
      await page.waitForSelector('body[data-done]');
      const done = JSON.parse(await page.getAttribute('body', 'data-done'));
      assert.deepEqual(errors, []);
      assert.equal(done.n, n);
      assert.ok(done.shown > 0, JSON.stringify(done));
      if (n <= 9) assert.equal(done.shown, done.asked, `${width}: ${JSON.stringify(done)}`);
      // a phone opens a floor of more than 16 offices on its centre, and names no office that is cut by the screen
      if (width < 600 && n > 16) {
        assert.equal(await page.textContent('#parts button[aria-pressed=true]'), 'Centre');
        assert.ok(done.asked < n, JSON.stringify(done));
      }
    }
    await page.close();
  }
});
