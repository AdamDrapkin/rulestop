// Papers on a desk: only for what really ended there today, the latest on top and opening what it stands for, gone once
// looked at. The browser part runs only when OFFICE_PLAYWRIGHT names a Playwright. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, run, mainLog, session, end } from './make.mjs';

// the word Claude Code writes beside a step that was refused, as the reader knows it
const KIND = fs.readFileSync(new URL('../src/readers/claude-code.mjs', import.meta.url), 'utf8').match(/DENIED = \[\s*'([^']+)'/)[1];
function office() {
  const p = makeProject(3); session(p); mainLog(p);
  run(p, 'helper-1', { id: 'old', title: 'writing the order page', ageSec: 120 }); end(p, 'old');
  run(p, 'helper-1', { id: 'new', title: 'checking the prices', ageSec: 30 });
  const file = path.join(p.records, 'sess1', 'subagents', 'agent-new.jsonl');
  fs.appendFileSync(file, JSON.stringify({ type: 'user', toolDenialKind: KIND, message: { content: [{ type: 'tool_result', is_error: true, content: 'refused' }] } }) + '\n');
  end(p, 'new'); run(p, 'helper-2', { id: 'busy' });
  return p;
}
const of = (svg, agent) => svg.split(`data-agent-id="${agent}"`)[1].split('data-agent-id=')[0];
const papers = (s) => [...s.matchAll(/data-paper="([^"]+)"( data-refused)?/g)].map((m) => [m[1], !!m[2]]);

test('a paper for each job that ended on that desk today, the latest last and so on top; none for anyone else', () => {
  const p = office(), d = snapshot({ project: p.project, home: p.home });
  assert.deepEqual(papers(of(d.floor.svg, 'helper-1')), [['d:agent-old', false], ['d:agent-new', true]]);
  for (const a of ['helper-2', 'helper-3']) assert.deepEqual(papers(of(d.floor.svg, a)), []);
  assert.match(of(d.floor.svg, 'helper-1'), /data-paper="d:agent-new" data-refused data-card="d:agent-new"[^>]*aria-label="Checking the prices: finished, one step was refused"/);
  assert.match(d.cards['d:agent-new'], /Checking the prices/);
  assert.doesNotMatch(snapshot({ project: p.project, home: p.home, now: Date.now() + 48 * 3600e3 }).floor.svg, /data-paper/);
});

const lib = process.env.OFFICE_PLAYWRIGHT;
test('the top paper opens what it stands for, and is then gone, also after a reload', { skip: !lib, timeout: 60e3 }, async (t) => {
  const p = office(); sayYes(p.project);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const page = await chrome.newPage({ viewport: { width: 1440, height: 900 } }); page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.click('#floor [data-paper="d:agent-new"]');
  await page.waitForSelector('#pop:not([hidden])');
  assert.match(await page.textContent('#pop'), /Checking the prices/);
  assert.equal(await page.locator('#floor [data-paper="d:agent-new"]').count(), 0);
  assert.equal(await page.locator('#floor [data-paper="d:agent-old"]').count(), 1);
  await page.reload(); await page.waitForSelector('#floor [data-paper="d:agent-old"]');
  assert.equal(await page.locator('#floor [data-paper="d:agent-new"]').count(), 0);
});

test('the desk’s card lists its papers, and the README says at most four', () => {
  const p = office(), d = snapshot({ project: p.project, home: p.home });
  const card = d.cards[d.desks['helper-1']];
  assert.match(card, /Papers on this desk<\/dt>/);
  for (const id of ['d:agent-new', 'd:agent-old']) assert.ok(card.includes(`data-card="${id}" tabindex="0" role="button"`), id);
  assert.match(fs.readFileSync(new URL('../README.md', import.meta.url), 'utf8'), /at most four papers/i);
});

test('at 390 a paper can be opened from its desk’s card, by a target of 24 by 24 that nothing covers', { skip: !lib, timeout: 60e3 }, async (t) => {
  const p = office(); sayYes(p.project);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch();
  t.after(() => chrome.close());
  const page = await chrome.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true }); page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor [data-paper]', { state: 'attached' });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#floor`);
  await page.waitForTimeout(800);
  await page.locator('#floor [data-agent-id="helper-1"] .scr').click();
  const row = page.locator('#pop li[data-card="d:agent-new"]');
  await row.scrollIntoViewIfNeeded();
  const box = await row.boundingBox();
  assert.ok(box.width >= 24 && box.height >= 24, JSON.stringify(box));
  for (const [x, y] of [[1, 1], [box.width - 1, box.height - 1], [box.width / 2, box.height / 2]])
    assert.ok(await row.evaluate((e, at) => e.contains(document.elementFromPoint(...at)), [box.x + x, box.y + y]), 'covered');
  await row.click();
  assert.match(await page.textContent('#pop'), /Checking the prices/);
  assert.equal(await page.locator('#floor [data-paper="d:agent-new"]').count(), 0);
});
