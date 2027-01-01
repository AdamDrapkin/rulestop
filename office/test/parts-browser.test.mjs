// The office in a browser: a part for money, rules or decisions is there only when the project has it, also after the
// files change while the page is open.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { allFive, florist, cobbler, note, RULES } from './companies.mjs';
import { put } from './make.mjs';

const where = process.env.OFFICE_PLAYWRIGHT, skip = where ? false : 'set OFFICE_PLAYWRIGHT to run';
const shots = process.env.OFFICE_SHOTS;
const PARTS = { money: ['budget', 'Spending limits'], rules: ['rules', 'Rules'], decisions: ['decisions', 'Decided'] };

async function open(t, p, width) {
  const { chromium } = (await import(where)).default;
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const browser = await chromium.launch(), context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, reducedMotion: 'reduce' }), page = await context.newPage(), errors = [];
  t.after(() => browser.close());
  page.setDefaultTimeout(8000); page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.locator('[data-records]:visible').first().click(); await page.locator('[data-work="doing"]').waitFor();
  return { page, errors };
}
// every heading, card and name of a missing card: nothing of an absent part anywhere on the Dashboard or in its search
async function shows(page, want) {
  for (const [part, [key, title]] of Object.entries(PARTS)) {
    const on = want.includes(part);
    await page.waitForFunction(([k, n]) => !!document.querySelector(`[data-work="${k}"]`) === n, [key, on], { timeout: 8000 });
    assert.equal(await page.locator('.rec-body h3', { hasText: title }).count(), on ? 1 : 0, `${part} heading`);
    const rest = page.locator('[data-work="rest"]');
    if (await rest.count()) assert.ok(!(await rest.textContent()).includes(title), `${part} under Not here yet`);
  }
}
async function searched(page, word, want) {
  await page.locator('[data-view="search"]').click(); await page.locator('#rec-q').fill(word);
  const groups = await page.locator('.rec-found h4').allTextContents();
  for (const [part, [, title]] of Object.entries(PARTS)) if (!want.includes(part)) assert.ok(!groups.some((g) => g.startsWith(title)), `${part} search group`);
  await page.locator('[data-view="overview"]').click();
  return groups.join('|');
}
// pictures of a company as it stands: the whole Dashboard in one, then the office behind it
async function shot(page, name) {
  if (!shots) return;
  const size = page.viewportSize(), tall = await page.locator('.rec-body').evaluate((e) => e.scrollHeight + 260);
  await page.setViewportSize({ width: size.width, height: Math.max(size.height, tall) });
  await page.screenshot({ path: path.join(shots, `${name}.png`) });
  await page.setViewportSize(size);
  await page.locator('#rec-x').click(); await page.evaluate(() => scrollTo(0, 0));
  await page.screenshot({ path: path.join(shots, `${name}-office.png`) });
  await page.locator('[data-records]:visible').first().click(); await page.locator('[data-work="doing"]').waitFor();
}

for (const width of [1440, 390]) {
  test(`all five at ${width}: every part is there`, { skip, timeout: 60000 }, async (t) => {
    const { page, errors } = await open(t, allFive(), width);
    await shows(page, ['money', 'rules', 'decisions']);
    assert.match(await page.locator('.rec-body').textContent(), /Open orders.*Avery/);
    assert.match(await searched(page, 'the', ['money', 'rules', 'decisions']), /Spending limits/);
    await shot(page, `five-${width}`);
    assert.deepEqual(errors, []);
  });
  test(`three of five at ${width}: rules are there, money and decisions are not, until the files say so`, { skip, timeout: 60000 }, async (t) => {
    const p = florist(), { page, errors } = await open(t, p, width);
    await shows(page, ['rules']);
    await searched(page, 'a', ['rules']);
    await shot(page, `three-${width}`);
    put(path.join(p.project, '.rulestop/budget.json'), '[{"id":"J-1","for":"a shop sign","dollars":40}]');
    note(p, 'DECISIONS.md', '- 2026-12-01: Open on Saturdays.\n');
    await shows(page, ['money', 'rules', 'decisions']);
    fs.rmSync(path.join(p.project, 'RULES.md'));
    await shows(page, ['money', 'decisions']);
   
    assert.deepEqual(errors, []);
  });
  test(`none of the five at ${width}: nothing of them, until a file is added, and nothing again once it is taken out`, { skip, timeout: 60000 }, async (t) => {
    const p = cobbler(), { page, errors } = await open(t, p, width);
    await shows(page, []);
    await searched(page, 'a', []);
    await shot(page, `none-${width}`);
    note(p, 'RULES.md', RULES); await shows(page, ['rules']);
    fs.rmSync(path.join(p.project, 'RULES.md')); await shows(page, []);
   
    assert.deepEqual(errors, []);
  });
}

// Verdicts and clients are parts of their own in the list at the side: they open, and a company with neither shows neither
const nav = (page, key) => page.locator(`.rec-nav [data-view="${key}"]`);
for (const width of [1440, 390]) {
  test(`verdicts and clients at ${width}: each opens where the company has it`, { skip, timeout: 60000 }, async (t) => {
    const p = allFive(); note(p, 'tickets/01-verdict.md', 'PASS\nBy: Sam\n\nLooked at it.\n');
    const { page, errors } = await open(t, p, width);
    await page.locator('[data-work="verdicts"]').waitFor(); await page.locator('[data-work="clients"]').waitFor();
    await nav(page, 'verdicts').click();
    assert.match(await page.locator('.rec-part').textContent(), /Verdicts.*A new sign for the shop door.*PASS.*Sam.*tickets\/01-verdict\.md/);
    await nav(page, 'clients').click();
    assert.match(await page.locator('.rec-part').textContent(), /Clients.*Avery.*Blake.*orders\.csv/);
    fs.rmSync(path.join(p.project, 'orders.csv'));
    await nav(page, 'clients').waitFor({ state: 'detached' });
    assert.equal(await nav(page, 'overview').getAttribute('aria-current'), 'page');
    assert.deepEqual(errors, []);
  });
  test(`verdicts and clients at ${width}: a company with neither shows neither`, { skip, timeout: 60000 }, async (t) => {
    const { page, errors } = await open(t, cobbler(), width);
    for (const key of ['verdicts', 'clients']) { assert.equal(await nav(page, key).count(), 0, key); assert.equal(await page.locator(`[data-work="${key}"]`).count(), 0, key); }
    assert.ok(!/Verdicts|Clients/.test(await page.locator('.rec-body').textContent()));
    assert.deepEqual(errors, []);
  });
}
