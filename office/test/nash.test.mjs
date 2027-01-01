// The main lead looks like Nash, his mouth is still and straight, and his rug is blue.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { serve, keyOf } from '../src/server.mjs';
import { HEADS, seated, standing } from '../src/people.mjs';
import { fit } from '../src/onboarding.mjs';
import { set, shuffle } from '../src/looks.mjs';
import { officeDir } from '../src/store.mjs';
import { teamFigures } from '../src/figures.mjs';
import { makeProject, run, session, mainLog, put, temp } from './make.mjs';

const NASH = 'M-8,0 Q-11,-11 0,-10.5 Q12,-11 8.4,1 L6.7,.6 Q6.9,-2.6 6,-4.2 Q2,-3 -3.2,-6.4 Q-6,-4.4 -6.6,.6 Z';
const OLD_SWEPT = 'M-8,0 Q-11,-11 0,-10.5 Q12,-11 8.4,1 L6.8,-4 Q2,-3 -6,-7 Q-6,-4 -8,0 Z';
const draw = (L, working = true) => seated(0, 0, L, { working, hands: [[1, 1], [2, 2]], n: 1 }).body;
const work = () => { const p = makeProject(2); session(p); mainLog(p, { last: ['assistant', 'tool_use'] }); run(p, 'helper-1'); return p; };
const HIS = { ...HEADS.lead, main: true };   // the main lead's own figure, as the floor hands it to the drawing
const PAIR = (f) => f.style === 'swept' && f.cloth === 'roll';
const CLOTHES = (f) => f.cloth === 'roll' && f.shirt === HEADS.lead.shirt;
const two = () => { const p = work(); put(path.join(p.home, '.claude/sessions/aaaa.json'), JSON.stringify({ cwd: p.project, pid: process.pid, status: 'busy', sessionId: 'aaaa', startedAt: Date.now() })); return p; };

test('the lead\'s look is Nash\'s', () => {
  assert.deepEqual(HEADS.lead, { skin: '#f0c4a0', hair: '#1d1b22', style: 'swept', shirt: '#4a5a96', cloth: 'roll' });
  assert.ok(draw(HIS).includes(`d="${NASH}"`), 'the website\'s swept hair');
  assert.ok(draw(HEADS.front).includes(`d="${OLD_SWEPT}"`), 'Alfred keeps his');
});

test('no lamp light over a roll sweater, at the desk or standing; the face keeps it, others keep both', () => {
  const lit = (s) => (s.match(/rgba\(255,200,110,\.30\)/g) || []).length;
  assert.equal(lit(draw(HIS)), 1);
  assert.equal(lit(standing(0, 0, HIS, { lit: true })), 1);
  assert.equal(lit(draw(HEADS.planning)), 2);
});

test('another team is never given Nash\'s face', () => {
  const teams = [{ id: 'lead', kind: 'lead' }, ...Array.from({ length: 120 }, (_, i) => ({ id: 't' + i, kind: ['building', 'x'][i % 2] }))];
  for (const [id, f] of teamFigures(temp('fig-'), teams)) if (id !== 'lead') assert.ok(!(f.cloth === 'roll' && f.style === 'swept'), id + ' wears the website\'s hair and sweater');
});

test('the lead has one mouth shape, a straight line, in every state', () => {
  for (const make of [work, () => { const p = work(); run(p, 'helper-1', { ageSec: 3 * 3600 }); return p; }]) {
    const svg = snapshot(make()).floor.svg;
    assert.equal(svg.match(/class="mouth"/g).length, 1);
    assert.match(svg, /class="m-calm" d="M-?[\d.]+,4\.6 h4\.8"/);
    assert.ok(!/m-down|m-open/.test(svg), 'no sad and no open mouth, neither drawn nor styled');
  }
});

test('one office for the main lead, on the same wood as every room; his rug is blue and no bigger than another; two main leads share it and the face', () => {
  const svg = snapshot(two()).floor.svg;
  assert.equal(svg.match(/data-plate="lead"/g).length, 1);
  assert.equal(svg.match(/data-rug="#4a6da7"/g).length, 1, 'one blue rug');
  assert.ok(!svg.includes('data-rug="#d99579"'), 'the old one is gone');
  // the same rule of size as every rug: with one desk under it, the lead's is as big as anyone's
  const one = snapshot(work()).floor.svg, size = (m) => { const q = m[1].trim().split(' ').map((v) => v.split(',').map(Number)); return [0, 1].map((i) => Math.round(Math.max(...q.map((v) => v[i])) - Math.min(...q.map((v) => v[i])))); };
  const rugs = [...one.matchAll(/class="rug" data-rug="#\w+"><polygon points="([^"]+)"/g)].map(size);
  assert.ok(rugs.length >= 2); for (const r of rugs) assert.deepEqual(r, rugs[0]);
  assert.equal(one.match(/fill="url\(#p-oak\)"/g).length >= rugs.length, true, 'wooden floors');
  // the office draws one person at the lead's place; he stands for both main leads, each of whom keeps a name
  assert.equal(svg.match(/data-hair="swept#1d1b22" data-skin="#f0c4a0" data-cloth="roll#4a5a96"/g).length, 1);
  const names = [...svg.matchAll(/data-who=":main(?:#\d)?" [^>]*aria-label="([^,"]+)/g)].map((m) => m[1]);
  assert.equal(names.length, 2); assert.notEqual(names[0], names[1]);
});

