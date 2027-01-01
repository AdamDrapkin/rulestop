// The start page asks "may I read" with its short form on the card, and keeps the long form one click away, word for word.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, computerKey } from '../src/server.mjs';
import { promise } from '../src/reads.mjs';
import { makeProject, session, mainLog } from './make.mjs';
import { worst } from './contrast.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 };
let browser;
test.after(() => browser?.close());

const atAsk = async (t, change, viewport) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(3); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
  t.after(() => { srv.close(); srv.closeAllConnections(); }); // before the page: one that cannot open must still end
  const context = await browser.newContext({ reducedMotion: 'reduce', ...viewport ? { viewport } : {} }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  if (change) await page.route((u) => u.pathname.startsWith('/welcome/'), async (route) => {
    const answer = await route.fetch(), body = await answer.json();
    change(body.view || body);
    await route.fulfill({ response: answer, json: body });
  });
  await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${computerKey(p.project)}`);
  await page.click('[data-a=next]'); await page.waitForSelector('[data-a=no]');
  return page;
};

test('before the yes the card itself says what is read, what leaves and how to remove it', skip, async (t) => {
  const page = await atAsk(t);
  const seen = await page.locator('#card').innerText();
  assert.match(seen, /What is read: your agent files/);
  assert.match(seen, /they hold your conversation/);
  assert.match(seen, /Nothing is sent over the internet unless you switch on the weather/);
  assert.match(seen, /To remove it, delete the \.office folder/);
  assert.ok(seen.indexOf('To remove it') < seen.indexOf('\nYes'), 'the short form stands above the Yes button');
});

test('no yes is offered when the short form is missing', skip, async (t) => {
  const page = await atAsk(t, (body) => { delete body.short; });
  assert.equal(await page.locator('[data-a=yes]').count(), 0);
  assert.equal(await page.locator('[data-a=no]').count(), 1);
});

test('the long form is one click away and nothing is left out of it', skip, async (t) => {
  const page = await atAsk(t);
  const fold = page.locator('details:has(summary[data-fold=exact])');
  assert.equal(await fold.getAttribute('open'), null);
  await page.click('summary[data-fold=exact]');
  const [shown, whole] = await page.evaluate((html) => {
    const all = document.createElement('div'); all.innerHTML = html;
    const flat = (el) => el.textContent.replace(/\s+/g, ' ').trim();
    return [flat(document.querySelector('details:has(summary[data-fold=exact]) > div')), flat(all)];
  }, promise());
  assert.ok(whole.length > 300);
  assert.equal(shown, whole);
});

test('every word on the card stands at 4.5 to 1 or more, in every step, wide and on a phone', skip, async (t) => {
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    const page = await atAsk(t, null, { width, height });
    const low = [];
    const look = async (step) => { await page.waitForTimeout(500); const w = await worst(page); assert.ok(w.lines > 2, step); console.log(`contrast ${width} ${step} ${w.ratio.toFixed(2)} (${w.text})`); if (w.ratio < 4.5) low.push(`${step}: ${w.ratio.toFixed(2)} ${w.text}`); };
    await look('ask'); await page.click('summary[data-fold=exact]'); await look('ask, long form'); await page.click('summary[data-fold=exact]');
    await page.click('[data-a=yes]'); await page.waitForSelector('[data-a=skipwork]'); await look('work');
    await page.click('[data-a=skipwork]'); await page.waitForSelector('[data-a=skipsee]'); await look('see');
    await page.click('[data-a=skipsee]'); await page.waitForSelector('[data-a=open]'); await look('found');
    await page.click('[data-a=open]'); await page.waitForSelector('[data-a=done]'); await look('office');
    assert.deepEqual(low, []);
  }
});

test('what is found is told truly: the number is who the floor holds, and a room is for a team, not for each agent', skip, async (t) => {
  const page = await atAsk(t);
  for (const a of ['yes', 'skipwork', 'skipsee']) await page.click(`[data-a=${a}]`);
  await page.waitForSelector('[data-a=open]');
  const words = await page.locator('#card').innerText(), found = Number(words.match(/I found (\d+) agents? besides your main assistant\./)[1]);
  assert.equal(await page.locator('#office [data-agent-id]:not([data-agent-id$=":main"])').count(), found);
  assert.match(words, /I have suggested a room for each team, with a look that fits the job\./);
});
