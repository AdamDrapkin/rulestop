#!/usr/bin/env node
// node bin/look.mjs <project> <agent> key=value ... | roll | undo
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { findAgents } from '../src/finder.mjs';
import { set, shuffle, undo } from '../src/looks.mjs';
import { snapshot } from '../src/model.mjs';
import { suggestRoom, ROOMS } from '../src/rooms.mjs';
import { officeDir, settings } from '../src/store.mjs';
import { HEADS } from '../src/people.mjs';
const [project, name, ...args] = process.argv.slice(2);
const stop = (why) => { console.error('Not saved: ' + why); process.exit(1); };
if (!project || !name || !args.length) stop('use: node bin/look.mjs <project folder> <agent> style=bun glasses=true (or: roll, or: undo)');
const root = path.resolve(project);
if (!fs.statSync(root, { throwIfNoEntry: false })?.isDirectory()) stop(`There is no folder at ${root}.`);
const agent = findAgents(root, os.homedir()).agents.find((a) => a.name === name);
if (!agent) stop('no agent with that name');
const dir = officeDir(root);
try {
  if (args[0] === 'roll') console.log(JSON.stringify(shuffle(dir, name)));
  else if (args[0] === 'undo') console.log(undo(dir, name) ? 'Undone.' : 'Nothing to undo.');
  else {
    const room = ROOMS[settings(root).rooms?.[name]] ? settings(root).rooms[name] : suggestRoom(agent.description);
    const team = snapshot({ project: root }).facts.rooms.find((r) => r.members.some((k) => k.split('#')[0] === name));
    console.log(JSON.stringify(set(dir, name, team?.head || HEADS[room], args.map((a) => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }))));
  }
} catch (e) { stop(e.message); }
