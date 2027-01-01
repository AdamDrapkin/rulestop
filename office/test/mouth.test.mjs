// The lead's mouth: one still, straight line. It never turns down and never opens.
// The page tests run only when OFFICE_PLAYWRIGHT names a Playwright; OFFICE_SHOTS names a folder for pictures.
import test from 'node:test'; import assert from 'node:assert';
import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { snapshot } from '../src/model.mjs';
import { HEADS, seated } from '../src/people.mjs';
import { makeProject, run, session, mainLog, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, shots = process.env.OFFICE_SHOTS, skip = { skip: !lib, timeout: 90e3 };
const mood = (p) => /<svg id="scene"[^>]* data-mood="(\w+)"/.exec(snapshot(p).floor.svg)?.[1];
const ticket = (status, title) => `Status: ${status}\nOwner: helper-1\nBlocked by: none\n\n## Goal\n${title}\n`;
const quiet = (n = 2) => { const p = makeProject(n); session(p); mainLog(p, { last: ['assistant', 'tool_use'] }); return p; };

test('calm: the lead has one mouth, a straight line, no grin or flat mouth under it, over any look', () => {
  const p = quiet();
  assert.equal(mood(p), 'calm');
  assert.equal(snapshot(p).floor.svg.match(/class="mouth"/g).length, 1, 'only the lead');
  const draw = (L) => seated(0, 0, L, { working: true, hands: [[1, 1], [2, 2]], n: 1 }).body;
  const out = draw({ ...HEADS.lead, grin: true, flat: true, beard: true, tache: true, mouth: true });
  assert.match(out, /class="m-calm" d="M-3\.9,4\.6 h4\.8"/);
  assert.ok(!/m-down|m-open/.test(out), 'it never turns down and never opens');
  assert.ok(!out.includes('#7a3a30'), 'the look\'s own mouth is left out');
  assert.ok(out.indexOf('class="mouth"') > out.indexOf('#9a9ea8'), 'over the moustache');
  assert.ok(!draw(HEADS.planning).includes('class="mouth"'));
});

test('down: a failed or blocked ticket, a silent helper', () => {
  for (const status of ['failed', 'blocked']) {
    const p = quiet(); put(path.join(p.project, 'tickets/01-a.md'), ticket(status, 'Count the compost'));
    assert.equal(mood(p), 'down', status);
  }
  const p = quiet(); run(p, 'helper-1', { ageSec: 3 * 3600 });
  assert.ok(snapshot(p).lists.stuck.length, 'somebody is silent');
  assert.equal(mood(p), 'down');
});

// a plane needs a helper's note and the call that started it
const order = (p, n) => { run(p, 'helper-' + n);
  put(path.join(p.records, 'sess1/subagents', `agent-helper-${n}.meta.json`), JSON.stringify({ agentType: 'helper-' + n, description: 'a job', toolUseId: 't' + n }));
  fs.appendFileSync(path.join(p.records, 'sess1.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't' + n, name: 'Task', input: {} }] } }) + '\n'); };
const seen = (page) => page.evaluate(() => [...document.querySelectorAll('#scene .mouth path')].filter((e) => getComputedStyle(e).display !== 'none').map((e) => e.getAttribute('class')).join());
async function open(t, p, width, height) {
  const browser = await (await import(lib)).default.chromium.launch(), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await (await browser.newContext({ viewport: { width, height } })).newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg #walkers', { state: 'attached' });
  await page.waitForTimeout(2000);
  return { page, errors };
}

for (const still of [false, true]) test(`still and straight while the lead's plane is under way${still ? ', the same with less motion' : ''}`, skip, async (t) => {
  const p = quiet(); order(p, 1);
  const { page, errors } = await open(t, p, 1440, 900);
  if (still) await page.emulateMedia({ reducedMotion: 'reduce' });
  assert.equal(await seen(page), 'm-calm');
  order(p, 2);
  if (still) await page.waitForTimeout(1200), assert.equal(await page.locator('.plane').count(), 0, 'nothing flies');
  else await page.waitForSelector('.plane', { state: 'attached', timeout: 8000 });
  assert.equal(await seen(page), 'm-calm', 'the mouth stays shut and straight while the plane is under way');
  // a word between two others is not the lead's
  await page.evaluate(() => OfficePlanes.take([{ id: 'x', age: 0, from: { agent: 'helper-1', run: 'helper-1' }, to: { agent: 'helper-2', run: 'helper-2' }, colour: '#000000' }]));
  await page.waitForTimeout(400);
  assert.equal(await seen(page), 'm-calm');
  assert.deepEqual(errors, []);
});

for (const [width, height] of [[1440, 900], [390, 844]]) test(`one straight mouth on the page, whatever happens (${width})`, skip, async (t) => {
  const p = quiet(); order(p, 1);
  const { page, errors } = await open(t, p, width, height);
  const picture = async (name) => {
    if (!shots) return;
    await page.screenshot({ path: path.join(shots, `${name}-${width}-far.png`) });
    // near: the view box is drawn in round the lead's head, then put back
    const was = await page.evaluate(() => { const s = document.querySelector('#scene'), v = s.getAttribute('viewBox');
      if (s.hasAttribute('data-far')) { s.dataset.was = '1'; delete s.dataset.far; } // a phone's far view hides the people
      const r = s.querySelector('.mouth').closest('.hd').getBoundingClientRect(), c = new DOMPoint(r.x + r.width / 2, r.y + r.height / 2).matrixTransform(s.getScreenCTM().inverse());
      s.setAttribute('viewBox', `${c.x - 45} ${c.y - 40} 90 90`); return v; });
    await page.locator('#floor').screenshot({ path: path.join(shots, `${name}-${width}-near.png`), style: '.tag, .fs, .chips { display: none !important }' });
    await page.evaluate((v) => { const s = document.querySelector('#scene'); s.setAttribute('viewBox', v); if (s.dataset.was) s.dataset.far = ''; }, was);
  };
  assert.equal(await seen(page), 'm-calm'); await picture('calm');
  order(p, 2); await page.waitForSelector('.plane', { state: 'attached', timeout: 8000 });
  assert.equal(await seen(page), 'm-calm'); await picture('sending');
  put(path.join(p.project, 'tickets/01-a.md'), ticket('failed', 'Count the compost'));
  await page.waitForFunction(() => document.querySelector('#scene').dataset.mood === 'down');
  assert.equal(await seen(page), 'm-calm', 'never sad'); await picture('failed');
  assert.deepEqual(errors, []);
});
