// Three made-up businesses (30, 60 and 120 agents) each go through the first start by clicks alone, from a folder in
// which nothing was prepared for the office. Each chooses differently. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { make, wake } from '../examples/company.mjs';
import { serve, computerKey } from '../src/server.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());
// nothing of the person who runs the test is read, and nothing is left in their home folder
delete process.env.CLAUDE_CONFIG_DIR; delete process.env.CODEX_HOME;
process.env.RULESTOP_MEMORY = fs.mkdtempSync(path.join(os.tmpdir(), 'first-yes-'));

const COMPANIES = [
  { who: 'agency', agents: 30, kind: 'software', seed: 53, widths: [1440], trade: 'software', place: { area: 'Washington', city: 'Seattle' }, body: 'woman', name: 'Simulated: Kite Co' },
  // the builder leaves the auditors' room out, and seats everyone
  { who: 'builder', agents: 60, kind: 'plumber', seed: 4, widths: [1440, 390], work: 'Simulated: pipes and boilers', place: 'off', body: 'man', name: 'Simulated: Finch Build', leaveOut: 'Auditing', seatAll: true },
  // the company names nothing, keeps the rooms, and adds a card of its own
  { who: 'company', agents: 120, kind: 'shipping', seed: 5, widths: [1440], place: { town: 'Bend, Oregon', city: 'Bend' }, card: 'Simulated: loads a day' },
];
// the welcome keeps the longer choices folded away: press a fold's own line open, once
const unfold = async (page, ...folds) => { for (const f of folds) { const line = f.startsWith('#') ? `${f} > summary` : `summary[data-fold=${f}]`; await page.waitForSelector(line); if (!(await page.$eval(line, (s) => s.parentNode.open))) await page.click(line); } };
const ROOM = /^(Lead|Planning|Building|Checking|Writing|Research|Design|Money|Auditing) (\d+)/;
// words only a developer would know, and anything a program let through by mistake
const JARGON = /\b(?:subagents?|JSON|API|SVG|HTTP|stdout|undefined|NaN|null|sim\d{4}|toolu_\w+|sessionId)\b|\[object|\$\{/;
// what belongs to the office this repository keeps for itself
const OURS = new RegExp(`rulestop-office|${fs.readdirSync(new URL('../../roles/', import.meta.url)).filter((f) => f.endsWith('.md')).map((f) => `\\b${f.slice(0, -3)}\\b:`).join('|')}`);
const tagsOf = (page) => page.$$eval('#tags .tag', (l) => l.map((e) => e.textContent.trim()));
const rooms = async (page) => Object.fromEntries((await tagsOf(page)).map((t) => t.match(ROOM)).filter(Boolean).map((m) => [m[1], +m[2]]));

for (const c of COMPANIES) for (const width of c.widths) {
  test(`the first start of the ${c.who} with ${c.agents} agents, at ${width}`, skip, async (t) => {
    browser ||= await (await import(lib)).default.chromium.launch();
    const made = make({ agents: c.agents, kind: c.kind, seed: c.seed, out: fs.mkdtempSync(path.join(os.tmpdir(), 'first-')) });
    // make() prepares a name, rooms, seats and a record for the office: a new business has none of them
    fs.rmSync(path.join(made.project, '.office'), { recursive: true, force: true });
    wake(made);
    const start = () => serve({ project: made.project, home: made.home, port: 0, welcome: true });
    let srv = await start();
    const contexts = [], errors = [];
    t.after(async () => { for (const x of contexts) await x.close(); srv.close(); srv.closeAllConnections(); });
    const open = async (at) => {
      const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600 }); contexts.push(context);
      const page = await context.newPage(); page.setDefaultTimeout(20000);
      page.on('pageerror', (e) => errors.push(e.message));
      await page.goto(`http://127.0.0.1:${srv.address().port}${at}#k=${computerKey(made.project)}`);
      return page;
    };
    const page = await open('/welcome');
    const shot = async (step) => { if (!shots) return; await page.waitForTimeout(600); await page.screenshot({ path: path.join(shots, `${c.who}-${c.agents}-${width}-${step}.png`), fullPage: true }); };
    const clear = async (p, where) => {
      const text = await p.innerText('body');
      assert.equal(text.match(JARGON)?.[0], undefined, `${where}: a developer's word`);
      assert.equal(text.match(OURS)?.[0], undefined, `${where}: something of this repository's own office`);
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${where}: wider than the screen`);
    };
    const click = (s) => page.click(s), next = (s) => page.waitForSelector(s);

    await next('[data-a=next]'); await clear(page, 'hello'); await shot('1-hello'); await click('[data-a=next]');
    await next('[data-a=yes]'); await shot('2-ask'); await click('[data-a=yes]');
    await next('[data-a=skipwork]'); await clear(page, 'work'); await shot('3-work');
    if (c.trade) await unfold(page, 'trades');
    if (c.trade) await click(`[data-trade="${c.trade}"]`);
    else if (c.work) { await page.fill('#work', c.work); await click('form[data-form=work] .go'); }
    else await click('[data-a=skipwork]');
    await next('[data-a=skipsee]'); await clear(page, 'see');
    if (c.card) await unfold(page, 'cards');
    if (c.card) { await page.fill('#own', c.card); await click('[data-k=addown]'); await next(`text=${c.card}`); await shot('4-see'); await click('[data-a=see]'); }
    else { await shot('4-see'); await click('[data-a=skipsee]'); }

    await next('[data-a=open]'); await clear(page, 'team'); await shot('5-team');
    const speech = await page.textContent('#speech');
    assert.equal(+speech.match(/I found (\d+) agents/)[1], made.company.team.length);
    const split = speech.match(/I'll seat (\d+) and list the other (\d+)/);
    if (split) assert.equal(+split[1] + +split[2], c.agents);
    if (c.seatAll) { await click('[data-a=seatall]'); await page.waitForSelector('[data-a=seatall]', { state: 'detached' }); }
    const selects = () => page.$$eval('select[data-move]', (l) => l.map((s) => ({ id: s.dataset.move, name: s.getAttribute('aria-label').slice(9), room: s.value })));
    const room = async (a, to) => { await page.selectOption(`select[data-move="${a.id}"]`, to); await page.waitForFunction((n) => document.querySelector('#box .note')?.textContent.startsWith(n + ' now sits in'), a.name); };
    await unfold(page, 'rooms');
    const before = await selects();
    assert.equal(before.length, c.agents);
    // one change and its undo: one agent to another room and back
    await room(before[0], 'design'); await room(before[0], before[0].room);
    assert.deepEqual(await selects(), before);
    if (c.leaveOut) for (const a of before.filter((x) => x.room === 'audit')) await room(a, 'checking');
    const chosen = await selects();
    await click('[data-a=open]');

    await next('[data-a=done]'); await unfold(page, '#youfold', '#brandfold', '#skyfold', 'looks'); await next('#youq .youfig'); await next('#brandq [data-b=name]'); await next('#skyq [data-s=no]');
    await shot('6-office');
    // the look of one agent, changed and taken back
    const looks = () => fs.readFileSync(path.join(made.project, '.office/looks.json'), 'utf8');
    const was = JSON.parse(looks());
    await click('[data-a=surprise]'); await next('[data-a=takeback]');
    assert.notDeepEqual(JSON.parse(looks()), was);
    await click('[data-a=takeback]'); await page.waitForSelector('[data-a=takeback]', { state: 'detached' });
    const who = await page.inputValue('#who');
    const now = JSON.parse(looks()), mine = (o) => (o.agents || o)[who];
    assert.deepEqual(mine(now).look ?? mine(now), mine(was).look ?? mine(was));
    if (c.body) {
      await click(`#youq [data-body="${c.body}"]`); await next('#youq [data-part=skin]'); await click('#youq [data-part=skin] >> nth=4');
      await page.waitForSelector('#youq [data-part=skin]:nth-child(5)[aria-pressed=true]'); await shot('6-figure'); await click('#youq [data-you=ok]');
    } else await click('#youq [data-you=skip]');
    await page.waitForSelector('#youq', { state: 'hidden' });
    if (c.name) { await page.fill('#brandq [data-b=name]', c.name); await click('#brandq [data-b=save]'); await next('#brandq [role=status]:has-text("Saved.")'); await click('#brandq [data-b=skip]'); }
    else await click('#brandq [data-b=skip]');
    if (c.place === 'off') await click('#skyq [data-s=no]');
    else {
      if (c.place.area) { await page.fill('#skyarea', c.place.area); await click('#skyq [data-s=bigs]'); }
      else { await page.fill('#skycity', c.place.town); await click('#skyq [data-s=find]'); }
      await click(`#skyq .skyfound button:has-text("${c.place.city}") >> nth=0`);
      await next(`#skyq p:has-text("Kept: ${c.place.city}")`);
    }
    await shot('6-chosen');
    await click('[data-a=done]'); await page.waitForURL((u) => u.pathname === '/');

    const kept = async (p, when) => {
      await p.waitForSelector('#tags .tag', { state: 'attached' }); await p.waitForTimeout(1500);
      const tour = p.getByRole('button', { name: 'Skip', exact: true });
      if (await tour.isVisible()) await tour.click();
      assert.equal(new URL(p.url()).pathname, '/', when);
      assert.equal((await p.textContent('[data-brand] .name')).trim(), c.name || 'Office', when);
      const get = (u) => p.evaluate((u) => fetch(u, { headers: { 'x-office-key': sessionStorage.getItem('office-key') } }).then((r) => r.json()), u);
      const sky = await get('/sky.json');
      if (c.place === 'off') assert.equal(sky.answer, 'no', when); else assert.ok(sky.answer === 'yes' && sky.city.startsWith(c.place.city), when);
      const view = await get('/welcome/state');
      assert.equal(view.you.look?.body, c.body, when);
      assert.deepEqual(view.agents.map((a) => [a.id, a.room]).sort(), chosen.map((a) => [a.id, a.room]).sort(), when);
      if (c.card) assert.ok((await get('/records.json')).parts.some((x) => x.name === c.card), when);
      // no room stands empty, and none that was left out is there
      const floor = await rooms(p);
      assert.ok(Object.values(floor).every((n) => n > 0), `${when}: ${JSON.stringify(floor)}`);
      for (const name of Object.keys(floor)) assert.ok(name === 'Lead' || view.rooms.some((r) => r.name === name && view.agents.some((a) => a.room === r.id)), `${when}: ${name} has nobody`);
      if (c.leaveOut) assert.equal(floor[c.leaveOut], undefined, `${when}: ${c.leaveOut} was left out`);
      await clear(p, when);
    };
    await kept(page, 'after the welcome');
    await shot('7-after');

    // the numbers on the page are those of the company's own records
    const { jobs, tickets } = made.company, of = (s) => tickets.filter((x) => x.state === s).length;
    const working = jobs.filter((j) => j.end === 'working').length;
    // what waits for the person: one question, their tickets, and one spending limit
    const needs = 2 + of('person');
    const text = await page.innerText('body');
    assert.match(text, new RegExp(`\\b${needs} things wait for you\\. ${working + 1} agents working\\.`));
    if (width > 600) {
      const after = (title) => +text.match(new RegExp(`\\n${title}\\s+(\\d+)`))?.[1];
      assert.equal(after('Planned'), of('planned')); // one that waits for the person stands under Needs you only
      const silent = jobs.filter((j) => j.end === 'silent').length;
      assert.equal(after('Tickets in progress'), of('running') - silent);
      assert.equal(after('Stuck or failed work'), of('stuck') + of('blocked') + of('failed') + silent);
      assert.match(text, new RegExp(`Tickets finished today: ${tickets.filter((x) => x.state === 'finished' && !x.days).length}\\b`));
    }

    // a second start keeps what was chosen
    for (const x of contexts.splice(0)) await x.close();
    srv.close(); srv.closeAllConnections(); srv = await start();
    const again = await open('/');
    await kept(again, 'after the second start');
    await again.reload();
    await kept(again, 'after a reload');
    if (shots) await again.screenshot({ path: path.join(shots, `${c.who}-${c.agents}-${width}-8-second-start.png`) });
    assert.deepEqual(errors, []);
  });
}
