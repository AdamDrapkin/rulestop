// cloud workers have a role: the senior cloud project lead, who alone wears the crown, a cloud project lead, cloud builders
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { cloudFolk } from '../src/cloudfile.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const bin = path.join(root, 'skill/office/cloud.mjs');
function place(t) {
  const top = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'cloudroles-')));
  t.after(() => fs.rmSync(top, { recursive: true, force: true }));
  const project = path.join(top, 'work', 'p'), home = path.join(top, 'home');
  fs.mkdirSync(path.join(project, '.office'), { recursive: true }); fs.mkdirSync(home);
  return { project, home };
}
const file = (p) => path.join(p.project, '.office', 'cloud.jsonl');
const run = (p, event, said) => spawnSync(process.execPath, [bin, p.project, event], { input: JSON.stringify(said), encoding: 'utf8' });
const ok = (p, event, said) => { const r = run(p, event, said); assert.equal(r.status, 0, r.stdout + r.stderr); return r.stdout; };
const see = (p) => snapshot({ ...p, now: Date.now() });
const card = (s, name) => s.cards[`p:@cloud:${name}`];
const hand = (p, l) => fs.appendFileSync(file(p), JSON.stringify({ at: new Date().toISOString(), ...l }) + '\n');
const plates = (s) => [...s.floor.tags.matchAll(/class="tag rp"[^>]*>([^<]*)</g)].map((m) => m[1]).sort();
const crowns = (s) => (s.floor.svg.match(/class="crown"/g) || []).length;
const roomOf = (s, name) => s.facts.people.find((m) => m.key === `@cloud:${name}`).room;
const four = (p) => {
  ok(p, 'start', { name: 'Pip', role: 'project lead', senior: true, job: 'plan the booking pages', lead: 'your main assistant', room: 'writing' });
  ok(p, 'start', { name: 'Rook', role: 'project lead', job: 'look over the price list', lead: 'Pip', room: 'money' });
  ok(p, 'start', { name: 'Moss', role: 'builder', job: 'build the booking form', lead: 'Pip' });
  ok(p, 'start', { name: 'Fern', role: 'builder', job: 'build the price page', lead: 'Rook' });
};

test('the role is over the head and on the card, and only the senior project lead is crowned', (t) => {
  const p = place(t); four(p); const s = see(p);
  assert.deepEqual(plates(s), ['Fern · Cloud builder', 'Moss · Cloud builder', 'Pip · Senior cloud project lead', 'Rook · Cloud project lead']);
  assert.equal(crowns(s), 1);
  assert.match(card(s, 'Pip'), /Senior cloud project lead/);
  assert.match(card(s, 'Moss'), /Cloud builder/);
  assert.match(card(s, 'Moss'), /Called in by<\/dt><dd>Pip</);
  assert.match(s.floor.svg, /aria-label="Moss, Cloud builder, Working in the cloud"/);
});

test('a builder is not written as senior, and no other role is taken', (t) => {
  const p = place(t);
  assert.match(ok(p, 'start', { name: 'Moss', role: 'builder', senior: true, job: 'build' }), /A builder is not a senior/);
  assert.match(ok(p, 'news', { name: 'Moss', senior: true }), /A builder is not a senior/);
  assert.doesNotMatch(fs.readFileSync(file(p), 'utf8'), /senior/);
  assert.match(ok(p, 'start', { name: 'Kim', role: 'chief of everything', job: 'tidy' }), /project lead or builder/);
  assert.doesNotMatch(fs.readFileSync(file(p), 'utf8'), /chief/);
  hand(p, { event: 'start', name: 'Ann', role: 'builder', senior: true, job: 'tidy' });
  hand(p, { event: 'start', name: 'Bea', role: 'https://x.example/a', job: 'tidy' });
  const s = see(p);
  assert.equal(crowns(s), 0);
  assert.deepEqual(plates(s), ['Ann · Cloud builder', 'Moss · Cloud builder']);
  assert.doesNotMatch(JSON.stringify([s.cards, s.floor]), /x\.example|chief/);
});

