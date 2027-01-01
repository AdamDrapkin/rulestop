#!/usr/bin/env node
// Writes down a cloud session, so that the office can show it. The words come on standard input, never the command line.
//   node cloud.mjs <project> start < {"name":"Nora","job":"build the booking form","role":"builder","lead":"Pia","room":"..."}
//   node cloud.mjs <project> news  < {"name":"Nora"}
//   node cloud.mjs <project> waiting < {"name":"Nora"}      (it waits for the person)
//   node cloud.mjs <project> end   < {"name":"Nora"}
import fs from 'node:fs'; import path from 'node:path';
import { note } from '../src/cloudfile.mjs';

const [folder = '.', event] = process.argv.slice(2);
const stop = (why) => { console.log(why); process.exit(1); };
let text = ''; process.stdin.setEncoding('utf8');
for await (const d of process.stdin) { text += d; if (text.length > 4000) stop('That is too long. Nothing was written.'); }
let said; try { said = JSON.parse(text); } catch { stop('Send one line as JSON, such as {"name":"Nora","job":"build the booking form"}. Nothing was written.'); }
try { const { name, cut, also } = note(fs.realpathSync(path.resolve(folder)), event, said);
  console.log(`Written down for the office${name === said.name ? '' : ` as ${name}. Use that name for its news`}.${cut ? ' Words that could point at a person, a machine or a way in are now three dots.' : ''}${also.map((w) => ` ${w}`).join('')}`); }
catch (e) { stop(e.message); }
