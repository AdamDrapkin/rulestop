// The tour after the welcome: six stops, plain words, a card that never covers what it points at.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import '../src/tour.js';

const T = globalThis.OfficeTour;
const read = (f) => fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const overlap = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

test('six stops, in order, each with short words', () => {
  assert.deepEqual(T.stops.map((s) => s.id), ['floor', 'needs', 'work', 'dashboard', 'alerts', 'yours']);
  for (const s of T.stops) for (const t of [s.title, s.words({ some: true }), s.words({ some: false })]) {
    assert.ok(t.length > 3 && t.length <= 230, s.id + ': ' + t.length);
    assert.ok(!t.includes('\u2014'), s.id);
  }
});
test('where a project has nothing yet, the stop says what would fill it', () => {
  for (const id of ['floor', 'needs', 'work']) {
    const s = T.stops.find((x) => x.id === id);
    assert.notEqual(s.words({ some: false }), s.words({ some: true }), id);
  }
});
test('the card covers none of what is ringed, on a wide and on a narrow screen', () => {
  for (const [vw, vh] of [[1440, 900], [390, 844], [390, 568], [844, 390]]) {
    const w = Math.min(320, vw - 16);
    for (const x of [0, vw / 2 - 30, vw - 60]) for (const y of [0, 60, vh / 2 - 20, vh - 50]) for (const [tw, th] of [[60, 40], [vw, 300], [300, vh], [vw, vh]]) {
      const p = T.place([{ x, y, w: tw, h: th }], { w, h: 220 }, vw, vh), at = vw + 'x' + vh + ' ' + [x, y, tw, th];
      assert.ok(p.card.x >= 0 && p.card.y >= 0 && p.card.x + p.card.w <= vw && p.card.y + p.card.h <= vh, 'on screen ' + at);
      assert.ok(p.card.h >= 120, 'readable ' + at);
      for (const r of p.rings) assert.ok(!overlap(p.card, r) && r.w > 0 && r.h > 0, 'covered ' + at);
    }
  }
});
test('it starts by itself only from the welcome, and the page loads it with one line', () => {
  assert.equal(T.starts('start'), true);
  for (const v of [null, 'done', 'skipped']) assert.equal(T.starts(v), false);
  assert.match(read('src/welcome-script.js'), /function office\(\)\{try\{localStorage\.setItem\('office-tour','start'\)\}/);
  assert.match(read('src/page.mjs'), /<script src="\/tour\.js"><\/script>/);
});

test('the last stop names only places that are on screen, and says how rooms are changed', () => {
  const said = globalThis.OfficeTour.stops.find((s) => s.id === 'yours').words({});
  assert.doesNotMatch(said, /Office panel/);
  assert.match(said, /foot of the side panel/);
  assert.match(said, /rooms or groups, ask your coding agent/);
});
test('the last stop calls the sky button by the words on it', () => {
  const said = globalThis.OfficeTour.stops.find((s) => s.id === 'yours').words({});
  assert.match(said, /The sky/);
  assert.doesNotMatch(said, /sky button/);
});
test('plain words: agent where it first stands, where to answer, and what the number on Alerts counts', () => {
  const w = (id, some) => T.stops.find((s) => s.id === id).words({ some });
  assert.match(w('floor', true), /an agent, a helper your coding tool runs/);
  assert.match(w('needs', true), /in the chat with your coding agent/);
  assert.match(w('alerts', true), /what needs you and what got stuck/);
});
