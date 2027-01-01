// The owner's choice in a browser: the figure changes as they choose. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { ownerLook } from '../src/looks.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

for (const [width, height] of [[1440, 900], [390, 844]]) {
  test(`the owner chooses at ${width}, sees the figure at once, and can come back to it`, skip, async (t) => {
    browser ||= await (await import(lib)).default.chromium.launch();
    const p = makeProject(3); session(p); mainLog(p); run(p, 'helper-1');
    const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
    t.after(() => { srv.close(); srv.closeAllConnections(); });
    const context = await browser.newContext({ viewport: { width, height } }), page = await context.newPage(), errors = [];
    t.after(() => context.close());
    page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${keyOf(p.project)}`);
    for (const a of ['next', 'yes', 'skipwork', 'skipsee', 'open']) await page.click(`#box [data-a="${a}"]`);
    await page.click('#youfold > summary');
    await page.waitForSelector('#youq .youfig .owner');
    const figure = () => page.$eval('#youq .youfig', (e) => e.innerHTML), plain = await figure();
    await page.click('#youq [data-body="woman"]');
    await page.waitForSelector('#youq [data-part="skin"]');
    await page.click('#youq [data-part="skin"] >> nth=5');
    await page.selectOption('#youq select[data-part="cloth"]', 'blazer');
    await page.waitForFunction(() => document.querySelector('#youq .youfig [data-cloth], #youq select[data-part="cloth"]').value === 'blazer');
    await page.click('#youq [data-part="shirt"] >> nth=2');
    await page.waitForFunction(() => document.querySelector('#youq [data-part="shirt"]:nth-child(3)').getAttribute('aria-pressed') === 'true');
    assert.notEqual(await figure(), plain);
    const look = ownerLook();
    assert.equal(look.body, 'woman'); assert.equal(look.style, 'long'); assert.equal(look.cloth, 'blazer');
    assert.ok((await figure()).includes(look.shirt) && (await figure()).includes(look.skin));
    const small = await page.$$eval('#youq :is(button,select)', (l) => l.filter((e) => e.getBoundingClientRect().height < 44 || e.getBoundingClientRect().right > innerWidth).length);
    assert.equal(small, 0);
    await page.evaluate(() => document.activeElement.blur());
    // the guide's pointer slides to its button: not photographed on the way
    if (shots) await page.waitForTimeout(600);
    if (shots) await page.screenshot({ path: `${shots}/choice-${width}.png`, fullPage: true });
    await page.click('#youq [data-you="ok"]');
    await page.waitForSelector('#youq', { state: 'hidden' });
    // from the office, later
    await page.click('#box [data-a="done"]');
    await page.waitForURL((u) => u.pathname === '/');
    await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#you`);
    await page.waitForSelector('#youq [data-you="skip"]');
    await page.click('#youq [data-you="skip"]');
    await page.waitForURL((u) => u.pathname === '/');
    assert.equal(ownerLook(), null);
    assert.deepEqual(errors, []);
  });
}
