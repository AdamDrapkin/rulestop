// The pictures of made-up companies in real cities: the plan, the page that lists them, and that stand-in weather is said.
// No network. The test that opens a page runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { COMPANIES, pictures, build, captionFor, indexText, openOffice, openPicture, sliced, covered, DOCS } from '../cities/cities-shoot.mjs';
import { CITIES } from '../cities/cities-weather.mjs';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'cities-'));
// what is at fault in the page, looked at again while there is any: a loaded computer may still be drawing
async function faultsOf(page) {
  for (const end = Date.now() + 10000; ;) {
    const faults = [...await sliced(page), ...await covered(page)];
    if (!faults.length || Date.now() > end) return faults;
    await page.waitForTimeout(500);
  }
}

test('five companies of the sizes asked for, each marked made up, each in its own city', () => {
  assert.deepEqual(COMPANIES.map((c) => c.size), [4, 12, 30, 60, 120]);
  assert.equal(new Set(COMPANIES.map((c) => c.city)).size, 5);
  for (const c of COMPANIES) {
    const city = CITIES.find((x) => x.id === c.city);
    assert.ok(city, c.city);
    assert.ok(c.name.startsWith('Simulated: '), c.name);
    assert.ok(c.name.endsWith(`, ${city.name}`), c.name);
  }
  assert.deepEqual(pictures().filter((p) => p.width === 390).map((p) => p.company.size), [4, 120]);
  assert.equal(pictures().filter((p) => p.width === 1440).length, 5);
});

test('a built company shows its own name, and the largest has one room that makes a skyscraper', () => {
  const big = COMPANIES.at(-1), made = build(big, { out: tmp() });
  const biz = JSON.parse(fs.readFileSync(path.join(made.project, '.office/business.json'), 'utf8'));
  assert.equal(biz.name, big.name);
  assert.equal(Object.keys(biz.agents).length, 120);
  assert.ok(Object.values(biz.agents).filter((r) => r === big.floor).length > 96);
});

test('a caption with stand-in weather says so', async () => {
  for (const c of COMPANIES) assert.match(await captionFor(c), /made with a stand-in, not a real reading/);
});

test('the page lists every picture there is, each one is there, and each is marked', () => {
  const text = fs.readFileSync(path.join(DOCS, 'index.md'), 'utf8');
  const listed = [...text.matchAll(/!\[[^\]]*\]\(([^)]+\.png)\)/g)].map((m) => m[1]).sort();
  const there = fs.readdirSync(DOCS).filter((f) => f.endsWith('.png')).sort();
  assert.deepEqual(listed, there);
  assert.deepEqual(there, pictures().map((p) => p.file).sort());
  for (const block of text.split('\n## ').slice(1)) assert.match(block, /Simulated: .*made with a stand-in, not a real reading/s);
});

test('a company opens in a page with its sky and its name', { skip: !process.env.OFFICE_PLAYWRIGHT, timeout: 120e3 }, async (t) => {
  const browser = await (await import(process.env.OFFICE_PLAYWRIGHT)).default.chromium.launch();
  t.after(() => browser.close());
  const big = COMPANIES.at(-1), office = await openOffice(browser, big, { width: 1440 });
  t.after(() => office.close());
  assert.equal(await office.page.locator('#lifesky').getAttribute('data-wx'), 'clear');
  assert.ok(await office.page.locator('#scene .tower').count() >= 1);
  assert.match(await office.page.locator('body').innerText(), /Simulated: /);
  assert.deepEqual(office.errors, []);
});

test('in every picture no line of text is cut through and no bubble covers a room label or a person', { skip: !process.env.OFFICE_PLAYWRIGHT, timeout: 300e3 }, async (t) => {
  const browser = await (await import(process.env.OFFICE_PLAYWRIGHT)).default.chromium.launch();
  t.after(() => browser.close());
  const faults = [];
  for (const p of pictures()) {
    const office = await openPicture(browser, p);
    try { faults.push(...(await faultsOf(office.page)).map((f) => `${p.file}: ${f}`)); } finally { await office.close(); }
  }
  assert.deepEqual(faults, []);
});
