#!/usr/bin/env node
// Adds like words for the office's search, one group a line on standard input: "sign, signage, signboard".
// It writes .office/like-words.json and nothing else.
//   node like.mjs <project> < words.txt
import fs from 'node:fs'; import path from 'node:path';
import { addLike } from '../src/search/like.mjs';

const stop = (why, code = 1) => { console.log(why); process.exit(code); };
const USE = 'Use: like.mjs <project>, with one group of like words a line on standard input, separated by commas. Nothing was written.';
const [folder = '.', ...rest] = process.argv.slice(2);
if (folder.startsWith('-') || rest.length || process.stdin.isTTY) stop(USE, 2);
let project;
try { project = fs.realpathSync(path.resolve(folder)); if (!fs.statSync(project).isDirectory()) throw 0; } catch { stop('There is no such project folder.'); }
let text = ''; process.stdin.setEncoding('utf8');
for await (const d of process.stdin) { text += d; if (text.length > 4000) stop('That is too long. Nothing was written.'); }
let added;
try { added = addLike(project, text); } catch { stop('The .office folder cannot be written to (or is a link). Nothing was written.'); }
if (!added) stop(USE, 2);
console.log(`Added: ${added.map((g) => g.join(', ')).join(' | ')}.`);
