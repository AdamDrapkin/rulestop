#!/usr/bin/env node
// node bin/week.mjs <project> [on|off]: how much of the week's limit is used, shown in the office. Only Claude Code's
// status line is given that figure, so with the person's yes (on), and where they have no status line, theirs becomes a
// small script that writes it down. off takes it out. With neither, this only says what on would do.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { weekFile } from '../src/week.mjs';
import { Stop, Half, ownSettings, read, stands, on, off, unwritable, userFile } from '../src/week-setup.mjs';

const [project, what] = process.argv.slice(2);
const stop = (why) => { throw new Stop(why); };
try {
  if (!project || (what && !['on', 'off'].includes(what))) stop('use: node bin/week.mjs <project folder> [on|off]');
  const root = path.resolve(project);
  if (!fs.statSync(root, { throwIfNoEntry: false })?.isDirectory()) stop(`there is no folder at ${root}.`);
  ownSettings(root);
  if (what === 'on') {
    const wrote = on();
    if (wrote.settings) console.log(`On. ${userFile()} was changed. The figures show in the office after the next answer in Claude Code, except from a project that has a status line of its own. To undo, run this again with off.`);
    else console.log(wrote.script ? `It was on already. ${userFile()} was not changed; our script was written again.` : 'It was on already. Nothing was changed.');
  } else if (what === 'off') {
    const added = off();
    console.log(!added ? 'Off. There was no status line of ours to take out.' : !added.length ? `Off. The status line is out of ${userFile()}.`
      : `Off. Our script is out of ${userFile()}. What you added to the status line (${added.join(', ')}) stays, with a command that prints nothing in place of ours. Delete the statusLine entry if you want neither.`);
  } else {
    const now = stands(read()), why = now === 'theirs' || now === 'changed' ? '' : unwritable();
    console.log('Nothing was changed. ' + (now === 'on' ? 'It is on. "off" takes it out.'
      : now === 'none' ? `With "on", ${userFile()} gets a status line that runs a small script, which writes the week's and the 5-hour limit figure into ${weekFile(os.homedir())} and prints nothing. "off" takes it out.`
        : `You have a status line already, in ${userFile()}, so this is not offered: it is left as it is.`) + (why ? ` ${why}` : ''));
  }
} catch (e) { console.error((e instanceof Half ? `Not all of "${what}" was done. ` : 'Nothing was changed: ') + e.message); process.exit(1); }