test('an old line with no role stays valid, shows none, and keeps its crown', (t) => {
  const p = place(t);
  hand(p, { event: 'start', name: 'Old', senior: true, job: 'tidy' });
  const s = see(p);
  assert.equal(crowns(s), 1); assert.deepEqual(plates(s), []); assert.ok(card(s, 'Old'));
});

test('a builder sits with the lead who called them in, when the lead is there and no room is named', (t) => {
  const p = place(t); four(p);
  let s = see(p);
  assert.equal(roomOf(s, 'Moss'), roomOf(s, 'Pip')); assert.equal(roomOf(s, 'Fern'), roomOf(s, 'Rook'));
  assert.notEqual(roomOf(s, 'Moss'), roomOf(s, 'Fern'));
  ok(p, 'start', { name: 'Own', role: 'builder', job: 'build', lead: 'Pip', room: 'money' });
  ok(p, 'start', { name: 'Lone', role: 'builder', job: 'build the price page', lead: 'Nobody' });
  s = see(p);
  assert.equal(roomOf(s, 'Own'), roomOf(s, 'Rook')); assert.ok(roomOf(s, 'Lone'));
  ok(p, 'end', { name: 'Pip' });
  assert.notEqual(roomOf(see(p), 'Moss'), roomOf(s, 'Pip'));
});

test('the demo shows the four, under names of nobody we have', () => {
  const demo = fs.readFileSync(path.join(root, 'bin/demo.mjs'), 'utf8');
  const list = demo.slice(demo.indexOf('const CLOUD'), demo.indexOf('for (const c of CLOUD)'));
  const names = [...list.matchAll(/name: '([^']+)'/g)].map((m) => m[1]);
  assert.equal(names.length, 4);
  for (const n of names) assert.ok(!['Fran', 'Margot', 'Ash', 'Vera', 'Wren', 'Bob', 'Ivy', 'Cora', 'Nash', 'Alfred'].includes(n), n);
  assert.equal(list.match(/role: 'builder'/g).length, 2); assert.equal(list.match(/role: 'project lead'/g).length, 2);
  assert.equal(list.match(/senior: true/g).length, 1);
});

test('the pages say what a role is, and that it is only as written', () => {
  for (const f of ['README.md', 'skill/office/SKILL.md']) assert.match(fs.readFileSync(path.join(root, f), 'utf8'), /only as written down/);
});

const playwright = process.env.OFFICE_PLAYWRIGHT;
const titles = (p) => Object.fromEntries(cloudFolk(p.project).map((c) => [c.name, [c.title, c.crown]]));
const lead = (name, more = {}) => ({ name, role: 'project lead', senior: true, job: 'plan', ...more });
const SENIOR = ['Senior cloud project lead', true], PLAIN = ['Cloud project lead', false];
const later = () => { const until = Date.now() + 5; while (Date.now() < until); };

test('never two crowns: the latest start keeps it, and the writer is told', (t) => {
  const p = place(t);
  ok(p, 'start', lead('Pip')); later();
  assert.match(ok(p, 'start', lead('Rook')), /Only one is senior.*Pip now shows without the crown/);
  assert.deepEqual(titles(p), { Pip: PLAIN, Rook: SENIOR });
  assert.equal(crowns(see(p)), 1);
  assert.match(ok(p, 'news', { name: 'Pip', senior: true }), /Rook started later and keeps the crown/);
  assert.deepEqual(titles(p), { Pip: PLAIN, Rook: SENIOR });
});

test('one senior lead started twice and not ended makes no second crown', (t) => {
  const p = place(t);
  ok(p, 'start', lead('Pip')); later(); ok(p, 'start', lead('Pip'));
  assert.deepEqual(titles(p), { Pip: PLAIN, 'Pip 2': SENIOR });
  assert.equal(crowns(see(p)), 1);
});

