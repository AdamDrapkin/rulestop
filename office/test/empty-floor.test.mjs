// A floor with nobody on it (the start page, before the yes) draws without a broken number.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { drawFloor } from '../src/towers.mjs';
import { ROOMS, place } from '../src/rooms.mjs';

test('a floor with empty rooms has no broken numbers and no rugs', () => {
  const rooms = place(Object.keys(ROOMS).filter((id) => id !== 'audit')).map((r) => ({ ...r, stuck: false, members: [] }));
  const { svg } = drawFloor({ rooms });
  assert.doesNotMatch(svg, /NaN|Infinity/);
  assert.doesNotMatch(svg, /class="rug"/);
});
