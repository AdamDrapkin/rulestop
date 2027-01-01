// Every movement of a building is seen and heard: built, a floor added, a floor taken away, the skyscraper and the lift.
// The sound files are silent and written by the test; each has its own length, so a test can tell which one played.
// The browser part runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS: a folder for pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { wanted } from '../src/sound.mjs';
import { drawFloor, reset } from '../src/towers.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';

const PLACES = ['building', 'floor', 'floor-away', 'skyscraper', 'lift-start', 'lift-ride', 'lift-arrive', 'lift-call'];
const HOUR = 3600000, T0 = 1_800_000_000_000;
const member = (i) => ({ key: `f-${i}`, who: `Agent ${i}`, says: 'Writing', state: i % 2 ? 'idle' : 'working', tag: 'Page' });
const room = (n) => ({ id: 'forms', kind: 'building', name: 'Forms', color: '#4a7fb5', gx: 0, gy: 1, raised: false, stuck: false, members: Array.from({ length: n }, (_, i) => member(i)) });
const draw = (n, at) => drawFloor({ rooms: [room(n)], built: at });
const count = (s, re) => (s.match(re) || []).length;

test('a floor taken away after its quiet hour lifts off, and is gone the next time', () => {
  reset(); draw(33, T0); draw(32, T0 + 1000);
  const fresh = draw(32, T0 + HOUR + 2000);
  assert.match(fresh.svg, /data-shrank="\d+"/);
  assert.equal(count(fresh.svg, /class="tower-away"/g), 1);
  assert.equal(count(fresh.svg, /class="storey[ "]/g), 2);
  const after = draw(32, T0 + HOUR + 20000);
  assert.doesNotMatch(after.svg, /tower-away|data-shrank/);
});

test('the last extra floor lifts off and the open office is back', () => {
  reset(); draw(17, T0); draw(16, T0 + 1000);
  const fresh = draw(16, T0 + HOUR + 2000);
  assert.equal(count(fresh.svg, /class="tower-away"/g), 1);
  assert.match(fresh.svg, /data-floors="1"/);
  assert.doesNotMatch(draw(16, T0 + HOUR + 20000).svg, /class="tower"/);
});

test('the seventh floor makes a skyscraper: its crown rises and its mast grows, once', () => {
  reset(); draw(96, T0);
  const { svg, css } = draw(97, T0 + 1000);
  assert.equal(count(svg, /class="tower-crown"/g), 1);
  assert.equal(count(svg, /class="tower-mast"/g), 1);
  assert.doesNotMatch(draw(113, T0 + 2000).svg, /tower-crown|tower-mast/, 'an eighth floor is only a floor');
  const calm = css.slice(css.indexOf('prefers-reduced-motion'));
  assert.match(calm, /\.tower-crown/);
  assert.match(calm, /\.tower-away\{display:none\}/);
});

test('any one of the eight sounds is enough for the office to offer sound', () => {
  for (const place of PLACES) {
    const p = makeProject(1);
    put(path.join(p.project, '.office/voices', `${place}.ogg`), 'x');
    assert.equal(wanted(p.project), true, place);
  }
});

// k tenths of a second of silence
function silent(k) {
  const n = 800 * k, b = Buffer.alloc(44 + n, 128);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40);
  return b;
}

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

// the server's clock can be moved on, for the quiet hour
const real = Date.now;
let ahead = 0;
Date.now = () => real() + ahead;

async function open(t, people, { width = 1440, sound = true, ...more } = {}) {
  browser ||= await (await import(lib)).default.chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  reset(); ahead = 0;
  const p = makeProject(people, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  fs.mkdirSync(path.join(p.project, '.office/voices'), { recursive: true });
  PLACES.forEach((place, i) => fs.writeFileSync(path.join(p.project, '.office/voices', `${place}.wav`), silent(i + 1)));
  session(p); mainLog(p); run(p, 'helper-1'); run(p, `helper-${people}`);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600, ...more }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  t.after(async () => { ahead = 0; await context.close(); });
  page.setDefaultTimeout(15000);
  await page.addInitScript((places) => {
    window.heard = []; window.stopped = [];
    const { start, stop } = AudioBufferSourceNode.prototype, name = (s) => places[Math.round(s.buffer.duration * 10) - 1];
    AudioBufferSourceNode.prototype.start = function (...a) { window.heard.push(name(this)); return start.apply(this, a); };
    AudioBufferSourceNode.prototype.stop = function (...a) { window.stopped.push(name(this)); return stop.apply(this, a); };
  }, PLACES);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector(people > 16 ? '#scene .tower' : '#scene .plate', { state: 'attached' });
  await page.waitForSelector('.soundbtn');
  if (sound) await page.locator('.soundbtn').click();
  await page.waitForTimeout(1500);
  assert.deepEqual(await heard(page), [], 'nothing on the first load');
  return { p, page, errors };
}
const heard = (page) => page.evaluate(() => window.heard);
const hire = (p, n) => put(path.join(p.project, '.claude/agents', `helper-${n}.md`), `---\nname: helper-${n}\ndescription: Builds the features\ntools: Read\n---\nOne more.\n`);
const fire = (p, n) => fs.rmSync(path.join(p.project, '.claude/agents', `helper-${n}.md`));
// a picture from the middle of a movement; on a phone the floor is its own view
async function middle(page, selector, name, wait) {
  await page.waitForSelector(selector, { state: 'attached' });
  await page.waitForTimeout(wait);
  if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) });
}
const toFloor = async (page) => { if (page.viewportSize().width < 600) { await page.locator('#toFloor').click(); await page.waitForTimeout(1200); } };
const settled = (page) => page.waitForTimeout(3500);

