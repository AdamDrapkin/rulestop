// The bell and its notices, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, mainLog, SECRET } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());
// a stand-in for the computer's notices, with the page not in front: nothing is really shown
const fake = () => { window.shown = []; window.asks = 0; let perm = 'default'; window.Notification = class { constructor(t, o) { window.shown.push(t + ' ' + (o?.body || '')); } static get permission() { return localStorage.getItem('fake-perm') || perm; } static async requestPermission() { window.asks++; perm = 'granted'; localStorage.setItem('fake-perm', perm); return perm; } };
  document.hasFocus = () => false; };
async function open(t, p, { width = 1440, height = 900, userAgent, noNotices } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  let context;
  t.after(async () => { await context?.close(); srv.close(); srv.closeAllConnections(); });
  context = await browser.newContext({ viewport: { width, height }, userAgent });
  const page = await context.newPage();
  await context.addInitScript(fake);
  if (noNotices) await context.addInitScript(() => { delete window.Notification; });
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await ready(page);
  return page;
}
const ready = (page) => page.waitForFunction(() => document.querySelector('#floor svg') && window.officeAlerts && window.officeEvents);
const reload = async (page) => { await page.reload(); await ready(page); };
const shown = (page) => page.evaluate(() => window.shown);
const waiting = (page, n) => page.waitForFunction((v) => window.officeEvents.some((e) => e.type === 'need') === v, n);
const name = (page, id = '#bell') => page.getAttribute(id, 'aria-label');

test('alerts: nothing is asked on load; one event rings once, through a flicker and a reload; seen stays seen', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const page = await open(t, p);
  assert.equal(await page.evaluate(() => window.asks), 0);
  assert.equal(await name(page), 'Alerts, none new');
  await page.click('#notify');
  asked(p); await waiting(page, true);
  assert.deepEqual(await shown(page), ['Office Someone needs you.']);
  assert.equal(await name(page), 'Alerts, 1 new');
  mainLog(p); await waiting(page, false); asked(p); await waiting(page, true);
  assert.equal((await shown(page)).length, 1, 'a flicker rings nothing');
  await reload(page);
  assert.deepEqual(await shown(page), [], 'a reload rings nothing');
  assert.equal(await name(page), 'Alerts, 1 new');
  await page.focus('#bell'); await page.keyboard.press('Enter');
  assert.equal(await page.isVisible('#alerts'), true);
  assert.match(await page.textContent('#alerts'), /Needs you.*New.*asked you a question/s);
  assert.equal(await name(page), 'Alerts, none new');
  await page.keyboard.press('Escape');
  assert.equal(await page.isVisible('#alerts'), false);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'bell');
  await reload(page);
  assert.equal(await name(page), 'Alerts, none new');
  assert.deepEqual(await page.evaluate(() => window.officeAlerts.list().map((a) => [a.type, a.seen, typeof a.at])), [['need', true, 'number']]);
});
test('alerts: stuck work rings without naming it, and its row opens the card', skip, async (t) => {
  const p = makeProject(2); session(p); mainLog(p);
  const page = await open(t, p);
  await page.click('#notify');
  run(p, 'helper-1', { title: 'Pay ' + SECRET, ageSec: 1500 });
  await page.waitForFunction(() => window.officeAlerts.list().length === 1);
  assert.deepEqual(await shown(page), ['Office Work is stuck.']);
  await page.click('#bell'); await page.click('#alerts button.al-row');
  assert.equal(await page.isVisible('#alerts'), false);
  await page.waitForFunction(() => !document.querySelector('#pop').hidden);
});
// an iPhone tab has no notices at all (an Android phone gets them through the worker: notice-worker-browser.test.mjs)
test('alerts: a phone with no notices is not offered one; the bell still works', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const page = await open(t, p, { width: 390, height: 844, userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148', noNotices: true });
  assert.equal(await page.isVisible('#notify2'), false);
  assert.equal(await page.isVisible('#bell2'), true);
});
for (const n of [0, 41]) test(`alerts: on the phone with ${n} agents the bell opens a list that fits`, skip, async (t) => {
  const p = makeProject(n); session(p); mainLog(p);
  for (let i = 1; i <= n; i++) run(p, `helper-${i}`, i % 2 ? { ageSec: 1500 } : {});
  const page = await open(t, p, { width: 390, height: 844 });
  await page.click('#bell2');
  const box = await page.locator('#alerts').boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 390 && box.y >= 0 && box.y + box.height <= 844, JSON.stringify(box));
  if (!n) assert.match(await page.textContent('#alerts'), /Nothing has needed you yet/);
  else assert.ok(await page.locator('#alerts li').count() > 1);
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'bell2');
});
