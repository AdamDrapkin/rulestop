// The dashboard and the side panel of the two made-up companies, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { addPart } from '../src/records.mjs';
import { smallBusiness, locksmith, note } from './companies.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
async function open(t, p, width) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible').first().waitFor();
  return { page, errors, card: (k) => page.locator(`[data-work="${k}"]`), dash: async () => { await page.locator('[data-records]:visible').first().click(); await page.locator('.work-card').first().waitFor(); } };
}
for (const width of [390, 1440]) {
  test(`the shop at ${width}: the dashboard is filled, with nothing typed, and follows a change within 5 seconds`, skip, async (t) => {
    const p = smallBusiness(), o = await open(t, p, width), { page } = o;
    await page.locator('[data-p="w-stuck"]').waitFor();
    assert.match(await page.locator('[data-p="w-stuck"]').textContent(), /Print the spring price list.*Blocked by: Set the prices for spring/);
    if (shots) await page.screenshot({ path: path.join(shots, `panel-${width}.png`) });
    await o.dash();
    for (const [k, n, words] of [['needs', 4, 'Easter Monday'], ['doing', 4, 'Build the page where customers order pots'], ['planned', 1, 'spring newsletter'], ['stuck', 3, 'Failed: The bank refused'], ['finished', 2, 'A new sign']]) {
      assert.equal(await o.card(k).locator('.rec-fig').textContent(), String(n), k); assert.ok((await o.card(k).textContent()).includes(words), k);
    }
    assert.match(await o.card('doing').textContent(), /Sam, Building.*Due .*tickets\/04-order-page\.md, line 1/);
    assert.match(await o.card('spend').textContent(), /Claude Code.*word pieces today.*Cursor.*This tool does not say/);
    assert.match(await page.locator('.rec-start').textContent(), /These cards fill themselves.*Choose your cards/); assert.equal(await page.locator('[data-work] input').count(), 0, 'nothing to type');
    assert.ok(await page.evaluate((w) => document.querySelector('#rec').scrollWidth <= w, width));
    if (shots) { await page.screenshot({ path: path.join(shots, `small-business-${width}.png`) }); await page.locator('.rec-body').evaluate((e) => { e.scrollTop = 700; }); await page.screenshot({ path: path.join(shots, `small-business-low-${width}.png`) }); }
    const f = path.join(p.project, 'tickets/07-newsletter.md'), t0 = Date.now(); fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace('Status: open', 'Status: resolved'));
    await page.waitForFunction(() => document.querySelector('[data-work="finished"] .rec-fig').textContent === '3'); assert.ok(Date.now() - t0 < 5000, `${Date.now() - t0} ms`);
    t.diagnostic(`on the page after ${Date.now() - t0} ms`);
    assert.deepEqual(o.errors, []);
  });
  test(`the locksmith at ${width}: empty cards say in plain words what fills them`, skip, async (t) => {
    const o = await open(t, locksmith(), width); await o.dash();
    assert.match(await o.card('doing').textContent(), /Writing changes.*Cursor/); assert.match(await o.card('planned').textContent(), /No tickets yet/); assert.equal(await o.card('planned').locator('.rec-fig').count(), 0);
    assert.match(await o.card('rest').textContent(), /Next step/); assert.doesNotMatch(await o.card('rest').textContent(), /Rules|RULES\.md|Decided|Spending limits/); assert.match(await o.card('spend').textContent(), /This tool does not say/);
    if (shots) await o.page.screenshot({ path: path.join(shots, `locksmith-${width}.png`), fullPage: true });
    assert.deepEqual(o.errors, []);
  });
}
test('a long card opens in full and closes again, words are only words, and the person\'s own cards stay beside them', skip, async (t) => {
  const p = smallBusiness(); addPart(p.project, 'Deliveries', 'list');
  for (let i = 20; i < 40; i++) note(p, `tickets/${i}-x.md`, `Status: open\n\n## Goal\n<img src=x onerror=alert(1)> pot ${i}\n`, 3 + i / 9);
  const o = await open(t, p, 1440), { page } = o; await o.dash();
  assert.equal(await page.locator('#rec img').count(), 0); assert.ok(await page.evaluate(() => { const b = (s) => document.querySelector(s).getBoundingClientRect(), own = b('[data-part="deliveries"]'); return b('[data-work="needs"]').bottom <= own.top && own.bottom <= b('[data-work="doing"]').top; }), 'what waits, then own cards, then the rest');
  assert.equal(await page.locator('[data-part="deliveries"]').getByLabel('Add to Deliveries').count(), 1);
  await o.card('planned').getByRole('button', { name: /Show all 21/ }).click();
  assert.equal(await page.locator('.rec-card, .work-card').count(), 1); assert.equal(await o.card('planned').locator('li').count(), 21);
  await page.waitForTimeout(2300); assert.equal(await page.locator('.rec-card, .work-card').count(), 1, 'it stays open while it is read again');
  await page.keyboard.press('Escape'); assert.ok(await page.locator('.work-card').count() > 6); assert.ok(await page.evaluate(() => /Show all 21/.test(document.activeElement.textContent)), 'focus goes back');
  assert.deepEqual(o.errors, []);
});