for (const width of [1440, 390]) {
  test(`an office becomes a building: one building sound, ${width} wide`, skip, async (t) => {
    const { p, page, errors } = await open(t, 16, { width });
    await toFloor(page);
    hire(p, 17);
    await middle(page, '#scene .tower[data-grew]', `built-${width}`, 450);
    await settled(page);
    assert.deepEqual(await heard(page), ['building']);
    assert.deepEqual(errors, []);
  });

  test(`a floor is added: one floor sound, not the lift on top of it, ${width} wide`, skip, async (t) => {
    const { p, page, errors } = await open(t, 32, { width });
    await toFloor(page);
    hire(p, 33);
    await middle(page, '#scene .tower[data-grew]', `floor-added-${width}`, 450);
    await settled(page);
    assert.deepEqual(await heard(page), ['floor']);
    assert.deepEqual(errors, []);
  });

  test(`a floor is taken away, later built again: each heard once, ${width} wide`, skip, async (t) => {
    const { p, page, errors } = await open(t, 33, { width });
    await toFloor(page);
    fire(p, 2);
    await settled(page); // the quiet hour starts; the lift takes them down
    await page.evaluate(() => { window.heard = []; });
    ahead = HOUR + 1000;
    await middle(page, '#scene .tower[data-shrank]', `floor-away-${width}`, 600);
    await settled(page);
    assert.deepEqual(await heard(page), ['floor-away']);
    hire(p, 2);
    await settled(page);
    assert.deepEqual(await heard(page), ['floor-away', 'floor']);
    assert.deepEqual(errors, []);
  });

  test(`the seventh floor: one skyscraper sound, ${width} wide`, skip, async (t) => {
    const { p, page, errors } = await open(t, 96, { width });
    await toFloor(page);
    hire(p, 97);
    await middle(page, '#scene .tower[data-kind="skyscraper"][data-grew]', `skyscraper-${width}`, 1200);
    await settled(page);
    assert.deepEqual(await heard(page), ['skyscraper']);
    assert.deepEqual(errors, []);
  });

  test(`the lift outside: called, rides until it lands, arrival, ${width} wide`, skip, async (t) => {
    const { p, page, errors } = await open(t, 40, { width });
    await toFloor(page);
    hire(p, 41);
    await page.waitForFunction(() => window.heard.length >= 1);
    if (shots) { await page.waitForTimeout(500); await page.screenshot({ path: path.join(shots, `lift-outside-${width}.png`) }); }
    await page.waitForFunction(() => window.heard.length >= 3, null, { timeout: 30000 });
    await settled(page);
    assert.deepEqual(await heard(page), ['lift-call', 'lift-ride', 'lift-arrive']);
    assert.deepEqual(await page.evaluate(() => window.stopped), ['lift-ride']);
    assert.deepEqual(errors, []);
  });

  test(`the lift inside: held, it starts, rides and arrives once, ${width} wide`, skip, async (t) => {
    const { page, errors } = await open(t, 150, { width });
    if (width < 600) { await toFloor(page); await page.locator('.chips [data-enter]').click(); } else await page.locator('#scene .tower .storey').first().click();
    await page.waitForSelector('#inside:not([hidden]) .floorplate');
    await page.keyboard.press('End');
    await page.waitForTimeout(2500);
    await page.evaluate(() => { window.heard = []; window.stopped = []; });
    await page.keyboard.down('ArrowUp');
    await page.waitForTimeout(1500);
    if (shots) await page.screenshot({ path: path.join(shots, `lift-inside-${width}.png`) });
    await page.keyboard.up('ArrowUp');
    await settled(page);
    assert.deepEqual(await heard(page), ['lift-start', 'lift-ride', 'lift-arrive']);
    assert.deepEqual(await page.evaluate(() => window.stopped), ['lift-ride']);
    assert.deepEqual(errors, []);
  });
}

test('with sound off no movement is heard', skip, async (t) => {
  const { p, page, errors } = await open(t, 40, { sound: false });
  hire(p, 41);
  await settled(page);
  hire(p, 49);
  for (let n = 42; n < 49; n++) hire(p, n);
  await settled(page);
  assert.deepEqual(await heard(page), []);
  assert.deepEqual(errors, []);
});

test('with less motion the lift does not ride and is not heard; a new floor is simply there, and heard', skip, async (t) => {
  const { p, page, errors } = await open(t, 32, { reducedMotion: 'reduce' });
  hire(p, 33);
  await settled(page);
  assert.deepEqual(await heard(page), ['floor']);
  assert.equal(await page.evaluate(() => [...document.querySelectorAll('#scene .tower *')].reduce((n, e) => n + e.getAnimations().length, 0)), 0);
  hire(p, 34);
  await settled(page);
  assert.deepEqual(await heard(page), ['floor']);
  assert.deepEqual(errors, []);
});

test('an elevator that is called and sets off in one moment: the ping, then the ride, then the arrival', skip, async (t) => {
  const { page, errors } = await open(t, 40);
  const tell = (phase) => page.evaluate((phase) => document.dispatchEvent(new CustomEvent('office:lift', { detail: { phase } })), phase);
  await tell('call'); await tell('start');
  await page.waitForTimeout(1500);
  await tell('arrive');
  await page.waitForTimeout(800);
  assert.deepEqual(await heard(page), ['lift-call', 'lift-ride', 'lift-arrive']);
  assert.deepEqual(errors, []);
});
