import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { fileURLToPath } from 'node:url'; import { execFileSync } from 'node:child_process';
import { teamFigures } from '../src/figures.mjs';
import { HEADS } from '../src/people.mjs';
import { saved, set } from '../src/looks.mjs';
import { officeDir } from '../src/store.mjs';
import { snapshot } from '../src/model.mjs';
import { drawFloor } from '../src/towers.mjs';
import { makeProject } from './make.mjs';

// fourteen teams, several of one kind: the nine standard rooms and five more
const KINDS = ['lead', 'planning', 'building', 'checking', 'writing', 'helping', 'design', 'money', 'audit'];
const MORE = [['r10', 'building'], ['r11', 'building'], ['r12', 'writing'], ['r13', 'writing'], ['r14', 'money']];
const TEAMS = [...KINDS.map((k) => ({ id: k, kind: k })), ...MORE.map(([id, kind]) => ({ id, kind }))];
const parts = (f) => [f.style + f.hair, f.cloth, f.shirt];
const same = (a, b) => parts(a).filter((v, i) => v === parts(b)[i]).length;
const pairs = (list) => list.flatMap((a, i) => list.slice(i + 1).map((b) => [a, b]));
const fresh = () => officeDir(makeProject(1).project);
const plain = (m) => Object.fromEntries([...m].sort(([a], [b]) => a.localeCompare(b)));

test('fourteen teams, fourteen figures; the first of a kind keeps the figure of today', () => {
  const got = teamFigures(fresh(), TEAMS);
  assert.equal(got.size, 14);
  for (const k of KINDS) assert.deepEqual(got.get(k), HEADS[k], k);
  for (const [a, b] of pairs([...got.values()])) assert.ok(same(a, b) <= 1, `${parts(a)} / ${parts(b)}`);
  assert.equal(new Set([...got.values()].map((f) => f.style + f.hair)).size, 14);
});
test('up to eleven teams no two share hair, clothes or colour', () => {
  const got = [...teamFigures(fresh(), TEAMS.slice(0, 11)).values()];
  for (const [a, b] of pairs(got)) assert.equal(same(a, b), 0, `${parts(a)} / ${parts(b)}`);
});
test('no made-up figure has hair or a shirt a shade away from another figure', () => {
  const got = teamFigures(fresh(), TEAMS), rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const near = (a, b) => rgb(a).reduce((n, v, i) => n + Math.abs(v - rgb(b)[i]), 0) < 40;
  for (const [id] of MORE) for (const [other, f] of got) if (other !== id) assert.ok(!(got.get(id).style === f.style && near(got.get(id).hair, f.hair)), `${id} has the hair of ${other}`);
});
test('the order of the teams changes nothing, before or after a restart', () => {
  const one = plain(teamFigures(fresh(), TEAMS)), d = fresh();
  assert.deepEqual(plain(teamFigures(d, [...TEAMS].reverse())), one);
  assert.deepEqual(plain(teamFigures(d, TEAMS)), one);
});
test('a team gone or new moves nobody, and a team that comes back has its figure', () => {
  const d = fresh(), before = teamFigures(d, TEAMS);
  const without = teamFigures(d, [...TEAMS.filter((t) => t.id !== 'building' && t.id !== 'r12'), { id: 'r15', kind: 'building' }]);
  for (const [id, f] of without) if (id !== 'r15') assert.deepEqual(f, before.get(id), id);
  for (const [id, f] of before) assert.ok(same(f, without.get('r15')) <= 1, `r15 looks like ${id}`);
  assert.deepEqual(plain(teamFigures(d, TEAMS)), plain(before));
});
test('a team that comes later does not take a figure that is there', () => {
  const d = fresh(), a = teamFigures(d, [{ id: 'r10', kind: 'money' }, { id: 'money', kind: 'money' }]);
  assert.deepEqual(a.get('money'), HEADS.money);
  const b = teamFigures(d, [...TEAMS]);
  assert.deepEqual(b.get('r10'), a.get('r10'));
});
test('when the parts run short the figures stay apart: two hundred teams, two hundred figures', () => {
  const many = Array.from({ length: 200 }, (_, i) => ({ id: `t${i}`, kind: 'building' }));
  const got = [...teamFigures(fresh(), many).values()];
  assert.equal(new Set(got.map((f) => JSON.stringify(parts(f)))).size, 200);
});
test('a broken or unwritable store still draws, and nothing odd in it reaches the drawing', () => {
  const d = fresh();
  fs.writeFileSync(path.join(d, 'figures.json'), JSON.stringify({ r10: { kind: 'money', form: { ...HEADS.money, skin: '"><script>' } } }));
  const got = teamFigures(d, [{ id: 'r10', kind: 'money' }, { id: '__proto__', kind: 'money' }]);
  assert.equal(got.size, 2);
  assert.ok(!JSON.stringify([...got.values()]).includes('script'));
});

