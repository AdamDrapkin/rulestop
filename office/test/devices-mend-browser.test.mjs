// The screens of letting in by a code, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path'; import http from 'node:http';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, mainLog, session, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, opts = { skip: !lib, timeout: 90e3 };
async function office(t) {
  const p = makeProject(1); session(p); mainLog(p); change(p.project, { phone: 'box.tail1.ts.net' });
  let skew = 0;
  const srv = await serve({ project: p.project, home: p.home, port: 0, clock: () => Date.now() + skew }), at = `127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const broke = [];
  const open = async (before) => { const c = await chrome.newContext({ viewport: { width: 1280, height: 900 } }); if (before) await c.addInitScript(before); const page = await c.newPage(); page.setDefaultTimeout(10_000); page.on('pageerror', (e) => broke.push(e.message)); return page; };
  // a phone from another address, without a browser
  const phone = (from, url, body) => new Promise((ok) => { const r = http.request({ host: '127.0.0.1', port: srv.address().port, method: 'POST', path: url, headers: { host: 'box.tail1.ts.net', origin: 'https://box.tail1.ts.net', 'x-forwarded-proto': 'https', 'x-forwarded-for': from, 'content-type': 'application/json', 'user-agent': 'iPhone' } }, (res) => { let d = ''; res.on('data', (x) => { d += x; }); res.on('end', () => ok(JSON.parse(d))); }); r.end(JSON.stringify(body)); });
  const computer = await open();
  await computer.goto(`http://${at}/#k=${computerKey(p.project)}`);
  const devices = 'button.dv-open:visible, button:text-is("Devices"):visible';
  const turnOn = async () => { await computer.click(devices); await computer.click('#dv-list button:text-is("Turn on")'); await computer.waitForSelector('#dv-list button:text-is("Turn off")'); await computer.click('#dv-list button:text-is("Close")'); };
  return { p, at, open, computer, phone, turnOn, devices, broke, later: (ms) => { skew += ms; } };
}

