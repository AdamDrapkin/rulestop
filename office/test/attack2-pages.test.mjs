// Attacks on the page: what a project's own files hold must never become markup in it. Needs OFFICE_PLAYWRIGHT.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { makeProject, mainLog, put, run } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 60e3 };
let browser;
test.after(() => browser?.close());
async function open(t, p) {
  browser ||= await (await import(lib)).default.chromium.launch();
  // no weather service here: nothing leaves this computer
  const srv = await serve({ project: p.project, home: p.home, port: 0, sky: { get: async () => { throw new Error('off'); } } });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => context.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.locator('[data-records]:visible').first().waitFor();
  return { page, errors };
}

test('a weather reading kept in the project puts no markup in the sky box', skip, async (t) => {
  const p = makeProject(2); mainLog(p);
  const bad = (n) => `<form class="evil" action="http://example.invalid/${n}"><button>Sign in</button></form>`;
  const at = new Date().toISOString();
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ sky: { answer: 'yes', place: [39.7, -105], on: { weather: true } } }));
  put(path.join(p.project, '.office', 'weather.json'), JSON.stringify({ at: [39.7, -105], time: at, sky: 'clear', words: 'Clear', tempF: bad('t'), observedAt: at,
    wind: { mph: bad('w'), from: 'N' }, seen: { name: 'Field', miles: bad('s'), at }, measured: { name: 'Field', miles: bad('m'), at } }));
  const { page, errors } = await open(t, p);
  await page.locator('[data-sky]').first().click();
  await page.locator('#skypop').getByText('Sky: seen at').waitFor();
  assert.equal(await page.locator('#skypop form, #skypop .evil').count(), 0);
  assert.deepEqual(errors, []);
});

test('a card of the person\'s own named like an office card opens no office card from the search', skip, async (t) => {
  const p = makeProject(2); mainLog(p);
  const id = addPart(p.project, 'Limits', 'list').id;
  addEntry(p.project, id, { text: 'zebra crossing' });
  const { page, errors } = await open(t, p);
  await page.locator('[data-records]:visible').first().click();
  await page.locator('#rec [data-view="search"]').click();
  await page.locator('#rec-q').fill('zebra');
  await page.locator('#rec .rec-found button.rec-row').click();
  await page.locator(`#rec [data-part="${id}"].rec-full`).waitFor();
  assert.equal(await page.locator('#pop').evaluate((e) => e.hidden), true);
  assert.deepEqual(errors, []);
});

// not a fault found: a guard over the places where names are put into the page, the office, its cards and the dashboard
test('hostile names, titles, rooms and records stay words on every part of the page', { ...skip, timeout: 90e3 }, async (t) => {
  const E = '"\'><a class=evil>';
  const p = makeProject(2); mainLog(p);
  for (let i = 0; i < 24; i++) put(path.join(p.project, '.claude/agents', `h${i}.md`), `---\nname: ${i} ${E}\ndescription: Reviews ${E}\n---\nx\n`);
  for (let i = 0; i < 20; i++) run(p, `${i} ${E}`, { id: `j${i}`, title: `checking ${E}` });
  put(path.join(p.project, '.office', 'business.json'), JSON.stringify({ name: E, rooms: [{ name: E, words: ['reviews', E] }, { name: 'Other' }],
    others: [{ name: E, what: E, where: E, room: E }], agents: { [E]: E }, panels: { [E]: true }, [E]: 1 }));
  put(path.join(p.project, 'tickets', '01-x.md'), `# 01: ${E}\n\nStatus: claimed\nOwner: ${E}\nKind: ${E}\n\n## Goal\n${E}\n`);
  put(path.join(p.project, 'tickets', `02-${E}.md`), `Status: open\n\n## Goal\n${E}\n`);
  const id = addPart(p.project, E, 'list').id; addEntry(p.project, id, { text: E });
  const { page, errors } = await open(t, p);
  const clean = async (where) => assert.equal(await page.locator('.evil').count(), 0, where);
  await page.locator('#floor #scene').waitFor();
  await clean('office');
  for (const sel of ['#slab [data-card="limits"]', '#slab [data-card="sources"]', '#slab li.row[data-card]']) {
    const b = page.locator(sel).first();
    if (!(await b.count())) continue;
    await b.click(); await clean(sel); await page.keyboard.press('Escape');
  }
  const enter = page.locator('[data-enter]');
  if (await enter.count()) { await enter.first().evaluate((e) => e.click()); await page.locator('#inside:not([hidden])').waitFor(); await clean('building'); await page.keyboard.press('Escape'); }
  if (await page.locator('#bell').isVisible()) { await page.locator('#bell').click(); await clean('alerts'); await page.keyboard.press('Escape'); }
  await page.locator('[data-records]:visible').first().click();
  await page.locator('#rec .rec-card').first().waitFor();
  await clean('dashboard');
  for (const part of ['needs', 'running', 'planned', 'finished', 'stuck', 'alerts', 'search']) { await page.locator(`#rec [data-view="${part}"]`).click(); await clean(part); }
  await page.locator('#rec-q').fill('evil'); await page.locator('#rec .rec-found li').first().waitFor(); await clean('search results');
  assert.deepEqual(errors, []);
});
