// Faults found by walking the office's panels on a phone, by touch only.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { open } from '../use/company.mjs';
import { PHONES, swipe } from '../use/phone.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };

test('a finger drawn down from the head of a sheet shuts it, and one that scrolls it does not', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const office = await open(browser, { width: PHONES[0].width, more: { viewport: { ...PHONES[0] }, hasTouch: true, isMobile: true } }), { page } = office;
  t.after(office.close);
  page.setDefaultTimeout(8000);
  const there = (s) => page.evaluate((s) => !!document.querySelector(s)?.getBoundingClientRect().height, s);
  const drag = async (s, from, by) => {
    const b = await page.locator(s).boundingBox(), x = b.x + b.width * 0.35;
    await swipe(page, [x, b.y + from], [x, b.y + from + by]); await page.waitForTimeout(600);
  };
  for (const [button, sheet] of [['#bell2', '#alerts'], ['[data-list]', '#pop>div'], ['button[data-sky]', '#skypop>div'], ['[data-records]', '#rec'], ['button.phone.tour-again', '#tour .tour-card']]) {
    const tap = page.locator(button).filter({ visible: true }).first();
    await tap.tap(); await page.waitForSelector(sheet);
    await drag(sheet, 24, 30);
    assert.equal(await there(sheet), true, `a short drag shuts ${sheet}`);
    await drag(sheet, 150, -100);
    assert.equal(await there(sheet), true, `an upward swipe shuts ${sheet}`);
    await page.$eval(sheet, (e) => { e.scrollTop = 0; });
    await drag(sheet, 24, 250);
    assert.equal(await there(sheet), false, `a swipe down does not shut ${sheet}`);
  }
  // a long list: the swipe that brings it back down scrolls it, and only one from its top shuts it
  await page.locator('#bell2').tap();
  await page.evaluate(() => officeTake(Array.from({ length: 30 }, (_, i) => ({ id: `long-${i}`, type: 'stuck', text: `Simulated line ${i}`, who: 'Simulated', at: Date.now() - i * 60000 }))));
  await page.$eval('#alerts', (e) => { e.scrollTop = 300; });
  await drag('#alerts', 100, 120);
  assert.equal(await there('#alerts'), true, 'a swipe that scrolls the alerts shuts them');
});
