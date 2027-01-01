// What was found when the parts of this attack were joined.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm';
import { mask, BLANK } from '../src/mask.mjs';
import { snapshot } from '../src/model.mjs';
import { skyOf } from '../src/sky.mjs';
import { makeProject, mainLog, put, run } from './make.mjs';

test('one very long line does not hold up the masking', () => {
  for (const s of ['a.'.repeat(100000), 'eyJ-'.repeat(50000), 'a'.repeat(200000), 'a+'.repeat(100000), 'Aa='.repeat(70000)]) {
    const t = Date.now(); mask(s);
    assert.ok(Date.now() - t < 1500, `${s.slice(0, 8)}: ${Date.now() - t} ms`);
  }
});
test('keys are still blanked wherever they stand in a line', () => {
  const jwt = 'eyJhbGciOi.eyJzdWIiOi.c2lnbmF0dXJl', long = 'Ab3' + 'xY7kLm9q'.repeat(5);
  for (const s of [jwt, `t=${jwt}`, `(${jwt})`, long, `see:${long}.`, 'postgres://app:hunter2x@db/x', 'go to https://u:p4ssw0rdz@host']) assert.ok(mask(s).includes(BLANK), s);
});
test('a room set to a word every object has is no room', () => {
  for (const word of ['constructor', '__proto__', 'toString']) {
    const p = makeProject(2); mainLog(p); run(p, 'helper-1');
    put(path.join(p.project, '.office', 'settings.json'), `{"rooms":{"helper-1":"${word}"}}`);
    const s = snapshot({ project: p.project, home: p.home });
    assert.ok(s.facts.people.some((x) => x.key === 'helper-1' && x.room !== word), word);
  }
});
test('a kept weather reading of the wrong shape, or from the future, is not handed to the page', () => {
  const p = makeProject(1), now = Date.parse('2026-12-24T12:00:00Z'), at = [39.7, -105];
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ sky: { answer: 'yes', place: at, on: { weather: true } } }));
  const view = (more) => {
    put(path.join(p.project, '.office', 'weather.json'), JSON.stringify({ at, time: new Date(now - 60000).toISOString(), sky: 'clear', words: 'Clear', tempF: 40, ...more }));
    return skyOf({ project: p.project, now: () => now }).view().weather;
  };
  assert.equal(view({}).tempF, 40, 'a good reading stays');
  assert.equal(view({ tempF: '<b>' }).tempF, undefined);
  assert.equal(view({ wind: { mph: '<b>', from: 'N' } }).wind?.mph, undefined);
  assert.equal(view({ seen: { name: 'Field', miles: {} } }).seen?.miles, undefined);
  assert.equal(view({ time: '2999-01-01T00:00:00Z' }), null);
});

test('the sky box itself puts a figure that is no figure into the page as words only', () => {
  const window = {};
  vm.runInNewContext(fs.readFileSync(new URL('../src/sky-ask.js', import.meta.url), 'utf8'), { window, sessionStorage: { getItem: () => '' }, Date });
  const bad = '<form class="evil">', at = new Date().toISOString();
  const html = window.skyAsk.html({ can: true, answer: 'yes', place: [39.7, -105], on: { weather: true }, note: '',
    weather: { sky: 'clear', words: 'Clear', tempF: bad, observedAt: at, wind: { mph: bad }, seen: { name: 'Field', miles: bad, at } } });
  assert.match(html, /Sky: seen at/); assert.doesNotMatch(html, /<form class="evil"/);
});

test('a kept reading dated ahead does not stop a new one being asked for', async () => {
  const p = makeProject(1), now = Date.parse('2026-12-24T12:00:00Z'), at = [39.7, -105], asked = [];
  put(path.join(p.project, '.office', 'settings.json'), JSON.stringify({ sky: { answer: 'yes', place: at, on: { weather: true } } }));
  put(path.join(p.project, '.office', 'weather.json'), JSON.stringify({ at, time: '2999-01-01T00:00:00Z', sky: 'clear' }));
  await skyOf({ project: p.project, now: () => now, get: async (url) => { asked.push(url); throw new Error('off'); } }).tick();
  assert.ok(asked.length > 0);
});
