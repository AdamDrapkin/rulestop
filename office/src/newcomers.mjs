// An agent whose room nobody has said is asked about once. Until then the page names it, the room it was put in and why,
// so nobody is placed in silence. Answered by bin/newcomers.mjs, by the welcome's "open the office", by a line in
// business.json, by the team table or by a move on the welcome page.
import fs from 'node:fs'; import os from 'node:os';
import { findAgents } from './finder.mjs';
import { findOthers } from './others.mjs';
import { business } from './business.mjs';
import { layoutOf, merge } from './shape-page.mjs';
import { team } from './team.mjs';
import { ROOMS, suggestRoom, ownRoom, saysRoom } from './rooms.mjs';
import { settings } from './store.mjs';

const SHOWN = 5; // how many the page names; the command lists all of them
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// one of our roles, copied in and unchanged: its room is known from what we wrote
function ours(a) {
  if (a.tool) return false;
  try { return fs.readFileSync(new URL(`../../roles/${a.name}.md`, import.meta.url), 'utf8').includes(`\ndescription: ${a.description}\n`); }
  catch { return false; }
}

// { rooms: [{ id, name }], agents: [{ name, room, roomName, why }] }: everyone found, and those nobody has said a room for
function gather(project, home) {
  project = fs.realpathSync(project);
  const set = settings(project), found = findAgents(project, home), theirs = findOthers(project, home);
  const names = [...found.agents, ...theirs.agents].map((a) => a.name);
  const layout = layoutOf(project), biz = merge(business(project, names), layout.shape), table = biz.rooms ? null : team(project);
  const rooms = biz.rooms ? biz.rooms.map((r) => ({ id: r.id, name: r.name })) : Object.entries(ROOMS).map(([id, r]) => ({ id, name: r.name }));
  const hidden = [set.hidden].flat();
  const all = [...(hidden.includes('claude') ? [] : found.agents), ...theirs.agents.filter((a) => !hidden.includes(a.tool)),
    ...biz.others.filter(() => !hidden.includes('others')).map((o) => ({ tool: 'others', name: o.name, description: o.what, room: o.room }))];
  return { set, biz, table, rooms, all };
}

export function asking(project, home = os.homedir()) {
  const { set, biz, table, rooms, all } = gather(project, home);
  const seen = new Set(Array.isArray(set.roomsSeen) ? set.roomsSeen : []);
  const said = (a) => a.room || biz.agents.get(a.name) || table?.get(a.name)?.works
    || rooms.some((r) => r.id === set.rooms?.[a.name] || r.name === set.rooms?.[a.name]);
  const agents = new Map();
  for (const a of all) {
    if (agents.has(a.name) || seen.has(a.name) || said(a) || ours(a)) continue;
    const room = biz.rooms ? ownRoom(a.description, biz.rooms) : suggestRoom(a.description);
    agents.set(a.name, { name: a.name, room, roomName: rooms.find((r) => r.id === room).name, why: saysRoom(a.description, biz.rooms) ? a.description : '' });
  }
  return { rooms, agents: [...agents.values()], names: [...new Set(all.map((a) => a.name))], custom: !!biz.rooms };
}

// every agent with the room it sits in now, also those already answered for
export function everyone(project, home = os.homedir()) {
  const { set, biz, table, rooms, all } = gather(project, home), agents = new Map();
  for (const a of all) {
    if (agents.has(a.name)) continue;
    const at = rooms.find((r) => r.id === (a.room || biz.agents.get(a.name))) || rooms.find((r) => r.id === set.rooms?.[a.name] || r.name === set.rooms?.[a.name]);
    const works = table?.get(a.name)?.works;
    const room = at?.name || (works ? works.charAt(0).toUpperCase() + works.slice(1) : rooms.find((r) => r.id === (biz.rooms ? ownRoom(a.description, biz.rooms) : suggestRoom(a.description))).name);
    agents.set(a.name, { name: a.name, room, does: a.description ? first(a.description) : '' });
  }
  return [...agents.values()];
}

const first = (s) => { const t = s.split(/(?<=[.?!])\s/)[0]; return t.length > 90 ? `${t.slice(0, 89)}…` : t; };
export const line = (a) => (a.why ? `${a.name}: I put it in ${a.roomName}, from what its file says: “${first(a.why)}”`
  : `${a.name}: Nothing in its file says which room, so I put it in ${a.roomName} for now.`);

// the page's section, or none; only an office the welcome has opened asks
export function newcomers(project, home) {
  if (settings(project).onboard?.step !== 'done') return [];
  const { agents } = asking(project, home);
  if (!agents.length) return [];
  const more = agents.length > SHOWN ? `<p class="meta">And ${agents.length - SHOWN} more.</p>` : '';
  return [`<section class="sec" data-p="1"><div class="head"><h2>New here</h2><span class="big">${agents.length}</span></div>${agents.slice(0, SHOWN).map((a) => `<p class="meta" style="margin-top:8px">${esc(line(a))}</p>`).join('')}${more}<p class="meta" style="margin-top:8px">Tell your agent “keep them there”, or “put ${esc(agents[0].name)} in the ${esc(agents[0].roomName)} room”.</p></section>`];
}
