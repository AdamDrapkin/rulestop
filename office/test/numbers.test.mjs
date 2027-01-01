// The number on a figure is the number in a name.
import test from 'node:test'; import assert from 'node:assert/strict';
import { drawFloor } from '../src/floor.mjs';

const room = (names) => drawFloor({ rooms: [{ id: 'r', kind: 'writing', name: 'Room', color: '#8899cc', gx: 1, gy: 0,
  members: names.map((n, i) => ({ key: 'a' + i, label: n, who: n, says: 'working', state: 'working' })) }] });
const worn = (svg) => Object.fromEntries([...svg.matchAll(/data-who="(a\d+)"[^>]*aria-label="([^",]*)/g)].map((m) => {
  const n = new RegExp(`data-agent-id="${m[1]}"[\\s\\S]*?data-badge="(\\d+)"`).exec(svg); return [m[2], n && Number(n[1])];
}));

test('a Senior Cloud Helper 1 and 2 wear 1 and 2, wherever they stand in the list', () => {
  const names = ['Cloud Helper 9', 'Cloud Helper 10', 'Senior Cloud Helper 2', 'Senior Cloud Helper 1'];
  assert.deepEqual(worn(room(names).svg), { 'Cloud Helper 9': 9, 'Cloud Helper 10': 10, 'Senior Cloud Helper 2': 2, 'Senior Cloud Helper 1': 1 });
});
test('the others take the numbers nobody holds', () => {
  assert.deepEqual(worn(room(['helper-a', 'Helper 1', 'Fix bug 12']).svg), { 'helper-a': 2, 'Helper 1': 1, 'Fix bug 12': 3 });
});
