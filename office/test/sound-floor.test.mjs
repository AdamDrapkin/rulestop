// A new floor plays the sound the person put into their office, once. The silent file is written by the test.
// The browser part runs only when OFFICE_PLAYWRIGHT names a Playwright. Every agent is made up.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { wanted, sounds } from '../src/sound.mjs';
import { reset } from '../src/towers.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';

// a tenth of a second of silence
function silent() {
  const n = 800, b = Buffer.alloc(44 + n, 128);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40);
  return b;
}
function office() {
  const p = makeProject(32, () => 'Builds the features'); // a building already: what comes is a floor, not the building
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  fs.mkdirSync(path.join(p.project, '.office/voices'), { recursive: true });
  fs.writeFileSync(path.join(p.project, '.office/voices/floor.wav'), silent());
  session(p); mainLog(p); run(p, 'helper-1'); run(p, 'helper-32');
  return p;
}
const hire = (p) => put(path.join(p.project, '.claude/agents', 'late-1.md'), '---\nname: late-1\ndescription: Builds the features\ntools: Read\n---\nLate.\n');

test('a floor sound alone is enough for the office to offer sound', () => {
  const p = office();
  assert.equal(wanted(p.project), true);
  const s = sounds(p.project);
  assert.equal(s.voices, true);
  assert.deepEqual(s.wrong, []);
});

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 };
let browser;
test.after(() => browser?.close());

async function open(t) {
  browser ||= await (await import(lib)).default.chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  reset();
  const p = office(), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  await page.addInitScript(() => {
    window.played = 0; window.grown = 0;
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...a) { window.played++; return start.apply(this, a); };
    document.addEventListener('office:grew', () => window.grown++);
  });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  await page.waitForSelector('.soundbtn');
  return { p, page, errors };
}
const played = (page) => page.evaluate(() => window.played);
const grew = async (page, p) => { hire(p); await page.waitForFunction(() => window.grown === 1); await page.waitForTimeout(800); };

test('with sound on a new floor plays once: not again for the same floor, and not on loading the page', skip, async (t) => {
  const { p, page, errors } = await open(t);
  await page.locator('.soundbtn').click();
  assert.equal(await played(page), 0, 'nothing on the first load');
  await grew(page, p);
  assert.equal(await played(page), 1);
  await page.evaluate(() => { const t = document.querySelector('#scene .tower'); document.dispatchEvent(new CustomEvent('office:grew', { detail: { id: t.dataset.tower, floors: +t.dataset.floors } })); });
  await page.waitForTimeout(500);
  assert.equal(await played(page), 1, 'the same floor again');
  await page.reload();
  await page.waitForSelector('#scene .tower', { state: 'attached' });
  await page.waitForTimeout(2500);
  assert.equal(await played(page), 0, 'loading a page with a floor just built');
  assert.equal(await page.evaluate(() => window.grown), 0, 'the first drawing tells of no new floor');
  assert.deepEqual(errors, []);
});

test('with sound off nothing plays, and turning it on later does not play the old floor', skip, async (t) => {
  const { p, page, errors } = await open(t);
  await grew(page, p);
  assert.equal(await played(page), 0);
  await page.locator('.soundbtn').click();
  await page.evaluate(() => { const t = document.querySelector('#scene .tower'); document.dispatchEvent(new CustomEvent('office:grew', { detail: { id: t.dataset.tower, floors: +t.dataset.floors } })); });
  await page.waitForTimeout(500);
  assert.equal(await played(page), 0);
  assert.deepEqual(errors, []);
});
