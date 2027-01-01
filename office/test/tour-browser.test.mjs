// The tour in a real page. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';
import { smallBusiness } from './companies.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
async function open(t, width, height, extra = {}) {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(3); session(p); mainLog(p, { last: ['assistant', 'tool_use'] }); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, ...extra }), page = await context.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await context.addInitScript(() => { if (!localStorage.getItem('office-tour')) localStorage.setItem('office-tour', 'start'); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  return { page, errors };
}
const stop = (page) => page.locator('#tour .tour-n').textContent();
const covered = (page) => page.evaluate(() => {
  const c = document.querySelector('#tour .tour-card').getBoundingClientRect();
  const rings = [...document.querySelectorAll('#tour .tour-ring')].map((e) => e.getBoundingClientRect()).filter((r) => r.width);
  return { rings: rings.length, hit: rings.filter((r) => c.left < r.right - 1 && r.left < c.right - 1 && c.top < r.bottom - 1 && r.top < c.bottom - 1).length, off: c.left < 0 || c.top < 0 || c.right > innerWidth + 1 || c.bottom > innerHeight + 1 };
});

for (const [width, height] of [[1440, 900], [390, 844]]) test(`six stops, each pointed at and none covered (${width})`, skip, async (t) => {
  const { page, errors } = await open(t, width, height);
  await page.waitForSelector('#tour');
  for (let i = 1; i <= 6; i++) {
    await page.waitForTimeout(250);
    assert.equal(await stop(page), `${i} of 6`);
    const c = await covered(page);
    assert.ok(c.rings >= 1, 'stop ' + i + ' points at something');
    assert.deepEqual([c.hit, c.off], [0, false], 'stop ' + i);
    if (i === 4 || i === 5) assert.ok(await page.evaluate((word) => {
      const rings = [...document.querySelectorAll('#tour .tour-ring')].map((e) => e.getBoundingClientRect()).filter((r) => r.width);
      return rings.every((r) => [...document.querySelectorAll('button')].some((b) => { const x = b.getBoundingClientRect(); return x.width > 0 && Math.abs(x.left - 4 - r.left) <= 1 && Math.abs(x.top - 4 - r.top) <= 1 && Math.abs(x.width + 8 - r.width) <= 1 && Math.abs(x.height + 8 - r.height) <= 1; })) && [...document.querySelectorAll('button')].some((b) => b.textContent.startsWith(word) && Math.abs(b.getBoundingClientRect().top - 4 - rings[0].top) <= 1);
    }, i === 4 ? 'Dashboard' : 'Alerts'), 'the ring sits on the button at stop ' + i);
    if (process.env.OFFICE_SHOTS) await page.screenshot({ path: `${process.env.OFFICE_SHOTS}/tour-${width}-${i}.png` });
    await page.click('#tour [data-t=next]');
  }
  assert.equal(await page.locator('#tour').count(), 0);
  await page.reload(); await page.waitForSelector('#floor svg'); await page.waitForTimeout(900);
  assert.equal(await page.locator('#tour').count(), 0, 'not again by itself');
  await page.locator('.tour-again:visible').first().click();
  await page.waitForSelector('#tour'); assert.equal(await stop(page), '1 of 6');
  assert.deepEqual(errors, []);
});
test('keyboard: Back, Escape, focus stays inside, nothing behind is pressed', skip, async (t) => {
  const { page, errors } = await open(t, 1440, 900, { reducedMotion: 'reduce' });
  await page.waitForSelector('#tour'); await page.waitForTimeout(200);
  const focus = () => page.evaluate(() => document.activeElement.getAttribute('data-t'));
  assert.equal(await focus(), 'next');
  await page.keyboard.press('Enter'); assert.equal(await stop(page), '2 of 6');
  await page.click('#tour [data-t=back]'); assert.equal(await stop(page), '1 of 6');
  for (let i = 0; i < 6; i++) { await page.keyboard.press('Tab'); assert.ok(await focus(), 'focus left the tour'); }
  await page.mouse.click(1200, 40); await page.mouse.click(60, 40);
  assert.equal(await page.locator('#pop:not([hidden])').count(), 0);
  assert.equal(await page.locator('#tour [role=dialog][aria-modal=true][aria-labelledby]').count(), 1);
  assert.equal(await page.evaluate(() => document.getElementById('top').inert), true);
  assert.equal(await page.evaluate(() => document.getAnimations().filter((a) => a.effect.target.closest?.('#tour')).length), 0);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#tour').count(), 0);
  assert.equal(await page.evaluate(() => [document.getElementById('top').inert, localStorage.getItem('office-tour')].join()), 'false,done');
  assert.deepEqual(errors, []);
});
test('from the welcome: "Go to my office" lands in the tour', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = makeProject(2); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  const press = (a) => page.click(`#box [data-a="${a}"]`);
  for (const a of ['next', 'files', 'yes', 'skipwork', 'skipsee']) await press(a);
  await press('open'); await page.waitForSelector('#office svg'); await press('done');
  await page.waitForSelector('#tour');
  assert.equal(await stop(page), '1 of 6');
});
test('stop 2 sees what waits, and Finish leaves the side panel at its top', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = smallBusiness();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 500 }, reducedMotion: 'reduce' }), page = await context.newPage();
  await context.addInitScript(() => localStorage.setItem('office-tour', 'start'));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#tour'); await page.waitForSelector('#slab #needs');
  await page.click('#tour [data-t=next]');
  assert.match(await page.locator('#tour .tour-words').textContent(), /waits for you shows here/);
  for (let i = 0; i < 4; i++) await page.click('#tour [data-t=next]');
  await page.evaluate(() => { document.getElementById('slab').scrollTop = 120; });
  assert.ok(await page.evaluate(() => document.getElementById('slab').scrollTop) > 0, 'the panel can be scrolled here');
  await page.click('#tour [data-t=next]');
  assert.equal(await page.evaluate(() => document.getElementById('slab').scrollTop), 0);
});

for (const [width, height] of [[1440, 900], [1280, 720], [390, 844]]) test(`Next stays in one place and no card is cut (${width})`, skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(), p = smallBusiness();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' }), page = await context.newPage();
  await context.addInitScript(() => localStorage.setItem('office-tour', 'start'));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#tour'); await page.waitForSelector('#floor svg');
  const at = [];
  for (let i = 1; i <= 6; i++) {
    await page.waitForTimeout(700);
    at.push(await page.evaluate(() => { const n = document.querySelector('#tour [data-t=next]').getBoundingClientRect(), c = document.querySelector('#tour .tour-card'); return { x: Math.round(n.right), y: Math.round(n.bottom), cut: c.scrollHeight - c.clientHeight, top: c.getBoundingClientRect().top }; }));
    assert.equal((await covered(page)).hit, 0, 'covered at stop ' + i);
    await page.click('#tour [data-t=next]');
  }
  assert.deepEqual(at.map((a) => a.cut <= 1 && a.top >= 0), Array(6).fill(true), 'cut: ' + JSON.stringify(at));
  assert.deepEqual([...new Set(at.map((a) => `${a.x},${a.y}`))].length, 1, 'Next moved: ' + JSON.stringify(at));
});
