// Faults found by clicking through the office as its owner does.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, run, session, mainLog, asked } from './make.mjs';
import { open as openCompany } from '../use/company.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
let browser;
test.after(() => browser?.close());
async function open(t, query = '') {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(4); session(p); mainLog(p); asked(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/${query}#k=${computerKey(p.project)}`);
  await page.waitForSelector('#tags .tag.rt');
  await page.waitForSelector('#slab h2');
  return page;
}

test('under a light sky a click opens what was clicked, not the box of the sky', skip, async (t) => {
  const page = await open(t, '?sky=fog&hour=8');
  await page.waitForFunction(() => document.documentElement.dataset.sky === 'light');
  await page.click('#top [data-records]');
  assert.equal(await page.locator('#skypop').count(), 0);
  assert.equal(await page.isVisible('#rec'), true);
});

test('a click on the name of a room moves in on that room', skip, async (t) => {
  const page = await open(t), view = () => page.getAttribute('#scene', 'viewBox');
  const before = await view(), box = await page.locator('#tags .tag.rt').first().boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await page.waitForFunction((was) => document.querySelector('#scene').getAttribute('viewBox') !== was, before, { timeout: 3000 }).catch(() => {});
  assert.notEqual(await view(), before);
});

test('the list of the bell is the same pale glass as the other boxes over the sky, not a white sheet', skip, async (t) => {
  const page = await open(t);
  await page.click('#bell');
  const ground = await page.$eval('#alerts', (e) => getComputedStyle(e).backgroundColor);
  assert.match(ground, /^rgba\(.*0\.\d+\)$/, ground);
});

test('a click on the desk\'s "Needs you" mark lists what waits', skip, async (t) => {
  const page = await open(t), box = await page.locator('#tags .tag.at').boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await page.waitForSelector('#pop li', { timeout: 3000 });
  assert.match(await page.textContent('#pop h3'), /Needs you/);
});

test('"Seat only the usual ones" is offered only when it would take someone from their desk', skip, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  const office = await openCompany(browser, {}), { page } = office;
  t.after(office.close);
  const button = page.locator('#slab button[data-seat="recent"]');
  if (!(await button.count())) return;
  await button.click();
  await page.waitForSelector('#slab button[data-seat="all"]', { timeout: 5000 });
});
