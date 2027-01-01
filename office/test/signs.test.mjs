// Signs over people's heads, the screen colour and the count on top. Made-up projects only.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { makeProject, run, mainLog, session, asked, fail, halt, end } from './make.mjs';

const look = (p, now) => snapshot({ project: p.project, home: p.home, ...(now ? { now } : {}) });
// helper-1 works, 2 is silent, 3 hit an error, 4 was stopped, 5 has just finished; the main session asks
function all() {
  const p = makeProject(5); session(p); asked(p);
  for (let i = 1; i <= 5; i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  fail(p, 'helper-3'); halt(p, 'helper-4'); end(p, 'helper-5');
  return p;
}
const signs = (d) => Object.fromEntries([...d.floor.tags.matchAll(/<span class="tag sg sg-(\w+)"[^>]*data-card="p:([^"]+)"[^>]*>.*?<\/i>[^<]+?: ([^<]+)<\/span>/g)].map((m) => [m[2], [m[1], m[3]]]));

test('a sign with a word over whoever needs you, broke, stopped, is silent or has just finished', () => {
  const d = look(all());
  assert.deepEqual(signs(d), { ':main': ['need', 'needs you'], 'helper-2': ['silent', 'silent'], 'helper-3': ['error', 'stopped by an error'], 'helper-4': ['stopped', 'stopped'], 'helper-5': ['done', 'finished'] });
  for (const k of [':main', 'helper-3', 'helper-4']) assert.match(d.floor.svg, new RegExp(`data-agent-id="${k}" data-state="idle"`), `${k} sits under the sign`);
});
test('the finished sign stays about three minutes and is then gone, and calm work has none', () => {
  const p = all();
  assert.equal(signs(look(p, Date.now() + 170e3))['helper-5']?.[0], 'done');
  const s = signs(look(p, Date.now() + 181e3));
  assert.equal(s['helper-5'], undefined); assert.equal(s['helper-1'], undefined);
});
test('the screen on that desk takes the state\'s colour, and no other screen does', () => {
  const svg = look(all()).floor.svg;
  const screen = (k) => svg.split(`data-agent-id="${k}"`)[1].split('data-agent-id=')[0].match(/data-screen="(\w+)"><polygon[^>]*fill="(#\w+)"/);
  const got = [':main', 'helper-3', 'helper-4', 'helper-2', 'helper-5'].map((k) => screen(k)?.slice(1));
  assert.deepEqual(got.map((g) => g?.[0]), ['need', 'error', 'stopped', 'silent', 'done']);
  assert.equal(new Set(got.map((g) => g[1])).size, 5);
  assert.equal(screen('helper-1'), null);
});
test('the count on top comes first when anyone needs you, and only then', () => {
  const p = all();
  assert.match(look(p).said, /^1 thing waits for you\. /);
  session(p, { id: 'sess2' }); asked(p, 'ExitPlanMode', 'sess2');
  assert.match(look(p).said, /^2 things wait for you\. /);
  const q = makeProject(1); session(q); run(q, 'helper-1');
  assert.ok(!/need/.test(look(q).said));
});