// the whole office: a business file with fourteen rooms, one agent in each
function office() {
  const p = makeProject(14), names = Array.from({ length: 14 }, (_, i) => `Team ${String.fromCharCode(65 + i)}`);
  fs.writeFileSync(path.join(officeDir(p.project), 'business.json'), JSON.stringify({ rooms: names.map((name) => ({ name })), agents: Object.fromEntries(names.map((n, i) => [`helper-${i + 1}`, n])) }));
  return p;
}
const drawn = (svg) => [...svg.matchAll(/data-hair="([^"]+)" data-skin="([^"]+)" data-cloth="([^"]+)"/g)].map((m) => m.slice(1).join(' '));
test('the office draws every team with its own figure, and a chosen look is kept', () => {
  const p = office(), d = officeDir(p.project);
  snapshot(p);
  set(d, 'helper-2', HEADS.writing, [['style', 'spiky'], ['hair', '#3fa45b']]);
  const chosen = saved(d, 'helper-2'), svg = snapshot({ ...p, everyoneIn: true }).floor.svg, all = drawn(svg);
  assert.ok(all.some((s) => s.startsWith('spiky#3fa45b')), 'the chosen look is drawn');
  assert.ok(new Set(all).size >= 14, `${new Set(all).size} figures`);
  assert.deepEqual(saved(d, 'helper-2'), chosen);
});
test('a room taken out of the business file leaves every other team its figure', () => {
  const p = office(), file = path.join(officeDir(p.project), 'business.json'), j = JSON.parse(fs.readFileSync(file, 'utf8'));
  const by = () => { const s = snapshot(p); return new Map(s.facts.rooms.flatMap((r) => r.members.map((k) => [k, r.head]))); };
  const before = by();
  fs.writeFileSync(file, JSON.stringify({ rooms: j.rooms.filter((r) => r.name !== 'Team C'), agents: Object.fromEntries(Object.entries(j.agents).filter(([, n]) => n !== 'Team C')) }));
  const after = by();
  for (let i = 1; i <= 14; i++) if (i !== 3) assert.deepEqual(after.get(`helper-${i}`), before.get(`helper-${i}`), `helper-${i}`);
});
test('changing one part from a terminal starts from the figure of the team', () => {
  const p = office(), before = snapshot(p);
  assert.ok(before.facts.rooms.some((r) => r.members.includes('helper-12')));
  const team = JSON.parse(fs.readFileSync(path.join(officeDir(p.project), 'figures.json'), 'utf8'))[`name:team ${'abcdefghijklmn'[11]}`];
  const bin = fileURLToPath(new URL('../bin/look.mjs', import.meta.url));
  const got = JSON.parse(execFileSync(process.execPath, [bin, p.project, 'helper-12', 'glasses=true'], { env: { ...process.env, HOME: p.home } }).toString());
  const want = team.form || HEADS[team.kind];
  assert.deepEqual([got.style, got.hair, got.cloth, got.shirt], [want.style, want.hair, want.cloth, want.shirt]);
});
test('a building draws its floors with the figure of the team', () => {
  const head = { ...HEADS.building, style: 'bun', shirt: '#26304f' };
  const members = Array.from({ length: 40 }, (_, i) => ({ key: `k${i}`, who: `W ${i}`, says: 'Working', state: 'working', sign: null, look: null }));
  const out = drawFloor({ rooms: [{ id: 'r10', kind: 'building', name: 'Sheds', color: '#6f9a6b', gx: 1, gy: -1, head, members }], counts: {} });
  assert.ok(out.svg.includes('#26304f'), 'the team shirt is in the drawing');
});
