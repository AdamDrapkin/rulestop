// The first start of two small made-up businesses, by presses only: a plumber with 4 agents who says no to everything it
// can, and a shop with 12 who picks its own place, figure, name, card and rooms. Then a second start of the same office.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright. OFFICE_SHOTS names a folder for the pictures.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { make, wake } from '../examples/company.mjs';
import { serve, computerKey } from '../src/server.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 170e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
const temp = (name) => fs.mkdtempSync(path.join(os.tmpdir(), `first-${name}-`));
// nothing of the person who runs this is read or written
process.env.RULESTOP_MEMORY = temp('memory'); delete process.env.CLAUDE_CONFIG_DIR; delete process.env.CODEX_HOME;

// A new business folder: the agents and their records as made, and nothing of the office's own.
function business(kind, agents, seed) {
  const made = make({ agents, kind, seed, out: temp(kind) });
  fs.rmSync(path.join(made.project, '.office'), { recursive: true });
  wake(made);
  return made;
}
async function start(t, made, width) {
  let srv = await serve({ project: made.project, home: made.home, port: 0, welcome: true });
  const port = srv.address().port, url = `http://127.0.0.1:${port}`, key = computerKey(made.project);
  // registered before the browser is asked for, so the server is closed when it cannot start
  let context;
  const stop = () => { srv.close(); srv.closeAllConnections(); };
  t.after(async () => { await context?.close(); stop(); });
  browser ||= await (await import(lib)).default.chromium.launch();
  context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600, isMobile: width < 600 });
  const page = await context.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.setDefaultTimeout(10000);
  const restart = async () => { stop(); srv = await serve({ project: made.project, home: made.home, port, welcome: true }); };
  const shot = async (name) => { if (shots) { await page.waitForTimeout(500); await page.screenshot({ path: path.join(shots, `first-${made.company.kind}-${width}-${name}.png`), fullPage: true }); } };
  await page.goto(`${url}/welcome#k=${key}`);
  return { page, errors, restart, shot, url, key };
}
const kept = (made, file) => JSON.parse(fs.readFileSync(path.join(made.project, '.office', file), 'utf8'));
const text = (page, sel = 'body') => page.locator(sel).innerText();
const press = async (page, sel, then) => { await page.click(sel); if (then) await page.waitForSelector(then, { state: 'visible' }); };
// the welcome keeps the longer choices folded away: press a fold's own line open, once
const unfold = async (page, ...folds) => { for (const f of folds) { const line = f.startsWith('#') ? `${f} > summary` : `summary[data-fold=${f}]`; await page.waitForSelector(line); if (!(await page.$eval(line, (s) => s.parentNode.open))) await page.click(line); } };
const gone = (page, sel) => page.waitForSelector(sel, { state: 'detached' });

