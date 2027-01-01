import test from 'node:test'; import assert from 'node:assert';
import { suggestRoom, place, ROOMS } from '../src/rooms.mjs';
test('a room comes from what the file says it does, never the name', () => {
  for (const [d, r] of [['Reviews code and tests it', 'checking'], ['Writes the docs', 'writing'], ['Writes code for the app', 'building'], ['Builds the features', 'building'],
    ['Plans the roadmap', 'planning'], ['Researches the market', 'helping'], ['Designs the screens', 'design'], ['Keeps the budget and invoices', 'money'],
    ['Audits security', 'audit'], ['Coordinates the team', 'lead'], ['', 'planning'], ['Does things', 'planning']]) assert.equal(suggestRoom(d), r, d);
});
test('the front desk and its helpers of a shop or a trade are not seated with research', () => {
  for (const d of ['front desk that takes in every request', 'helper at the front desk']) assert.equal(suggestRoom(d), 'planning', d);
  for (const d of ['Researches the market', 'Looks up the parts', 'Studies the data']) assert.equal(suggestRoom(d), 'helping', d);
});
test('one to nine rooms, each place used once, small offices beside the desk', () => {
  const all = Object.keys(ROOMS);
  for (let n = 1; n <= 9; n++) for (const set of [all.slice(0, n), all.slice(-n)]) {
    const got = place(set), at = new Set(got.map((r) => r.gx + ',' + r.gy));
    assert.equal(got.length, n); assert.equal(at.size, n); assert.ok(!at.has('0,0'));
  }
  assert.deepEqual(place(['lead']).map((r) => [r.gx, r.gy]), [[-1, 0]]);
});
test('all nine stand where they stand in the full office, one raised', () => {
  for (const r of place(Object.keys(ROOMS))) { assert.deepEqual([r.gx, r.gy], ROOMS[r.id].home); assert.equal(r.raised, r.id === 'audit'); }
});