// what is painted, not what is asked for: lamp light over the blue turned it grey-yellow while the lead worked
const lib = process.env.OFFICE_PLAYWRIGHT;
for (const colorScheme of ['light', 'dark']) test(`the rug is painted blue while the lead works and while he is quiet (${colorScheme})`, { skip: !lib, timeout: 90e3 }, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(); t.after(() => browser.close());
  for (const ageSec of [0, 3 * 3600]) {
    const p = makeProject(1); session(p); mainLog(p, { ageSec, last: ['assistant', 'tool_use'] });
    const srv = await serve({ project: p.project, home: p.home, port: 0 }); t.after(() => { srv.close(); srv.closeAllConnections(); });
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme })).newPage();
    await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
    await page.waitForSelector('#floor svg #walkers', { state: 'attached' }); await page.waitForTimeout(2500);
    // a place on the rug near its left corner, clear of the desk
    const at = await page.evaluate(() => { const g = document.querySelector('#scene .rug[data-rug="#4a6da7"]'), fill = g.querySelector('polygon'), line = g.querySelectorAll('polygon')[1];
      const box = fill.getBoundingClientRect(), bare = (x, y) => document.elementFromPoint(x, y) === fill;
      // the first place where nothing lies on the rug for some way round, so not on its border or the desk
      for (let x = box.left + 4; x < box.right; x += 3) for (let y = box.top + 4; y < box.bottom; y += 3) if ([[0, 0], [3, 0], [-3, 0], [0, 3], [0, -3]].every(([i, j]) => bare(x + i, y + j))) return { x, y };
      return null; });
    assert.ok(at, 'some of the rug is bare');
    const png = (await page.screenshot({ clip: { x: at.x - 1, y: at.y - 1, width: 3, height: 3 } })).toString('base64');
    assert.ok(await page.evaluate(() => { const l = document.querySelector('#scene .roomlamp[data-lamp="lead"]'); return l.dataset.lit !== '1' || getComputedStyle(l).opacity > 0; }), 'his lamp lights the room like any other');
    const [r, green, b] = await page.evaluate(async (d) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode();
      const c = document.createElement('canvas'); c.width = c.height = 3; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return [...x.getImageData(1, 1, 1, 1).data].slice(0, 3); }, png);
    assert.ok(b > r + 30 && b > green + 10, `painted ${r},${green},${b} (${ageSec ? 'quiet' : 'working'})`);
    await page.context().close();
  }
});

test('his room is lit like every other: the warm pool is drawn there too, and only the rug is cut out of it', () => {
  const svg = snapshot(work()).floor.svg;
  const pools = [...svg.matchAll(/<ellipse class="pool"[^>]*>/g)].map((m) => m[0]);
  const his = pools.filter((p) => p.includes('clip-path="url(#norug)"'));
  assert.equal(his.length, 1, 'his pool, and no other room\'s, is cut');
  assert.ok(!svg.includes('data-rug-light'), 'nothing switches his pool off');
  const rug = /data-rug="#4a6da7"><polygon points="([^"]+)"/.exec(svg)[1];
  const cut = /<clipPath id="norug"><path clip-rule="evenodd" d="([^"]+)"/.exec(svg)[1];
  assert.ok(cut.endsWith(`M${rug.split(' ').join('L')}Z`), 'what is cut out is the rug itself');
});

test('only the main lead wears the website\'s hair; anyone else with swept hair and a roll sweater keeps the old sweep and the lamp', () => {
  const other = draw(HEADS.lead);
  assert.ok(other.includes(`d="${OLD_SWEPT}"`) && !other.includes(`d="${NASH}"`));
  assert.equal(other.match(/rgba\(255,200,110,\.30\)/g).length, 2, 'face and chest');
});

test('a look saved before, on another agent, is drawn with the old sweep; the lead\'s own saved look keeps the website\'s', () => {
  const p = work(), dir = officeDir(p.project);
  set(dir, 'helper-1', HEADS.lead, []); set(dir, ':main', HEADS.lead, []);
  const svg = snapshot(p).floor.svg;
  const wearing = (d) => svg.split('<g class="ppl"').slice(1).filter((f) => f.includes(`d="${d}"`)).length;   // by figure
  assert.equal(wearing(NASH), 1);
  assert.equal(wearing(OLD_SWEPT), 2, 'helper-1 and the figure at the front desk');
});