// the room signs of the floor, as { name: how many at its desks }
const signs = (page) => page.evaluate(() => Object.fromEntries([...document.querySelectorAll('#tags .tag.rt')].map((e) => e.textContent.trim().match(/^(.*?)\s*(\d+)$/)).filter(Boolean).map((m) => [m[1], +m[2]])));
// what the made records hold, as the dashboard counts it
function counted(made) {
  const { tickets, jobs } = made.company, n = (l, f) => l.filter(f).length;
  return {
    working: 1 + n(jobs, (j) => j.end === 'working'), // and the main session
    planned: n(tickets, (x) => x.state === 'planned'), // one that waits for the person stands under Needs you only
    stuck: n(tickets, (x) => ['stuck', 'failed', 'blocked'].includes(x.state)) + n(jobs, (j) => j.end === 'silent'), // the silent stand there too
    finished: n(tickets, (x) => x.state === 'finished' && !x.days),
  };
}
async function theirs(page, made, rooms, { first = false } = {}) {
  await page.waitForSelector('#scene .plate', { state: 'attached' });
  await page.waitForFunction(() => document.querySelector('#tags .tag.rt') && /Tickets finished today/.test(document.body.innerText));
  // the tour is offered once, after the welcome, and is skipped
  if (first) { await press(page, '#tour [data-t=skip]'); await page.waitForSelector('#tour [data-t=skip]', { state: 'hidden' }); }
  else assert.equal(await page.isVisible('#tour [data-t=skip]'), false, 'no tour a second time');
  const all = await page.evaluate(() => document.body.textContent), seen = await signs(page), c = counted(made);
  assert.deepEqual(seen, rooms, 'each room with someone in it has a sign with its number, and no other room is there');
  // this repository's own office: its roles, and words only those who build it would know
  for (const word of ['coordinator', 'reviewer-', 'CLAUDE.md', 'subagent', 'worktree', 'commit', 'localhost', 'undefined', 'NaN', '[object']) assert.ok(!(await text(page)).includes(word), `the office says ${word}`);
  for (const name of all.match(/\b(?:builder|lead|desk|money|auditor|helper)-[a-z]+/g) || []) assert.ok(made.company.team.some((a) => a.name === name), `${name} is not one of theirs`);
  const shown = await text(page);
  assert.match(shown, new RegExp(`${c.working} agents working`));
  assert.match(shown, new RegExp(`Running now\\s+${c.working} working`));
  assert.match(shown, new RegExp(`Planned\\s+${c.planned}\\b`));
  assert.match(shown, new RegExp(`Stuck or failed work\\s+${c.stuck}\\b`));
  assert.doesNotMatch(shown, /\nSilent\s+(?:\d+|None)\b/, 'the silent stand in the figure above, not in a second panel too');
  assert.match(shown, new RegExp(`Tickets finished today: ${c.finished}\\b`));
}
// how the rooms fill: the main session leads, everyone else sits where the welcome put them
const filled = (made, rooms) => made.company.team.reduce((out, a) => { const r = rooms(a); out[r] = (out[r] || 0) + 1; return out; }, { Lead: 1 });
const usual = { auditor: 'Auditing', builder: 'Building', lead: 'Building', desk: 'Planning', helper: 'Planning', money: 'Money' };
// a look changed by a press and taken back: the kept looks end as they began
async function changeAndUndo(page, made) {
  const before = JSON.stringify(kept(made, 'looks.json'));
  await press(page, '[data-a=surprise]', '[data-a=takeback]');
  assert.notEqual(JSON.stringify(kept(made, 'looks.json')), before);
  await press(page, '[data-a=takeback]'); await page.getByText('Undone.').waitFor();
  const who = await page.inputValue('#who');
  assert.deepEqual(kept(made, 'looks.json')[who]?.now, JSON.parse(before)[who]?.now);
}

for (const width of [1440, 390]) {
  test(`a plumber with 4 agents says no to each question and gets their own office, at ${width}`, skip, async (t) => {
    const made = business('plumber', 4, 1), { page, errors, restart, shot, url, key } = await start(t, made, width);
    await page.waitForSelector('[data-a=next]'); await shot('1-hello');
    await press(page, '[data-a=next]', '[data-a=no]'); await shot('2-ask');
    await press(page, '[data-a=no]', '[data-a=back]'); await shot('2-no');
    const state = await page.evaluate((k) => fetch('/welcome/state', { headers: { 'x-office-key': k } }).then((r) => r.text()), key);
    assert.ok(!made.company.team.some((a) => state.includes(a.name)), 'after No, no agent is named');
    await press(page, '[data-a=back]', '[data-a=yes]'); // without a yes there is no office at all
    await press(page, '[data-a=yes]', '[data-a=skipwork]'); await shot('3-work');
    await press(page, '[data-a=skipwork]', '[data-a=skipsee]'); await shot('4-see');
    await press(page, '[data-a=skipsee]', '[data-a=open]'); await shot('5-team');
    assert.match(await text(page, '#card'), /I found 4 agents besides your main assistant\./);
    await press(page, '[data-a=open]', '[data-a=done]');
    await unfold(page, '#youfold', '#brandfold', '#skyfold', 'looks');
    await page.waitForSelector('#skyq [data-s=no]'); await page.waitForSelector('#brandq [data-b=skip]'); await shot('6-office');
    await press(page, '#youq [data-you=skip]'); await page.waitForSelector('#youq', { state: 'hidden' });
    await press(page, '#brandq [data-b=skip]'); await page.waitForSelector('#brandq', { state: 'hidden' });
    await press(page, '#skyq [data-s=no]'); await gone(page, '#skyq [data-s]');
    await changeAndUndo(page, made); await shot('6-undone');
    await press(page, '[data-a=done]');
    const rooms = filled(made, (a) => usual[a.room === 'Front desk' ? 'desk' : a.name.split('-')[0]]);
    await theirs(page, made, rooms, { first: true }); await shot('7-after');

    await restart(); await page.goto('about:blank'); await page.goto(`${url}/#k=${key}`); await page.reload();
    await theirs(page, made, rooms); await shot('8-second-start');
    assert.equal(new URL(page.url()).pathname, '/', 'no welcome a second time');
    const set = kept(made, 'settings.json');
    assert.equal(set.sky.answer, 'no'); assert.equal(set.name, undefined);
    assert.deepEqual(errors, []);
  });
}

