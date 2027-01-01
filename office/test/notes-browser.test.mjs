// Writing to Alfred in a real browser, on a phone and a wide screen. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { makeProject, run } from './make.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { sayYes } from '../src/yes.mjs';
import * as notes from '../src/notes.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT;
for (const [width, height, phone] of [[390, 844, true], [1440, 900, false]]) test(`at ${width}: hidden while off; a note, a card and its answer`, { skip: !lib, timeout: 90e3 }, async () => {
  const { chromium } = (await import(lib)).default;
  const p = makeProject(2); run(p, 'helper-1'); sayYes(p.project);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  let browser;
  try {
    browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width, height }, isMobile: phone, hasTouch: phone }), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    const url = `http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`;
    await page.goto(url);
    await page.waitForSelector('#foryou'); await page.waitForTimeout(1500);
    assert.equal(await page.isVisible('#write'), false);
    notes.switchWrite(p.project, true);
    notes.ask(p.project, 'Send the March invoice to the shop today?\nIt is 120 dollars, <b>as agreed</b>.');
    await page.waitForSelector('#write', { state: 'visible' });
    assert.equal(await page.textContent('#write'), 'Write (1)');
    await page.click('#write');
    await page.fill('#notes-box textarea', 'Please ring the shop before ten.');
    await page.click('#notes-box .nt-send');
    await page.waitForSelector('#notes-box .nt-msg');
    assert.match(await page.textContent('#notes-box .nt-msg'), /Waiting\. No chat is looking\. Type \/office/);
    assert.equal(await page.locator('#notes-box .nt-card b').count(), 0, 'words are set as text');
    const fits = await page.evaluate(() => { const r = document.getElementById('notes-box').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; });
    assert.ok(fits, 'the box is inside the screen');
    const shot = async (name) => { if (process.env.OFFICE_SHOTS) await page.screenshot({ path: path.join(process.env.OFFICE_SHOTS, `notes-${width}-${name}.png`) }); };
    await shot('1-waiting');
    await page.click('#notes-box .nt-yes');
    await page.waitForFunction(() => /You answered Yes/.test(document.getElementById('notes-box').textContent));
    notes.mark(p.project, notes.unread(p.project).map((x) => x.id), 'readAt');
    await page.waitForFunction(() => /Your Claude has read it at \d\d:\d\d/.test(document.querySelector('#notes-box .nt-msg').textContent), null, { timeout: 15000 });
    await shot('2-read');
    // a send that never comes back ends, says so and keeps the words
    await page.evaluate(() => { window.OFFICE_SEND_MS = 500; });
    await page.route('**/notes', () => {});
    await page.fill('#notes-box textarea', 'Kept words'); await page.click('#notes-box .nt-send');
    await page.waitForFunction(() => /did not get through/.test(document.getElementById('notes-box').textContent), null, { timeout: 5000 });
    assert.equal(await page.inputValue('#notes-box textarea'), 'Kept words');
    assert.deepEqual(errors, []);
  } finally { await browser?.close(); srv.close(); srv.closeAllConnections(); }
});
