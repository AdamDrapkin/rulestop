// The search engine on hand-made entries: words, spelling mistakes, endings, dates, names, paging and speed.
import test from 'node:test'; import assert from 'node:assert/strict';
import { buildIndex, search } from '../src/search/find.mjs';
import { answerer } from '../src/search/answer.mjs';

const NOW = new Date(2026, 11, 24, 12).getTime(), DAY = 864e5;
const e = (id, title, text = '', more = {}) => ({ id, kind: 'work', title, text, date: null, who: '', where: { view: 'doing', ref: id }, ...more });
const idx = buildIndex([
  e('a', 'Paint the delivery van', 'The colour is heron blue', { who: 'Quill', date: NOW - DAY }),
  e('b', 'Order new shelving', 'Waiting on the supplier invoices', { who: 'Bramble', date: NOW }),
  e('c', 'Glaze recipes', 'Tested three glazes and planned a fourth', { date: new Date(2026, 10, 3, 9).getTime() }),
  e('d', 'Quarterly stocktaking', 'Counted the cupboard', { who: 'Quill' }),
  e('q', 'Quill', 'Keeps the accounts', { kind: 'agent', who: 'Quill' }),
]);
const ids = (q, o) => search(idx, q, { now: NOW, ...o }).hits.map((h) => h.id);

test('typed words find the entry, in title or text', () => {
  assert.deepEqual(ids('delivery van'), ['a']);
  assert.deepEqual(ids('heron blue'), ['a']);
  assert.deepEqual(ids('What colour is the van?'), ['a']);
});
test('a small spelling mistake is forgiven, a large one is not', () => {
  assert.deepEqual(ids('delivry'), ['a']); // one letter missing
  assert.deepEqual(ids('suplier'), ['b']);
  assert.deepEqual(ids('delviery'), ['a']); // two letters swapped
  assert.deepEqual(ids('stoktakin'), ['d']); // two edits, 8+ letters
  assert.deepEqual(ids('vxn'), []); // short words must be right
  assert.deepEqual(ids('dlvry'), []);
});
test('word endings are not minded', () => {
  assert.deepEqual(ids('invoice'), ['b']);
  assert.deepEqual(ids('glazing'), ['c']);
  assert.deepEqual(ids('planning glaze'), ['c']);
  assert.deepEqual(ids('order shelving'), ['b']);
});
test('days: yesterday, today, both word orders and ISO', () => {
  assert.deepEqual(ids('yesterday'), ['a']);
  assert.deepEqual(ids('today'), ['b']);
  for (const q of ['3 November', 'November 3', '3rd nov', '2026-11-03', 'glaze on 3 November 2026']) assert.deepEqual(ids(q), ['c'], q);
  assert.deepEqual(ids('4 November'), []);
  assert.equal(search(idx, 'yesterday', { now: NOW }).searched.date, '2026-12-23');
});
test('an agent name is noticed, and narrows to what is theirs', () => {
  const r = search(idx, 'quill van', { now: NOW });
  assert.equal(r.searched.name, 'Quill'); assert.deepEqual(r.hits.map((h) => h.id), ['a']);
  assert.equal(ids('quill')[0], 'q');
});
test('nothing found says what was searched', () => {
  const r = search(idx, 'submarine', { now: NOW });
  assert.equal(r.total, 0); assert.deepEqual(r.hits, []);
  assert.deepEqual(r.searched, { words: ['submarine'], date: null, name: null, count: 5, kinds: ['agent', 'work'] });
  assert.equal(search(idx, '  ', { now: NOW }).total, 0);
  assert.equal(search(idx, 'what is the', { now: NOW }).total, 0);
});
test('hits carry one line around the match, and paging works', () => {
  const long = buildIndex([e('x', 'Long note', 'word '.repeat(100) + 'the albatross landed\nhere ' + 'word '.repeat(100))]);
  const [h] = search(long, 'albatross').hits;
  assert.ok(h.line.includes('albatross') && h.line.length <= 162 && !h.line.includes('\n'), h.line);
  assert.deepEqual(Object.keys(h), ['id', 'kind', 'title', 'line', 'date', 'who', 'where']);
  const many = buildIndex(Array.from({ length: 30 }, (_, i) => e('m' + i, 'kettle ' + i, '', { date: NOW - i * DAY })));
  const a = search(many, 'kettle'), b = search(many, 'kettle', { offset: 20 });
  assert.equal(a.total, 30); assert.equal(a.hits.length, 20); assert.equal(b.hits.length, 10); assert.equal(a.hits[0].id, 'm0');
});
test('the answer in words is not built yet', () => assert.equal(answerer(), null));

const WORDS = 'kettle ladder harbour invoice glaze shelf order paint window garden ticket review build page letter supplier cupboard market price stock'.split(' ');
function lines(n) {
  let s = 7; const r = (m) => (s = (s * 48271) % 2147483647) % m;
  return Array.from({ length: n }, (_, i) => e('n' + i, `${WORDS[r(20)]} ${WORDS[r(20)]} ${i}`, Array.from({ length: 12 }, () => WORDS[r(20)] + (r(5) ? '' : r(400))).join(' ') + ' ' + Array.from({ length: 6 + r(5) }, () => 'abcdefghijklmnopqrstuvwxyz'[r(26)]).join(''), { date: NOW - r(400) * DAY, who: ['Quill', 'Bramble', 'Sorrel'][r(3)] }));
}
test('speed: a search of 20,000 entries stays under 100 ms (250 allowed here for a slow or busy machine)', (t) => {
  const queries = ['kettle invoice', 'suplier cuboard', 'quill paint yesterday', 'harbor', 'order', 'nothingatall', 'qzvkjwpx zzyyxxww vvbbnnmm'];
  for (const n of [1000, 20000, 100000]) {
    const list = lines(n); let t0 = performance.now(); const index = buildIndex(list); const built = performance.now() - t0;
    let worst = 0;
    for (const q of queries) { t0 = performance.now(); search(index, q, { now: NOW }); worst = Math.max(worst, performance.now() - t0); }
    t.diagnostic(`${n} entries: index ${built.toFixed(0)} ms, slowest search ${worst.toFixed(1)} ms`);
    if (n === 20000) assert.ok(worst < 250, `${worst} ms`);
  }
});
