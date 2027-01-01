// Offices of any size for the walking tests: the real floor drawing, made-up people.
import { drawFloor } from '../src/floor.mjs';
import { plan, place } from '../src/rooms.mjs';
import { layout } from '../src/layout.mjs';

export function office(people, kinds, { raised = false } = {}) {
  const ids = kinds === 'ours' ? ['lead', 'planning', 'building', 'checking', 'writing', 'helping', 'audit'] : Array.from({ length: kinds }, (_, i) => (i ? 'k' + i : 'lead'));
  const count = ids.map((_, i) => Math.floor(people / ids.length) + (i < people % ids.length ? 1 : 0));
  const used = ids.map((id, i) => ({ id, n: count[i] })).filter((r) => r.n);
  const made = kinds === 'ours' ? { rooms: place(used.map((r) => r.id)) }
    : plan(used.map((r, i) => ({ id: r.id, name: r.id, color: '#4F8FA3', kind: ['lead', 'building', 'checking', 'writing'][i % 4], people: r.n, raised: raised && i > 4 && i < 9 })));
  const rooms = made.rooms.map((r) => {
    const n = used.find((u) => u.id === r.id).n;
    return { ...r, members: Array.from({ length: n }, (_, i) => ({ key: r.id === 'lead' && !i ? ':main' : `p:${r.id}-${i}`, who: 'a', tag: 't', says: 's', state: i % 3 === 2 ? 'done' : 'working' })) };
  });
  return drawFloor({ rooms, paths: made.paths });
}
export const mapOf = (svg) => JSON.parse(/<g id="walkers" data-map="([^"]*)"/.exec(svg)[1].replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
