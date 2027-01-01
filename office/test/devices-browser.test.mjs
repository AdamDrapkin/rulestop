// The code page and the computer's yes, in a real browser. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
// OFFICE_PICTURES=<folder> also saves pictures of what is seen at 390 and 1440 wide.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, pictures = process.env.OFFICE_PICTURES;
const SIZES = { 390: { width: 390, height: 844 }, 1440: { width: 1440, height: 900 } };
for (const [wide, viewport] of Object.entries(SIZES)) test(`at ${wide}: a code, a yes at the computer, the device in, then taken out while its page is open`, { skip: !lib, timeout: 90e3 }, async (t) => {
  const p = makeProject(2); session(p); mainLog(p); change(p.project, { name: 'Zebrafinch Plumbing' });
  const srv = await serve({ project: p.project, home: p.home, port: 0 }), at = `127.0.0.1:${srv.address().port}`;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const broke = [], shot = async (page, name) => { if (pictures) await page.screenshot({ path: path.join(pictures, `${name}-${wide}.png`) }); };
  const open = async () => { const c = await chrome.newContext({ viewport }); const page = await c.newPage(); page.setDefaultTimeout(10_000); page.on('pageerror', (e) => broke.push(e.message)); return page; };
  const computer = await open(), device = await open();
  await computer.goto(`http://${at}/#k=${computerKey(p.project)}`);
  const DEVICES = 'button.dv-open:visible, button:text-is("Devices"):visible';
  await computer.waitForSelector(DEVICES);
  await computer.click(DEVICES); await computer.click('#dv-list button:text-is("Turn on")'); await computer.click('#dv-list button:text-is("Close")');
  // the device stands in for a phone: the same server, a browser with no key
  await device.goto(`http://${at}/join`);
  await device.click('#go'); await device.waitForSelector('#code:not([hidden])');
  const code = await device.textContent('#code');
  await computer.waitForSelector('#dv-ask:not([hidden])');
  assert.equal(await computer.textContent('#dv-ask .dv-code'), code);
  assert.ok(!(await device.content()).includes('Zebrafinch'));
  await shot(device, 'code-device'); await shot(computer, 'code-computer');
  await computer.waitForTimeout(1200); await computer.click('#dv-ask .dv-yes');
  await device.waitForSelector('#floor svg', { state: 'attached' });
  assert.equal(new URL(device.url()).search + new URL(device.url()).hash, '', 'no code and no key left in the address');
  assert.ok(await device.evaluate(() => localStorage.getItem('office-device')));
  assert.equal(await device.locator(DEVICES).count(), 0, 'the device is given no list and no yes');
  // a new tab on the same device is still in
  const again = await device.context().newPage(); await again.goto(`http://${at}/`); await again.waitForSelector('#floor svg', { state: 'attached' }); await again.close();
  await computer.click('#dv-ask button:text-is("Close")');
  await computer.click(DEVICES);
  await computer.waitForSelector('#dv-list li');
  await shot(computer, 'devices-list');
  const out = computer.locator('#dv-list li button');
  await computer.waitForSelector('#dv-list li button');
  await out.click(); await out.click();
  await device.waitForURL(`http://${at}/join`);
  await device.waitForSelector('text=taken out');
  assert.deepEqual(await device.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0], 'what it kept is wiped');
  await shot(device, 'taken-out');
  assert.deepEqual(broke, []);
});
