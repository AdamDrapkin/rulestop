// The labels over buildings are the glass of the other offices, the inside panels too, each team's building shows
// its own figure, and the lift stands clear of the carpet. Every agent is made up.
import test from 'node:test'; import assert from 'node:assert/strict'; import path from 'node:path';
import { drawFloor, reset } from '../src/towers.mjs';
import { floorPlate } from '../src/tower-inside.mjs';
import { meet } from '../src/tower-room.mjs';
import { HEADS } from '../src/people.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, put, run, session, mainLog } from './make.mjs';

const T0 = Date.UTC(2026, 0, 1, 12);
const room = (id, n, gx, gy) => ({ id, name: id[0].toUpperCase() + id.slice(1), color: '#4a7fb5', gx, gy, needs: false, stuck: false,
  members: Array.from({ length: n }, (_, i) => ({ key: `${id}-${i}`, who: `${id} ${i}`, says: 'At work', state: 'working', sign: i === 3 ? 'need' : '', tag: 'Working' })) });
const draw = (rooms) => { reset(); return drawFloor({ rooms, built: T0, log: [], lead: { state: 'working' } }); };

test('a building’s label is one of the page’s glass labels, and the drawing holds no dark plate', () => {
  const { svg, tags } = draw([room('planning', 20, -1, 0), room('audit', 5, 1, 0)]);
  assert.match(tags, /<span class="tag rt tw" data-room="planning" data-x="[-\d.]+" data-y="[-\d.]+">/);
  assert.match(tags.split('data-room="planning"')[1], /Planning · 20 seated/);
  assert.match(tags.split('data-room="planning"')[1], /Needs you/);
  assert.doesNotMatch(svg, /#141630/);
});

test('each team’s building shows its own team’s figure, outside and inside', () => {
  for (const kind of ['planning', 'audit', 'money']) {
    const { svg } = draw([room(kind, 20, 0, 1)]);
    const tower = svg.slice(svg.indexOf('class="tower"'));
    assert.ok(tower.includes(HEADS[kind].hair), `${kind}: its figure is in the building`);
    assert.ok(!tower.includes(HEADS.building.hair), `${kind}: no builder`); // his hair colour: the roof's plants share his shirt's green
    const data = JSON.parse(tower.match(/data-inside="([^"]*)"/)[1].replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
    assert.deepEqual(data.head, HEADS[kind]);
    const floor = floorPlate({ number: 1, people: data.members.slice(0, 16), first: 1, color: data.color, head: data.head });
    assert.ok(floor.includes(HEADS[kind].hair) && !floor.includes(HEADS.building.hair), `${kind}: inside`);
  }
});

test('inside, the lift and the carpet never overlap, with any number of people', () => {
  const nums = (s) => s.split(' ').map((p) => p.split(',').map(Number));
  const hull = (pts) => {
    const p = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]), cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const half = (list) => list.reduce((h, q) => { while (h.length > 1 && cross(h.at(-2), h.at(-1), q) <= 0) h.pop(); h.push(q); return h; }, []);
    return [...half(p).slice(0, -1), ...half(p.reverse()).slice(0, -1)];
  };
  for (let n = 1; n <= 16; n++) {
    const svg = floorPlate({ number: 1, people: room('audit', n, 0, 0).members, first: 1, color: '#7a52a8' });
    const rug = nums(svg.match(/<polygon points="([^"]*)"[^>]*class="rug"/)[1]);
    const lift = svg.slice(svg.indexOf('class="liftshaft"'), svg.indexOf('class="rider"'));
    const shaft = hull([...lift.matchAll(/<polygon(?: class="[^"]*")? points="([^"]*)"/g)].flatMap((m) => nums(m[1])));
    assert.ok(!meet(rug, shaft), `${n} people`);
  }
});

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 180e3 }, shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

test('in the page: the label over a building and the inside panels are the same glass and follow the Solid switch', skip, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const p = makeProject(40, () => 'Builds the features');
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#tags .tag.tw');
  const glass = (sel) => page.locator(sel).first().evaluate((e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderTopColor]);
  const tag = await glass('#tags .tag.tw'), other = await glass('#tags .tag.rt:not(.tw)');
  assert.deepEqual(tag, other, 'the same as the label of an office');
  const box = await page.locator('#tags .tag.tw').boundingBox();
  assert.ok(box.height >= 22, `the label is ${box.height} high`);
  if (shots) await page.screenshot({ path: path.join(shots, 'labels-1440.png') });
  const b = await page.locator('#scene .tower .storey').first().boundingBox();
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
  await page.waitForSelector('#inside:not([hidden]) .floorplate');
  const classes = await page.evaluate(() => [document.querySelector('#inside nav').className, document.querySelector('#inside .tin-back').className]);
  assert.match(classes[0], /\bglass\b/); assert.match(classes[1], /\bbar\b/);
  for (const sel of ['#inside nav', '#inside .tin-back']) assert.ok((await glass(sel))[0].startsWith('rgba'), `${sel} lets the sky through`);
  if (shots) await page.screenshot({ path: path.join(shots, 'panels-1440.png') });
  await page.evaluate(() => { document.documentElement.dataset.glass = 'solid'; });
  for (const sel of ['#inside nav', '#inside .tin-back']) assert.equal((await glass(sel))[0], await page.evaluate(() => `rgb(${document.documentElement.style.getPropertyValue('--gs').split(' ').join(', ')})`), `${sel} is solid`);
  assert.deepEqual(errors, []);
});

test('in the page: no building’s label lies over another building', skip, async (t) => {
  browser ||= await (await import(lib)).default.chromium.launch();
  reset();
  const does = [['Builds the features', 97], ['Plans the work', 49], ['Checks the pages', 17], ['Writes the docs', 1], ['Designs the screens', 1], ['Answers the customers', 2], ['Watches the money and costs', 1], ['Audits everything before release', 1]].flatMap(([d, n]) => Array(n).fill(d));
  const p = makeProject(does.length, (i) => does[i - 1]);
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ seatAll: true }));
  session(p); mainLog(p); run(p, 'helper-1');
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(15000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
  await page.waitForSelector('#tags .tag.tw');
  await page.waitForTimeout(2500);
  const covered = await page.evaluate(() => [...document.querySelectorAll('#tags .tag.tw')].flatMap((tag) => {
    const r = tag.getBoundingClientRect(), svg = document.querySelector('#scene');
    const others = [...document.querySelectorAll('#scene .tower')].filter((o) => o.dataset.tower !== tag.dataset.room);
    return others.filter((o) => [...o.querySelectorAll('.storey polygon, .lift polygon, .slab polygon')].some((poly) => {
      for (let i = 0; i <= 8; i++) for (let j = 0; j <= 4; j++) {
        const at = svg.createSVGPoint(); at.x = r.left + 3 + (r.width - 6) * i / 8; at.y = r.top + 3 + (r.height - 6) * j / 4;
        if (poly.isPointInFill(at.matrixTransform(poly.getScreenCTM().inverse()))) return true;
      }
      return false;
    })).map((o) => `${tag.textContent} over ${o.dataset.tower}`);
  }));
  assert.deepEqual(covered, []);
});
