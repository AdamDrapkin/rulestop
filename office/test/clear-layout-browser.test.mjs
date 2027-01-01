// What a first-time viewer saw cut off or squeezed, on a computer and on a phone.
import test from 'node:test'; import assert from 'node:assert/strict';
import { openOffice, COMPANIES } from '../cities/cities-shoot.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());
async function open(t, width, id = 'company') {
  browser ||= await (await import(lib)).default.chromium.launch();
  const office = await openOffice(browser, COMPANIES.find((c) => c.id === id), { width });
  t.after(() => office.close());
  return office.page;
}

test('on a computer what was stopped is whole, trouble is in view and the panel ends between rows', skip, async (t) => {
  const page = await open(t, 1440);
  const seen = await page.evaluate(() => {
    const slab = document.querySelector('#slab'), edge = slab.getBoundingClientRect().bottom - 1;
    const latest = document.querySelector('#strip .done.stopped .latest');
    const trouble = document.querySelector('#slab :is([data-p="w-stuck"], [data-p="stopped"], [data-p="3"]) li');
    return {
      cut: latest.scrollWidth > latest.clientWidth + 1 || latest.scrollHeight > latest.clientHeight + 1,
      strip: document.querySelector('#strip').getBoundingClientRect().bottom <= innerHeight && latest.parentElement.querySelector('.see').getBoundingClientRect().bottom <= document.querySelector('#strip').getBoundingClientRect().bottom,
      trouble: trouble.getBoundingClientRect().bottom <= edge,
      half: [...slab.querySelectorAll('li, p, .head, .foot, button.see')].filter((e) => { const r = e.getBoundingClientRect(); return r.height && r.top < edge - 1 && r.bottom > edge + 1; }).map((e) => e.textContent),
    };
  });
  assert.deepEqual(seen, { cut: false, strip: true, trouble: true, half: [] });
});

test('on a phone the words about notices stand clear of their box and a long heading stays on its line', skip, async (t) => {
  const page = await open(t, 390);
  const seen = await page.evaluate(() => ({
    pad: parseFloat(getComputedStyle(document.querySelector('.notewords')).paddingLeft) >= 8,
    heading: document.querySelector('#slab [data-p="w-finished"] h2').getBoundingClientRect().height < 30,
  }));
  assert.deepEqual(seen, { pad: true, heading: true });
});

test('on a computer the side panel does not end in half a row', skip, async (t) => {
  const page = await open(t, 1440, 'agency');
  const half = await page.evaluate(() => {
    const slab = document.querySelector('#slab'), edge = slab.getBoundingClientRect().bottom - 1;
    return [...slab.querySelectorAll('li, p, .head, .foot, button.see')].filter((e) => { const r = e.getBoundingClientRect(); return r.height && r.top < edge - 1 && r.bottom > edge + 1; }).map((e) => e.textContent);
  });
  assert.deepEqual(half, []);
});
