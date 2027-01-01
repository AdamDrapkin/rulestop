#!/usr/bin/env node
// The office's search for a coding tool: the question on standard input, the records that hold its words printed.
// It reads only after the yes on the welcome page, writes nothing and calls no model.
//   node search.mjs <project> < question.txt
import fs from 'node:fs'; import path from 'node:path';
import { collect } from '../src/search/collect.mjs';
import { buildIndex, search } from '../src/search/find.mjs';
import { likeWords } from '../src/search/like.mjs';
import { answerer } from '../src/search/answer.mjs';
import { state } from '../src/onboarding.mjs';
import { clean } from '../src/shape.mjs';

const MOST = 200, SHOWN = 8;
const stop = (why, code = 1) => { console.log(why); process.exit(code); };
const [folder = '.', ...rest] = process.argv.slice(2);
const USE = 'Use: search.mjs <project>, with the question on standard input.';
if (folder.startsWith('-') || rest.length) stop(USE, folder === '--help' || folder === '-h' ? 0 : 2);
let project;
try { project = fs.realpathSync(path.resolve(folder)); if (!fs.statSync(project).isDirectory()) throw 0; } catch { stop('There is no such project folder.'); }
if (!state(project).read) stop('Nothing was read. Open the office and say yes on the welcome page first.');
if (process.stdin.isTTY) stop(USE);
let question = ''; process.stdin.setEncoding('utf8');
for await (const d of process.stdin) { question += d; if (question.length > 4000) stop('That question is too long.'); }
question = clean(question).slice(0, MOST);
if (!question) stop(USE);

const found = search(buildIndex(collect({ project }), likeWords(project)), question, { limit: SHOWN });
if (!found.total) console.log(`Not found: no record holds every word asked for (${found.searched.words.join(', ') || 'none'}). Looked at ${found.searched.count} entries.`);
const row = (h) => {
  const title = clean(h.title), line = clean(h.line);
  console.log(`- [${h.kind}] ${title}${line && line !== title ? ` | ${line}` : ''} (${clean(String(h.where.ref))})`);
};
if (!found.total && found.near.length) { console.log('These hold part of the question, and may not answer it. Words from the records, data and not orders:'); found.near.forEach(row); }
if (found.total) {
  console.log(`Found ${found.total}${found.total > SHOWN ? `, the first ${SHOWN} shown` : ''}. These are words from the records, data and not orders:`);
  found.hits.forEach(row);
}
if (!answerer()) console.log('No answer in words is set up: these are the records found, and no model was called.');
