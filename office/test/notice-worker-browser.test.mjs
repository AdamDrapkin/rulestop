// Notices on a phone, in a real browser at a phone's size. Mobile browsers refuse `new Notification` from a page, so the
// office shows them through a small service worker of its own. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, session, asked, mainLog, SECRET } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());

test('the worker keeps only the page\'s own files the office marked and takes no push; it is served like the page\'s own scripts', async (t) => {
  const p = makeProject(1), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const r = await fetch(`http://127.0.0.1:${srv.address().port}/notice-worker.js`), src = await r.text();
  assert.equal(r.status, 200);
  assert.match(r.headers.get('content-type'), /^text\/javascript/);
  assert.equal(r.headers.get('cache-control'), 'no-store');
  assert.doesNotMatch(src, /'(push|sync)'|indexedDB|importScripts|https?:/);
  // what is asked of the office is checked for its mark before it is kept or handed on, and nothing it knows is kept
  assert.match(src, /r\.status !== 200 \|\| r\.headers\.get\('x-office'\) !== '1'\) return;/);
  assert.doesNotMatch(src, /state\.json|x-office-key|'\/here'/);
});

// a phone: the page may ask and read the permission, and `new Notification` is refused, as mobile browsers do
const mobile = () => { const Real = window.Notification; window.Notification = class { constructor() { throw new TypeError('Illegal constructor'); }
  static get permission() { return Real.permission; } static requestPermission() { return Real.requestPermission(); } };
  document.hasFocus = () => false; };
async function open(t, p, before = mobile, more = {}) {
  browser ||= await (await import(lib)).default.chromium.launch({ channel: 'chromium' });
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), origin = `http://127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, ...more });
  t.after(() => context.close());
  await context.grantPermissions(['notifications'], { origin });
  await context.addInitScript(before);
  // what the page hands the browser, once the browser has taken it: under load headless Chromium now and then drops a
  // notice it accepted from its own list, so that list is not where this is looked for
  await context.addInitScript(() => { window.__taken = []; const show = window.ServiceWorkerRegistration?.prototype.showNotification;
    if (show) ServiceWorkerRegistration.prototype.showNotification = function (title, o) { return show.call(this, title, o).then(() => { window.__taken.push(title + ' ' + o?.body); }); }; });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);   // a loaded computer is slow: wait longer, expect the same
  await page.goto(`${origin}/#k=${keyOf(p.project)}`);
  await page.waitForFunction(() => document.querySelector('#floor svg') && window.officeAlerts && window.officeEvents);
  return page;
}
const workers = (page) => page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).map((r) => new URL(r.scope).pathname));
const notices = (page) => page.evaluate(() => window.__taken);
// an async look, tried until it says yes (waitForFunction takes a pending promise for a yes)
async function until(page, look) { for (const end = Date.now() + 30000; Date.now() < end;) { if (await page.evaluate(look)) return; await page.waitForTimeout(50); } assert.fail('not seen: ' + look); }
const words = async (page) => (await page.locator('.notewords').isVisible() ? page.textContent('.notewords') : '');

test('on a phone: no worker before "Notify me", then a notice arrives through it with no words from the files', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const page = await open(t, p);
  assert.deepEqual(await workers(page), []);
  await page.click('#notify2');
  await until(page, async () => !!(await navigator.serviceWorker.getRegistration())?.active);
  assert.deepEqual(await workers(page), ['/']);
  asked(p);
  await until(page, () => window.__taken.length > 0);
  const got = await notices(page);
  assert.deepEqual(got, ['Office Someone needs you.']);
  assert.ok(!got.join().includes(SECRET));
  await page.click('#notify2');
  await until(page, async () => !(await navigator.serviceWorker.getRegistrations()).length);
});

test('the page says what arrives and what does not', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  assert.match(await words(await open(t, p)), /only while this page is open.*closed page gets none/is);
});

test('no secure address: no button, and the page says why', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const page = await open(t, p, () => Object.defineProperty(window, 'isSecureContext', { get: () => false }));
  assert.equal(await page.isVisible('#notify2'), false);
  assert.match(await words(page), /No notices at this address.*https/s);
});

test('an iPhone browser tab: no button, and the page says the office is not on its home screen', skip, async (t) => {
  const p = makeProject(1); session(p); mainLog(p);
  const page = await open(t, p, () => { delete window.Notification; }, { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' });
  assert.equal(await page.isVisible('#notify2'), false);
  assert.match(await words(page), /iPhone.*home screen/s);
});
