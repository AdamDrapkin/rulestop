#!/usr/bin/env node
// node office.mjs open|close|welcome <project folder>
import fs from 'node:fs'; import path from 'node:path';
import { start, stop, address, openInBrowser, aside, asideLine, waiting } from '../../src/running.mjs';
import { state, again } from '../../src/onboarding.mjs';
import { privateOf } from '../../src/phone.mjs';
import { agreed } from '../../src/yes.mjs';

const [what, folder = '.'] = process.argv.slice(2);
if (!['open', 'close', 'welcome'].includes(what)) { console.error('Say open, close or welcome, then the project folder.'); process.exit(1); }
if (!fs.statSync(path.resolve(folder), { throwIfNoEntry: false })?.isDirectory()) { console.error(`There is no folder at ${path.resolve(folder)}.`); process.exit(1); }
const project = fs.realpathSync(path.resolve(folder));
try {
  if (what === 'close') console.log((await stop(project)) ? `The office for ${path.basename(project)} is closed.` : `No office is running for ${path.basename(project)}.`);
  else {
    if (what === 'welcome') again(project);
    const { port, already } = await start(project), url = address(project, port);
    const shown = await openInBrowser(url);
    console.log(`${already ? 'The office was already running.' : 'The office is started.'} ${shown ? 'Opened in your browser.' : 'The browser did not open; use the address.'}\nYour office: ${url}`);
    if (privateOf(project) && agreed(project, 'private')) console.log(asideLine(project, await aside(port), port));
    for (const line of Object.values(waiting(project))) console.log(line);
    if (state(project).step !== 'done') console.log('WELCOME: the welcome page leads from here. Now wait for the person on the page.');
  }
} catch (e) { console.error('The office could not ' + (what === 'close' ? 'close' : 'start') + ': ' + e.message); process.exit(1); }
