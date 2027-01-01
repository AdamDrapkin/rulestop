// The card, in a real browser: "Write these files" never goes dead.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
test('the card says why nothing was written, and the other tab says it is done', skip, async (t) => {
  const shots = process.env.SHOTS || '', browser = await (await import(lib)).default.chromium.launch();
  const made = [];
  t.after(async () => { await browser.close(); for (const s of made) { s.close(); s.closeAllConnections(); } });
  const office = async (width) => {
    const p = makeProject(0), srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), errors = [];
    made.push(srv);
    const tab = async () => {
      const page = await (await browser.newContext({ viewport: { width, height: width < 500 ? 844 : 900 }, reducedMotion: 'reduce' })).newPage();
      page.on('pageerror', (e) => errors.push(e.message));
      await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${keyOf(p.project)}`);
      return page;
    };
    const page = await tab(), headers = { 'x-office-key': keyOf(p.project), origin: `http://127.0.0.1:${srv.address().port}`, 'content-type': 'application/json' };
    for (const a of ['next', 'yes', 'work', 'see']) await fetch(headers.origin + '/welcome/do', { method: 'POST', headers, body: JSON.stringify({ a, cards: [] }) });
    await page.reload();
    return { p, tab, page, errors };
  };
  const show = async (page) => { await page.getByRole('button', { name: 'Put in our agents' }).click(); await page.getByRole('button', { name: 'Write these files' }).waitFor(); };
  const write = (page) => page.getByRole('button', { name: 'Write these files' }).click();
  for (const width of [390, 1440]) {
    const a = await office(width);
    await show(a.page);
    for (const k of ['ash', 'bob', 'cora', 'fran', 'ivy', 'margot', 'vera', 'wren']) put(path.join(a.p.project, '.claude/agents', k + '.md'), 'mine\n');
    await write(a.page);
    await a.page.getByText('I have written nothing.').waitFor();
    await a.page.getByText('a file of that name is already there').first().waitFor();
    assert.equal(await a.page.getByRole('button', { name: 'Write these files' }).count(), 0);
    if (shots) await a.page.screenshot({ path: path.join(shots, `ours-nothing-${width}.png`), fullPage: true });
    const b = await office(width), second = await b.tab();
    await show(b.page); await show(second);
    await write(b.page); await b.page.getByText('Your office is complete.').waitFor();
    // the second tab may hear of it and redraw before the press; either way it must say so
    await second.getByRole('button', { name: 'Write these files' }).click({ timeout: 2000 }).catch(() => {}); await second.getByText('Your office is complete.').waitFor();
    if (shots) await second.screenshot({ path: path.join(shots, `ours-second-tab-${width}.png`), fullPage: true });
    assert.deepEqual([...a.errors, ...b.errors], []);
  }
});
