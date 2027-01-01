#!/usr/bin/env node
// node bin/code.mjs <project folder>   shows the phone's address as a code for the phone's camera, on this screen only
import fs from 'node:fs'; import path from 'node:path';
import { phoneOf } from '../src/phone.mjs';
import { agreed } from '../src/yes.mjs';
import { readPlain } from '../src/store.mjs';
import { matrix, draw } from '../src/qr.mjs';
const stop = (why) => { console.error('No code: ' + why); process.exit(1); };
const given = process.argv[2];
if (!given) stop('use: node bin/code.mjs <project folder>');
const root = path.resolve(given);
if (!fs.statSync(root, { throwIfNoEntry: false })?.isDirectory()) stop(`There is no folder at ${root}.`);
if (!process.stdout.isTTY) stop('it holds your key, so it is shown only on the screen, never into a file or another program.');
const name = phoneOf(fs.realpathSync(root));
if (!name) stop('the phone is not turned on for this project. See "On your phone, only for you" in the README.');
// read only: nothing is made or written here
let key = '';
try { key = readPlain(path.join(root, '.office', 'key'), 1024).toString('utf8').trim(); } catch {}
if (!/^[0-9a-f]{48}$/.test(key)) stop('this project has no key yet. Start the office for it once.');
if (!agreed(fs.realpathSync(root), 'phone')) stop('nobody has said yes to this office on this computer. Open it once and say yes on the welcome page.');
let code = '';
try { code = draw(matrix(`https://${name}/#k=${key}`)); } catch (e) { stop(e.message); }
const body = `${code}
Point the phone's camera at it, with Tailscale on. If the page asks for the address, type it or copy it.
This was not tried on a real phone.
This picture holds the key to your office: let nobody else photograph it, and clear the screen after (type clear; on a Mac, Command-K also clears what scrolled away).
`;
// a code that has wrapped or partly scrolled away cannot be read: say how wide and tall the window must be, and show none where it is known to be smaller
const seen = (l) => l.replace(/\x1b\[[0-9;]*m/g, '').length;
const wide = Math.max(...code.split('\n').map(seen)), cols = process.stdout.columns || 80, rows = process.stdout.rows;
// the lines it takes in a window at least as wide as the code
const need = body.split('\n').reduce((n, l) => n + Math.max(1, Math.ceil(seen(l) / Math.max(cols, wide))), 0) + 1;
if (cols < wide) process.stdout.write(`No code yet: the window must be at least ${wide} columns wide and ${need} lines tall, and this one has ${cols} columns. Make it wider, or the text smaller, and run the command again.\n`);
else if (rows && rows < need) process.stdout.write(`No code yet: the window must be at least ${need} lines tall, and this one has ${rows}. Make it taller, or the text smaller, and run the command again.\n`);
else process.stdout.write(`The window must be at least ${need} lines tall.\n${body}`);