test('a card stays in its place; yes waits a second after anything above changes; no press lands on another device', opts, async (t) => {
  const o = await office(t), c = o.computer; await o.turnOn();
  await o.phone('100.0.0.1', '/join/ask', {});
  const cards = c.locator('#dv-ask .dv-one'), yes = (i) => cards.nth(i).locator('.dv-yes');
  await yes(0).waitFor();
  const other = await o.phone('100.9.9.9', '/join/ask', {});
  await yes(1).waitFor();
  const before = await yes(0).boundingBox(), second = await yes(1).boundingBox();
  // the first device's screen goes off: the other keeps asking
  const keep = setInterval(() => { o.phone('100.9.9.9', '/join/wait', { ticket: other.ticket }).catch(() => {}); }, 1000); t.after(() => clearInterval(keep));
  await o.phone('100.9.9.9', '/join/wait', { ticket: other.ticket });
  o.later(18_000);
  await c.waitForSelector('#dv-ask .dv-one.dv-over >> text=This request is over');
  assert.equal(await cards.count(), 2);
  assert.equal((await yes(0).boundingBox()).y, before.y);
  assert.ok((await yes(1).boundingBox()).y >= second.y, 'no card moves up');
  assert.equal((await cards.nth(0).locator('.dv-code').textContent()).trim(), '', 'no code that is over is shown');
  await c.mouse.click(before.x + before.width / 2, before.y + before.height / 2);
  // closing the old card moves the other one: a press at once does nothing
  await cards.nth(0).locator('button:text-is("Close")').click();
  const now = await yes(0).boundingBox(); await c.mouse.click(now.x + now.width / 2, now.y + now.height / 2);
  await c.waitForTimeout(400);
  assert.equal((await o.phone('100.9.9.9', '/join/wait', { ticket: other.ticket })).state, 'waiting');
  await c.waitForTimeout(900); await yes(0).click();
  await c.waitForSelector('#dv-ask .dv-one.dv-over >> text=You said yes');
  assert.deepEqual(o.broke, []);
});
test('a new card does not take a yes in its first second', opts, async (t) => {
  const o = await office(t); await o.turnOn();
  await o.computer.evaluate(() => new MutationObserver((_, m) => { const y = document.querySelector('#dv-ask .dv-yes'); if (y) { m.disconnect(); y.click(); } }).observe(document.body, { childList: true, subtree: true }));
  const j = await o.phone('100.0.0.1', '/join/ask', {});
  await o.computer.waitForSelector('#dv-ask .dv-yes'); await o.computer.waitForTimeout(500);
  assert.equal((await o.phone('100.0.0.1', '/join/wait', { ticket: j.ticket })).state, 'waiting');
});
test('the code page: no code on a hidden page, and a code that is over is replaced by itself', opts, async (t) => {
  const o = await office(t); await o.turnOn();
  const d = await o.open(); await d.goto(`http://${o.at}/join`); await d.click('#go'); await d.waitForSelector('#code:not([hidden])');
  const first = await d.textContent('#code');
  const see = (state) => d.evaluate((s) => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => s }); document.dispatchEvent(new Event('visibilitychange')); }, state);
  await see('hidden'); assert.ok(await d.isHidden('#code'));
  o.later(4 * 60_000); await see('visible');
  await d.waitForSelector('text=asked for a new one');
  assert.notEqual(await d.textContent('#code'), first);
  assert.deepEqual(o.broke, []);
});
for (const [what, block, both] of [
  ['nothing is kept', () => { const set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (this === window.localStorage) throw new Error('full'); return set.call(this, k, v); }; }, false],
  ['storage is blocked', () => { for (const n of ['localStorage', 'sessionStorage']) Object.defineProperty(window, n, { configurable: true, get() { throw new DOMException('blocked', 'SecurityError'); } }); }, true],
]) test(`where ${what}: the page says it must ask again, and the key is never in the address`, opts, async (t) => {
  const o = await office(t); await o.turnOn();
  // the block stands in the device's browser before any script of the page
  const d = await o.open(block), urls = []; d.on('framenavigated', (f) => urls.push(f.url()));
  await d.goto(`http://${o.at}/join`); await d.click('#go'); await d.waitForSelector('#code:not([hidden])');
  await o.computer.locator('#dv-ask .dv-yes').waitFor(); await o.computer.waitForTimeout(1200); await o.computer.click('#dv-ask .dv-yes');
  await d.waitForSelector('text=ask again next time'); await d.click('#go');
  await d.waitForSelector('#floor svg', { state: 'attached' });
  assert.ok(urls.every((u) => !/[0-9a-f]{48}/.test(u)), urls.join(' '));
  assert.ok(both || await d.evaluate(() => !localStorage.getItem('office-device')));
  assert.deepEqual(o.broke, []);
});
test('the "For you" page of a device that is taken out stops and wipes', opts, async (t) => {
  const o = await office(t); await o.turnOn();
  put(path.join(o.p.project, '.office/pages/report.html'), '<title>Report</title><p>hello</p>');
  const d = await o.open(); await d.goto(`http://${o.at}/join`); await d.click('#go'); await d.waitForSelector('#code:not([hidden])');
  const c = o.computer; await c.locator('#dv-ask .dv-yes').waitFor(); await c.waitForTimeout(1200); await c.click('#dv-ask .dv-yes');
  await d.waitForSelector('#floor svg', { state: 'attached' });
  const url = await d.evaluate(() => fetch('/pages.json', { headers: { 'x-office-key': sessionStorage.getItem('office-key') } }).then((r) => r.json()).then((j) => j.pages[0].url));
  await d.goto(`http://${o.at}${url}`); await d.waitForSelector('iframe');
  await c.click('#dv-ask button:text-is("Close")'); await c.click(o.devices);
  const out = c.locator('#dv-list li button'); await out.click(); await out.click();
  await d.waitForURL(`http://${o.at}/join`);
  assert.deepEqual(await d.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0]);
  assert.deepEqual(o.broke, []);
});