test('a shop with 12 agents picks its own place, figure, names and rooms, and finds them again', skip, async (t) => {
  const made = business('software', 12, 202), { page, errors, restart, shot, url, key } = await start(t, made, 1440);
  const NAME = 'Simulated: Sage Stall', CARD = 'Simulated: Pot orders';
  await page.waitForSelector('[data-a=next]'); await shot('1-hello');
  await press(page, '[data-a=next]', '[data-a=files]');
  await press(page, '[data-a=files]', '#box ul.plain li'); await shot('2-files');
  await press(page, '[data-a=yes]', '#work');
  await page.fill('#work', 'We make plants and pots'); await shot('3-work');
  await unfold(page, 'trades'); await press(page, '[data-trade=shop]'); await unfold(page, 'cards');
  await page.fill('#own', CARD); await press(page, '[data-k=addown]'); await page.getByLabel(CARD).waitFor(); await shot('4-see');
  await press(page, '[data-a=see]', '[data-a=open]');
  assert.match(await text(page, '#card'), /I found 12 agents besides your main assistant\./);
  await unfold(page, 'rooms');
  // rooms: the auditor's is left out, the helper is moved and moved back, the rest are kept
  const select = (name) => page.getByLabel(`Room for ${name}`);
  const of = (role) => made.company.team.find((a) => a.name.startsWith(role + '-')).name;
  const move = async (name, room) => { await select(name).selectOption({ label: room }); await page.getByText(`${name} now sits in ${room}.`).waitFor(); await select(name).blur(); };
  await move(of('auditor'), 'Checking');
  await move(of('helper'), 'Research'); await move(of('helper'), 'Planning');
  await shot('5-team');
  await press(page, '[data-a=open]', '[data-a=done]');
  await unfold(page, '#youfold', '#brandfold', '#skyfold', 'looks');
  await page.waitForSelector('#skyq #skyarea'); await page.waitForSelector('#brandq [data-b=name]'); await shot('6-office');
  await press(page, '#youq [data-body=woman]', '#youq [data-part=skin]');
  await press(page, '#youq [data-k="yshirt#A9C4FF"], #youq [data-part=shirt]:nth-child(3)');
  await press(page, '#youq [data-you=ok]'); await page.waitForSelector('#youq', { state: 'hidden' });
  await page.fill('#brandq [data-b=name]', NAME); await press(page, '#brandq [data-b=save]'); await page.getByText('Saved.').waitFor();
  await page.fill('#skyarea', 'Oregon'); await press(page, '#skyq [data-s=bigs]', '#skyq [data-s=pick0]');
  await press(page, '#skyq [data-s=pick0]'); await page.getByText(/^Kept: .*Oregon/).waitFor();
  await changeAndUndo(page, made); await shot('6-chosen');
  await press(page, '[data-a=done]');
  const rooms = filled(made, (a) => (a.name.startsWith('auditor-') ? 'Checking' : usual[a.name.split('-')[0]]));
  await theirs(page, made, rooms, { first: true }); await shot('7-after');
  const chosen = kept(made, 'settings.json');

  await restart(); await page.goto('about:blank'); await page.goto(`${url}/#k=${key}`); await page.reload();
  await theirs(page, made, rooms); await shot('8-second-start');
  assert.equal(new URL(page.url()).pathname, '/', 'no welcome a second time');
  assert.match(await text(page, '[data-brand]'), /Simulated: Sage Stall/);
  const set = kept(made, 'settings.json');
  for (const k of ['name', 'sky', 'rooms', 'you', 'records']) assert.deepEqual(set[k], chosen[k], k);
  assert.equal(set.name, NAME); assert.match(set.sky.city, /Oregon/);
  const view = await page.evaluate((k) => fetch('/welcome/state', { headers: { 'x-office-key': k } }).then((r) => r.json()), key);
  assert.equal(view.you.look.body, 'woman');
  await page.click('[data-records]:visible >> nth=0'); await page.getByText(CARD).first().waitFor(); await shot('9-dashboard');
  assert.deepEqual(errors, []);
});
