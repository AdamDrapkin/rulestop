// One office for one kind of work: agents whose files do the same work, with no table of them, share a room. And the
// floor plans page gives its made-up offices real kinds of work, not the same few with numbers.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { makeProject, put } from './make.mjs';

test('four agent files that check, worded four ways, with no table: one office, each at a desk of its own', () => {
  const p = makeProject(0);
  const does = ['Reviews code before it is joined', 'Tests the sign-up page', 'Verifies the figures', 'Inspects each release for faults'];
  does.forEach((d, i) => put(path.join(p.project, '.claude/agents', `check-${i + 1}.md`), `---\nname: check-${i + 1}\ndescription: ${d}\ntools: Read\n---\n`));
  const { facts } = snapshot({ project: p.project, home: p.home, everyoneIn: true });
  const rooms = facts.rooms.filter((r) => r.members.some((m) => m.startsWith('check-')));
  assert.deepEqual(rooms.map((r) => r.id), ['checking']);
  assert.equal(rooms[0].members.length, 4);
});
test('the set-up names who was put together, and each can be given another room', () => {
  const js = fs.readFileSync(new URL('../src/welcome-script.js', import.meta.url), 'utf8');
  assert.match(js, /Put together, because they do the same kind of work\. To part one, choose another room/);
});

const lib = process.env.OFFICE_PLAYWRIGHT;
test('the floor plans name at least 60 offices by their work before any name takes a number', { skip: !lib, timeout: 90e3 }, async (t) => {
  const { serve } = await import('../bin/plans.mjs');
  const server = await serve();
  t.after(() => server.close());
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(`http://127.0.0.1:${server.address().port}/?n=60&raised=0`); await page.waitForSelector('body[data-done]');
  const names = await page.$$eval('#stage .name', (all) => all.map((e) => e.textContent));
  const drawn = await page.$$eval('#stage svg [data-plate]', (all) => all.length);
  assert.ok(drawn >= 60 && names.length > 9, `${drawn} ${names.length}`);
  assert.deepEqual(names.filter((n) => /\d/.test(n)), []);
  assert.equal(new Set(names).size, names.length);
});
