// A phone turned with the building open shows the floor it showed before.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { browser } from '../use/company.mjs';
import { PHONES, openPhone } from '../use/phone.mjs';

const skip = { skip: !process.env.OFFICE_PLAYWRIGHT, timeout: 120e3 };

test('turning a phone with the building open keeps the floor, standing whole at the top', skip, async (t) => {
  const chrome = await browser(), o = await openPhone(chrome, PHONES[0]), { page } = o;
  t.after(async () => { await o.close(); await chrome.close(); });
  await page.evaluate(() => document.querySelector('#scene .tower').dispatchEvent(new MouseEvent('click', { bubbles: true })));
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  const shown = () => page.evaluate(() => {
    const c = document.querySelector('#inside [role=slider]'), s = document.querySelector('#inside .tin-scroll'), f = +c.getAttribute('aria-valuenow');
    const slot = s.querySelector(`[data-at="${+c.getAttribute('aria-valuemax') - f}"]`);
    return [f, slot && Math.round(slot.getBoundingClientRect().top - s.getBoundingClientRect().top)];
  });
  const top = +(await page.getAttribute('#inside [role=slider]', 'aria-valuemax'));
  for (const floor of [1, top]) {
    await page.evaluate((f) => document.querySelector(`#inside nav [data-floor="${f - 1}"]`).click(), floor);
    await page.waitForTimeout(1500);
    assert.deepEqual(await shown(), [floor, 0]);
    for (const size of [{ width: PHONES[0].height, height: PHONES[0].width }, PHONES[0]]) {
      await page.setViewportSize(size);
      await page.waitForTimeout(900);
      assert.deepEqual(await shown(), [floor, 0], `floor ${floor} at ${size.width} wide`);
    }
  }
});
