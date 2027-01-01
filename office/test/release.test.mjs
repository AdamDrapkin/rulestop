// What a stranger meets first: the welcome's people are the office's people, a question is not "working",
// nothing typed is lost, and each state has one shape and one word.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { welcome } from '../src/onboarding.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, asked, fail, halt, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
const guide = (p) => welcome({ project: p.project, home: p.home, look: () => snapshot({ project: p.project, home: p.home, everyoneIn: true }), past: () => {} });
const through = (g) => { for (const a of ['next', 'yes', 'open']) g.act({ a }); g.act({ a: 'done' }); };
const drawn = (d, k) => d.floor.svg.match(new RegExp(`data-agent-id="${k}" data-state="(\\w+)"`))?.[1];

test('for the first minutes of a new office whoever has no work sits there, not working; later the chair empties', () => {
  const p = makeProject(2); session(p); mainLog(p); through(guide(p));
  const now = Date.now(), d = snapshot({ project: p.project, home: p.home, now });
  assert.equal(drawn(d, 'helper-1'), 'idle');
  assert.ok(!d.lists.running.some((r) => r.card === 'p:helper-1'), 'not listed as working');
  assert.equal(drawn(snapshot({ project: p.project, home: p.home, now: now + 11 * 60e3 }), 'helper-1'), 'done');
  assert.ok(fs.readFileSync(new URL('../src/welcome-script.js', import.meta.url), 'utf8').includes('for the first 10 minutes'));
});
test('a project that never had the welcome shows the empty chair at once', () => {
  const p = makeProject(1); session(p); mainLog(p);
  assert.equal(drawn(snapshot({ project: p.project, home: p.home }), 'helper-1'), 'done');
});
test('a main session that asks is not working: not under Running now, not counted, and its room says it needs you', () => {
  const p = makeProject(1); session(p); asked(p); run(p, 'helper-1');
  const d = snapshot({ project: p.project, home: p.home });
  assert.deepEqual(d.lists.running.map((r) => r.card), ['p:helper-1']);
  assert.match(d.said, /^1 thing waits for you\. 1 agent working\./);
  const chip = d.floor.tags.match(/<span class="tag rt" data-room="lead"[^>]*>(.*?)<\/span>Lead/)?.[1] || d.floor.tags.match(/<span class="tag rt" data-room="lead".{0,200}/)[0];
  assert.match(chip, /class="s need" role="img" aria-label="Needs you"/);
  assert.doesNotMatch(chip, /class="s work"/);
});
test('no old note after the welcome is left', () => {
  const p = makeProject(1), g = guide(p);
  for (const a of ['next', 'yes', 'open', 'job']) g.act({ a });
  assert.ok(g.view().note);
  g.act({ a: 'done' });
  assert.equal(g.view().note, null);
});
test('one word and one shape for each state: panels, signs, rooms', () => {
  const p = makeProject(4); session(p); asked(p);
  run(p, 'helper-1', { ageSec: 25 * 60 }); run(p, 'helper-2'); run(p, 'helper-3'); fail(p, 'helper-2'); halt(p, 'helper-3');
  const d = snapshot({ project: p.project, home: p.home }), all = d.slab + d.floor.tags;
  assert.doesNotMatch(JSON.stringify([d.slab, d.floor.tags, d.floor.chips, d.lists, d.cards]), /Stuck/);
  assert.match(d.lists.stuck[0].what, /^Silent: /);
  for (const k of ['s need', 's error', 's halt', 's stuck']) assert.ok(all.includes(`class="${k}"`), k);
  assert.match(d.floor.tags, /class="tag at"[^>]*><span class="s need"[^>]*><\/span>Needs you/);
  const css = fs.readFileSync(new URL('../assets/look.css', import.meta.url), 'utf8');
  assert.match(css, /\.s\.need,[^{]*\{[^}]*rotate\(45deg\)/);
  for (const k of ['.s.error', '.s.halt', '.stuck{']) assert.ok(css.includes(k), k);
});
test('with nobody listening the words stay in the box and no button is offered that does nothing', skip, async (t) => {
  const pw = (await import(lib)).default, browser = await pw.chromium.launch();
  const p = makeProject(1); session(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await browser.newPage(); page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${keyOf(p.project)}`);
  for (const a of ['next', 'yes', 'skipwork', 'skipsee', 'open']) await page.click(`[data-a="${a}"]`);
  await page.click('summary[data-fold="looks"]');
  await page.waitForSelector('#words');
  for (const a of ['job', 'claude']) assert.equal(await page.locator(`[data-a="${a}"]`).count(), 0, a);
  assert.equal(await page.locator('[data-k="send"]').count(), 0);
  await page.fill('#words', 'a green cardigan'); await page.press('#words', 'Enter');
  await page.waitForTimeout(1500);
  assert.equal(await page.inputValue('#words'), 'a green cardigan');
});
