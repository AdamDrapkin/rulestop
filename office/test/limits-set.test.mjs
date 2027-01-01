// What the person sets, what the page says, and that a look writes no limits file. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import { makeProject, put, run, session, mainLog, past, DOES, temp } from './make.mjs';
import { snapshot } from '../src/model.mjs';
import { business } from '../src/business.mjs';

const file = (p, v) => put(path.join(p.project, '.office/business.json'), JSON.stringify(v));
const look = (p) => snapshot({ project: p.project, home: p.home });

test('the person\'s limits win; a wrong one is told in a sentence and today\'s number is used', () => {
  const p = makeProject(1);
  file(p, { limits: { quietMinutes: 2, silentMinutes: 40, givenUpHours: 3, seats: 4, seenDays: 7, panelLines: 1 } });
  assert.deepEqual(business(p.project).limits, { quietMinutes: 2, silentMinutes: 40, givenUpHours: 3, seats: 4, seenDays: 7, panelLines: 1 });
  file(p, { limits: { quietMinutes: 0, silentMinutes: 'x', colour: 3, seats: 4.5 } });
  let b = business(p.project); assert.deepEqual(b.limits, {}); assert.equal(b.wrong.length, 4); assert.match(b.wrong[0], /whole number from 1 to 120/);
  file(p, { limits: { quietMinutes: 30 } }); b = business(p.project); assert.deepEqual(b.limits, {}); assert.match(b.wrong[0], /less than/);
  file(p, { limits: { silentMinutes: 90, givenUpHours: 1 } }); b = business(p.project); assert.deepEqual(b.limits, {}); assert.match(b.wrong[0], /less than/);
  file(p, { limits: [1] }); assert.match(business(p.project).wrong[0], /"limits"/);
});
test('a set number applies to every agent and to the panels', () => {
  const p = makeProject(3); session(p);
  for (let i = 0; i < 5; i++) past(p, 'helper-1', i, { pauseMin: 40 });
  for (let i = 1; i <= 3; i++) run(p, `helper-${i}`, { ageSec: 700 });
  file(p, { limits: { silentMinutes: 10, panelLines: 1 } });
  const d = look(p);
  assert.equal(d.lists.stuck.length, 3); assert.equal(d.slab.split('aria-label="Silent"').length - 1, 1); assert.match(d.slab, /All 3/);
});
test('"Your limits" says each number and where it comes from', () => {
  const p = makeProject(2); mainLog(p);
  for (let i = 0; i < 6; i++) past(p, 'helper-1', i, { pauseMin: 30 });
  file(p, { limits: { seenDays: 7 } });
  const d = look(p), c = d.cards.limits;
  assert.match(d.slab, /data-card="limits">Your limits</);
  assert.match(c, /helper-1: 30 min<\/b><span>worked out from 6 finished jobs/);
  assert.match(c, /helper-1: 60 min<\/b><span>worked out from 6/);
  assert.match(c, /7 days<\/b><span>Set by you/);
  assert.match(c, /20 min<\/b><span>The standard one/);
});
test('no records and no "limits": the page state of f4b86b3, apart from the new list', async (t) => {
  const root = fileURLToPath(new URL('..', import.meta.url)), old = temp('oo-old-');
  let tar; try { tar = execFileSync('git', ['archive', 'f4b86b3', 'src', 'package.json'], { cwd: root, stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 64 << 20 }); } catch { return t.skip('this copy has no history to compare with'); }
  execFileSync('tar', ['-x', '-C', old], { input: tar });
  const was = (await import(pathToFileURL(path.join(old, 'src/model.mjs')).href)).snapshot;
  for (const n of [0, 3, 60]) {
    const p = makeProject(n, (i) => DOES[(i - 1) % 9]), now = Date.now(), args = { project: p.project, home: p.home, now };
    const a = was(args), b = snapshot(args);
    b.slab = b.slab.replace(/<button[^>]*data-card="limits">Your limits<\/button>/, ''); delete b.cards.limits;
    b.slab = b.slab.replace(/<button[^>]*data-sky[^>]*>The sky<\/button>/, ''); // added with the sky
    // changed on purpose since then: the floor's box fills the window, its phone style takes its sizes from the screen, and a room at rest is called "Not working"
    for (const x of [a, b]) { delete x.floor.key; x.floor.css = x.floor.css.replace(/#floor\{position:fixed[^}]*\}/, '').replace('.s.ask{background:#fff}\n', '').replace(/\.fs,\.chips[\s\S]*$/, ''); }
    for (const k of ['tags', 'chips']) a.floor[k] = a.floor[k].replaceAll('aria-label="Idle"', 'aria-label="Not working"').replaceAll(' idle"></i>', ' not working"></i>');
    assert.deepEqual(b, a);
    assert.ok(!fs.existsSync(path.join(p.project, '.office/limits.json')));
  }
});
