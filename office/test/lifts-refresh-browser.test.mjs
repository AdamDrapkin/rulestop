// New data that comes in the middle of a ride waits until the car stands, and then the newest is drawn, once.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. Every agent is made up.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { reset } from '../src/towers.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
let browser;
test.after(() => browser?.close());

// a building of 113 people, opened on its top floor
async function open(t) {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const p = makeProject(113, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  await page.locator('#scene .tower .storey').first().click();
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    const floor = document.querySelector('#floor');
    // the building's data under a new name, as a refresh of the drawing would bring it
    window.send = (name) => {
      const tower = floor.querySelector('.tower');
      tower.dataset.inside = JSON.stringify({ ...JSON.parse(tower.dataset.inside), name });
      floor.append(document.createComment('new data'));
    };
    window.drawnNames = []; // one entry for each time the inside is drawn anew
    const h2 = document.querySelector('#inside h2');
    new MutationObserver(() => window.drawnNames.push(h2.textContent)).observe(h2, { childList: true });
  });
  return { page, errors };
}
const hold = async (page) => { await page.locator('#inside .tin-down').hover(); await page.mouse.down(); };
const drawn = (page) => page.evaluate(() => window.drawnNames);

test('new data during a held ride waits for the car to stand and is drawn once', skip, async (t) => {
  const { page, errors } = await open(t);
  await hold(page);
  await page.waitForSelector('#inside.flying');
  const at = () => page.evaluate(() => document.querySelector('#inside .tin-scroll').scrollTop);
  const before = await at();
  await page.evaluate(() => { window.send('First'); });
  await page.evaluate(() => { window.send('Second'); });
  await page.waitForTimeout(400);
  assert.deepEqual(await drawn(page), []);
  assert.equal(await page.locator('#inside.flying').count(), 1, 'still riding');
  assert.ok(await at() > before, 'the car goes on');
  await page.mouse.up();
  await page.waitForFunction(() => window.drawnNames.length > 0);
  assert.equal(await page.locator('#inside.flying').count(), 0);
  await page.waitForTimeout(1000);
  assert.deepEqual(await drawn(page), ['Second']);
  assert.deepEqual(errors, []);
});

test('new data right after the button goes down does not end the hold', skip, async (t) => {
  const { page, errors } = await open(t);
  await hold(page);
  await page.evaluate(() => window.send('Early'));
  await page.waitForSelector('#inside.flying', { timeout: 3000 });
  await page.waitForTimeout(300);
  assert.deepEqual(await drawn(page), []);
  await page.mouse.up();
  await page.waitForFunction(() => window.drawnNames.length > 0);
  assert.deepEqual(await drawn(page), ['Early']);
  assert.deepEqual(errors, []);
});

test('new data during a ride to a floor picked in the list waits until the car stands', skip, async (t) => {
  const { page, errors } = await open(t);
  await page.locator('#inside nav [data-floor="1"]').click();
  await page.waitForSelector('#inside.flying');
  const drawnMidRide = await page.evaluate(async () => {
    window.send('Meanwhile');
    await new Promise((done) => setTimeout(done, 30));
    return document.querySelector('#inside.flying') ? window.drawnNames.length : 'the ride was over before the look';
  });
  assert.equal(drawnMidRide, 0);
  await page.waitForFunction(() => window.drawnNames.length > 0);
  await page.waitForTimeout(1000);
  assert.deepEqual(await drawn(page), ['Meanwhile']);
  assert.deepEqual(errors, []);
});

test('new data while the car arrives with someone new waits until it stands', skip, async (t) => {
  const { page, errors } = await open(t);
  // one more person works here: the floor is drawn and the car comes with its doors shut
  await page.evaluate(() => {
    const tower = document.querySelector('#floor .tower'), data = JSON.parse(tower.dataset.inside);
    tower.dataset.inside = JSON.stringify({ ...data, members: [...data.members, data.members[0]] });
    document.querySelector('#floor').append(document.createComment('one more'));
  });
  await page.waitForSelector('#inside .tin-slot.riding');
  const kept = await page.evaluate(async () => {
    const slot = document.querySelector('#inside .tin-slot.riding'), before = window.drawnNames.length;
    window.send('Meanwhile');
    await new Promise((done) => setTimeout(done, 50));
    return { there: slot.isConnected, riding: slot.classList.contains('riding'), drawnSince: window.drawnNames.length - before };
  });
  assert.deepEqual(kept, { there: true, riding: true, drawnSince: 0 });
  await page.waitForFunction(() => window.drawnNames.includes('Meanwhile'));
  assert.deepEqual(errors, []);
});