test('a look drawn by chance is never the lead\'s pair: from the words of a file, or from the dice', () => {
  for (let i = 0; i < 400; i++) assert.ok(!PAIR(fit('agent-' + i, 'Looks after things')), 'agent-' + i);
  const dir = temp('dice-');
  for (let i = 0; i < 1500; i++) { const f = shuffle(dir, 'x'); assert.ok(!PAIR(f), 'hair, throw ' + i); assert.ok(!CLOTHES(f), 'clothes, throw ' + i); }
  const teams = Array.from({ length: 100 }, (_, i) => ({ id: 't' + i, kind: 'building' }));
  for (const [id, f] of teamFigures(temp('fig-'), teams)) assert.ok(!CLOTHES(f), id + ' is made in the lead\'s roll-neck');
});

test('another agent seated in the lead\'s room and at work in his place does not wear his hair or clothes', () => {
  const p = makeProject(1, () => 'Coordinates the team'); session(p, { status: 'idle' }); mainLog(p); run(p, 'helper-1');
  const svg = snapshot(p).floor.svg;
  assert.ok(!svg.includes(`d="${NASH}"`), 'not his hair');
  assert.ok(!svg.includes('data-cloth="roll#4a5a96"'), 'not his clothes');
});

test('nothing is left that opens or turns the mouth', () => {
  for (const f of ['planes.js', 'model.mjs']) assert.ok(!/data-mouth|mouth/i.test(fs.readFileSync(new URL('../src/' + f, import.meta.url), 'utf8')), f);
});

for (const [when, hour] of [['by day', 11], ['by night', 23]]) test(`painted: the pool warms the wood round his rug and leaves the rug alone, ${when}`, { skip: !lib, timeout: 90e3 }, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch(); t.after(() => browser.close());
  const p = makeProject(1); session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  const srv = await serve({ project: p.project, home: p.home, port: 0 }); t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await context.newPage();
  await page.clock.install({ time: new Date(new Date().setHours(hour, 0, 0, 0)) });
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await page.waitForSelector('#floor svg #walkers', { state: 'attached' }); await page.clock.runFor(30000);
  const at = await page.evaluate(() => {
    const pool = document.querySelector('#scene .agent .pool[clip-path]') || document.querySelector('#scene .agent .pool');
    const room = pool.closest('.plate') || pool.closest('g[class]').parentNode, m = pool.getScreenCTM(), c = { x: +pool.getAttribute('cx'), y: +pool.getAttribute('cy') };
    const rug = document.querySelector('#scene .rug[data-rug="#4a6da7"] polygon');
    const find = (want) => { for (let dx = -80; dx <= 80; dx += 2) for (let dy = -38; dy <= 38; dy += 2) {
      if ((dx / 90) ** 2 + (dy / 44) ** 2 > .6) continue;
      if ([[0, 0], [2, 0], [-2, 0], [0, 2], [0, -2]].every(([i, j]) => { const q = new DOMPoint(c.x + dx + i, c.y + dy + j).matrixTransform(m); return want(document.elementFromPoint(q.x, q.y)); })) return new DOMPoint(c.x + dx, c.y + dy).matrixTransform(m);
    } return null; };
    const a = find((e) => e === rug), b = find((e) => e?.getAttribute('fill') === 'url(#p-oak)' || e?.getAttribute('fill') === '#DDBE8E');
    return { rug: a && { x: a.x, y: a.y }, wood: b && { x: b.x, y: b.y }, room: !!room };
  });
  assert.ok(at.rug && at.wood, 'rug and wood both show inside the pool ' + JSON.stringify(at));
  const paint = async (q, shown) => {
    await page.evaluate((s) => { document.body.style.setProperty('--poolo', '1'); for (const e of document.querySelectorAll('#scene .agent .pool')) { e.style.transition = 'none'; e.style.visibility = s ? '' : 'hidden'; } }, shown);
    const png = (await page.screenshot({ clip: { x: q.x - 1, y: q.y - 1, width: 3, height: 3 } })).toString('base64');
    return page.evaluate(async (d) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = c.height = 3; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return [...x.getImageData(1, 1, 1, 1).data].slice(0, 3); }, png);
  };
  const [rugOn, rugOff, woodOn, woodOff] = [await paint(at.rug, true), await paint(at.rug, false), await paint(at.wood, true), await paint(at.wood, false)];
  assert.deepEqual(rugOn, rugOff, 'the rug is not touched by the pool');
  assert.ok(Math.abs(woodOn[0] - woodOff[0]) + Math.abs(woodOn[1] - woodOff[1]) + Math.abs(woodOn[2] - woodOff[2]) > 6, `the wood is lit: ${woodOn} against ${woodOff}`);
});
