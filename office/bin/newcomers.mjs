#!/usr/bin/env node
// Who has no room you have said yet, and the answer. It writes .office/settings.json, nothing else.
//   node newcomers.mjs <project>                 lists them
//   node newcomers.mjs <project> who             lists every agent with its room
//   node newcomers.mjs <project> <name> keep     leaves them where they are ("all keep": everyone listed)
//   node newcomers.mjs <project> <name> <room>   puts them in that room
import fs from 'node:fs'; import path from 'node:path';
import { asking, everyone, line } from '../src/newcomers.mjs';
import { change, settings } from '../src/store.mjs';

const stop = (why, code = 1) => { console.log(why); process.exit(code); };
const [folder = '.', name, room, ...rest] = process.argv.slice(2);
if (folder === '--help' || folder === '-h' || rest.length || (name !== undefined && name !== 'who' && room === undefined)) stop('Use: newcomers.mjs <project> [who | <name> keep | <name> <room> | all keep]', folder.startsWith('-') ? 0 : 2);
let project;
try { project = fs.realpathSync(path.resolve(folder)); if (!fs.statSync(project).isDirectory()) throw 0; } catch { stop('There is no such project folder.'); }
if (name === 'who' && room === undefined) {
  const all = everyone(project);
  stop(all.length ? all.map((a) => `${a.name}: ${a.room}; ${a.does ? `its file says: “${a.does}”` : 'its file says nothing'}`).join('\n') : 'No agent was found.', 0);
}
const now = asking(project);
if (name === undefined) stop(now.agents.length ? `${now.agents.map(line).join('\n')}\nRooms: ${now.rooms.map((r) => r.name).join(', ')}` : 'Nobody is waiting for a room.', 0);
const who = name === 'all' && room === 'keep' ? now.agents.map((a) => a.name) : [name];
if (name !== 'all' && !now.names.includes(name)) stop('No agent has that name. Nothing was changed.');
const to = room === 'keep' ? null : now.rooms.find((r) => r.name.toLowerCase() === room.toLowerCase() || r.id === room.toLowerCase());
if (room !== 'keep' && !to) stop(`There is no room of that name. Nothing was changed. The rooms are ${now.rooms.map((r) => r.name).join(', ')}.`);
const rooms = { ...settings(project).rooms };
for (const n of who) {
  const at = to || now.agents.find((a) => a.name === n);
  if (!at) continue; // already answered: nothing to keep
  // the person's own rooms go by name, so that a room moved in the list keeps its people
  const id = to ? to.id : at.room;
  rooms[n] = now.custom ? now.rooms.find((r) => r.id === id).name : id;
}
change(project, { rooms });
console.log(who.length ? `Done: ${who.join(', ')}.` : 'Nobody is waiting for a room.');