test('lines written by hand make one crown too, the old kind of line among them', (t) => {
  const p = place(t), old = new Date(Date.now() - 60e3).toISOString();
  hand(p, { event: 'start', ...lead('New') });
  hand(p, { event: 'start', ...lead('Early'), at: old });
  hand(p, { event: 'start', name: 'Old', senior: true, job: 'tidy', at: old });
  assert.deepEqual(titles(p), { New: SENIOR, Early: PLAIN, Old: ['', false] });
  assert.equal(crowns(see(p)), 1);
});

test('a role that is given and not taken drops senior too', (t) => {
  for (const role of ['senior builder', 'Builder', 'senior project lead']) {
    const p = place(t);
    assert.match(ok(p, 'start', { name: 'Kim', role, senior: true, job: 'tidy' }), /left out, and senior with it/);
    assert.doesNotMatch(fs.readFileSync(file(p), 'utf8'), /senior/);
    hand(p, { event: 'start', name: 'Ann', role, senior: true, job: 'tidy' });
    assert.equal(crowns(see(p)), 0, role);
  }
});

test('after the senior has ended, only a living one says Senior', (t) => {
  const p = place(t);
  ok(p, 'start', lead('Pip')); later(); ok(p, 'end', { name: 'Pip' });
  assert.deepEqual(titles(p), { Pip: PLAIN });
  ok(p, 'start', lead('Rook'));
  assert.deepEqual(titles(p), { Pip: PLAIN, Rook: SENIOR });
  assert.equal(JSON.stringify([see(p).cards, see(p).floor]).includes('Pip · Senior'), false);
});

const LONGNAME = 'WwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwW';
test('a long name is shortened on the plate and whole on the card', (t) => {
  const p = place(t); ok(p, 'start', lead(LONGNAME));
  const s = see(p);
  assert.deepEqual(plates(s), [`${LONGNAME.slice(0, 19)}… · Senior cloud project lead`]);
  assert.ok(card(s, LONGNAME).includes(LONGNAME));
});

test('on a phone every plate stays inside the screen', { skip: !playwright && 'no browser' }, async (t) => {
  const { serve, computerKey } = await import('../src/server.mjs');
  const { chromium } = (await import(playwright)).default, browser = await chromium.launch(), p = place(t);
  four(p); ok(p, 'start', { name: LONGNAME, role: 'builder', job: 'build', lead: 'Rook' });
  const server = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); server.closeAllConnections?.(); server.close(); });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  await page.goto(`http://127.0.0.1:${server.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('g[data-who="@cloud:Moss"]', { state: 'attached' });
  await page.getByText('Floor', { exact: true }).click(); await page.waitForTimeout(800);
  let shown = 0;
  for (const name of ['Pip', 'Rook', 'Moss', 'Fern', LONGNAME]) {
    await page.evaluate((who) => { const tag = [...document.querySelectorAll('#tags .tag.rp')].find((e) => e.textContent.startsWith(who)); document.querySelector(`.chips [data-go="${tag.dataset.room}"]`).click(); }, name.slice(0, 4));
    await page.waitForTimeout(900);
    await page.focus(`g[data-who="@cloud:${name}"]`); await page.keyboard.press('Enter');
    await page.waitForTimeout(700);
    const out = await page.evaluate(() => [...document.querySelectorAll('#tags .tag.rp')].filter((e) => { const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.opacity !== '0' && s.display !== 'none'; })
      .map((e) => ({ text: e.textContent, ...e.getBoundingClientRect().toJSON() })).filter((r) => r.right > 0 && r.left < innerWidth));
    shown += out.length;
    assert.deepEqual(out.filter((r) => r.left < 0 || r.right > 390), [], `open ${name}`);
    await page.keyboard.press('Escape'); await page.waitForTimeout(400);
  }
  assert.ok(shown > 0);
});

test('the example in the skill follows its own sentence: a project lead calls a builder in', () => {
  const example = fs.readFileSync(path.join(root, 'skill/office/SKILL.md'), 'utf8').match(/\{"name"[^\n]*"role":"builder"[^\n]*\}/)[0];
  assert.doesNotMatch(example, /main assistant/);
  assert.equal(JSON.parse(example).lead, 'Pip');
});
