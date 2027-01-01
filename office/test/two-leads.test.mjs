// One figure at the lead's place, also with two leads at work.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import '../src/walk.js';
import { drawFloor } from '../src/floor.mjs';
import { place } from '../src/rooms.mjs';
import { snapshot } from '../src/model.mjs';
import { makeProject, run, session, mainLog, end } from './make.mjs';

const W = globalThis.OfficeWalk;
const member = (key, state, sign) => ({ key, who: key, says: 's', tag: 't', state, sign: sign || '' });
const floorOf = (members) => drawFloor({ rooms: place(['lead']).map((r) => ({ ...r, name: 'Lead', members })) });
// what is drawn at each desk, by key
const desksOf = (svg) => Object.fromEntries(svg.split(/(?=<g class="(?:ndesk )?agent )/).slice(1).map((s) => {
  const own = s.split('<g class="who"')[0];
  return [/data-agent-id="([^"]*)"/.exec(own)[1], { figure: own.includes('class="ppl'), arms: own.includes('class="arms'), desk: own.includes('class="desk"') }];
}));
const figures = (svg) => Object.entries(desksOf(svg)).filter(([, d]) => d.figure).map(([k]) => k);
const labels = (tags) => [...tags.matchAll(/<span class="tag ld"[^>]*>([^<]*)<\/span>/g)].map((m) => m[1]);

const MAIN = ':main', B = 'p:b', C = 'p:c';
for (const [name, members, holder, said] of [
  ['both at work', [member(MAIN, 'working'), member(B, 'working')], MAIN, ['Another lead, working']],
  ['main at work, the other stuck', [member(MAIN, 'working'), member(B, 'idle', 'silent')], MAIN, ['Another lead, stuck']],
  ['main stuck', [member(MAIN, 'idle', 'silent'), member(B, 'working')], MAIN, ['Another lead, working']],
  ['main asks', [member(MAIN, 'idle', 'need'), member(B, 'working')], MAIN, ['Another lead, working']],
  ['main ended', [member(MAIN, 'done'), member(B, 'working'), member(C, 'idle', 'silent')], B, ['Another lead, stuck']],
  ['main idle, seated', [member(MAIN, 'idle'), member(B, 'idle', 'silent')], B, []],
  ['nobody at work', [member(MAIN, 'idle'), member(B, 'idle')], MAIN, []],
]) test(`one figure, and who has it: ${name}`, () => {
  const { svg, tags } = floorOf(members), desks = desksOf(svg);
  assert.deepEqual(figures(svg), [holder]);
  assert.deepEqual(labels(tags), said);
  for (const m of members) {
    assert.ok(desks[m.key].desk, m.key + ' keeps the desk');
    assert.equal(desks[m.key].arms, m.key === holder, m.key + ' arms');
  }
});

test('an ordinary room keeps every figure', () => {
  const { svg, tags } = drawFloor({ rooms: place(['building']).map((r) => ({ ...r, name: 'B', members: [member(B, 'working'), member(C, 'working')] })) });
  assert.deepEqual(figures(svg).sort(), [B, C]);
  assert.deepEqual(labels(tags), []);
});

test('the other lead keeps desk, card, list row and count; the figure passes when a lead ends', () => {
  const p = makeProject(1, () => 'Coordinates the team');
  session(p); mainLog(p, { last: ['assistant', 'tool_use'] }); run(p, 'helper-1');
  const two = snapshot(p);
  const other = two.facts.people.find((x) => x.key !== MAIN);
  assert.equal(other.room, 'lead');
  assert.deepEqual(figures(two.floor.svg), [MAIN]);
  assert.deepEqual(labels(two.floor.tags), ['Another lead, working']);
  assert.ok(desksOf(two.floor.svg)[other.key].desk);
  assert.ok(two.cards['p:' + other.key]);
  assert.ok(two.lists.running.some((r) => r.card === 'p:' + other.key));
  assert.equal(two.lists.running.length, 2);
  assert.match(two.floor.tags, /data-room="lead"[^>]*>(?:<span[^>]*><\/span>)*[^<]* 2</, 'the room counts both');

  mainLog(p); session(p, { status: 'idle' });
  const one = snapshot(p);
  assert.deepEqual(figures(one.floor.svg), [other.key]);
  assert.deepEqual(labels(one.floor.tags), []);
});

test('nobody walks when a lead ends, asks or goes; a helper still does', () => {
  const who = (state, sign, lead) => ({ state, sign: sign || '', unsure: false, lead });
  const main = who('working');
  for (const now of [who('done', '', true), who('idle', 'done', true), who('idle', 'error', true), who('idle', 'need', true), undefined])
    assert.deepEqual(W.events({ [MAIN]: main, [B]: who('working', '', true) }, { [MAIN]: main, ...(now ? { [B]: now } : {}) }), []);
  assert.deepEqual(W.events({ [MAIN]: main, [B]: who('working') }, { [MAIN]: main }), [{ who: B, to: MAIN }]);
});

test('the page is told which desks are a second lead\'s', () => {
  const { svg } = floorOf([member(MAIN, 'working'), member(B, 'working')]);
  assert.match(svg, new RegExp(`data-agent-id="${B}"[^>]* data-lead`));
  assert.doesNotMatch(svg, new RegExp(`data-agent-id="${MAIN}"[^>]* data-lead`));
});
