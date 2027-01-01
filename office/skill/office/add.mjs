#!/usr/bin/env node
// The agent's way to put a line on one of the person's cards. It goes through the same checks as the page.
//   node add.mjs <project>                        names the cards
//   node add.mjs <project> "<card>" < line.json   adds one line, read from standard input, never from the command line
import fs from 'node:fs'; import path from 'node:path';
import { list, addEntry, KINDS, No } from '../../src/records.mjs';

const [folder = '.', card] = process.argv.slice(2);
const stop = (why) => { console.log(why); process.exit(1); };
const project = fs.realpathSync(path.resolve(folder)), { parts } = list(project);
if (card === undefined) console.log(parts.length ? parts.map((p) => `${p.name} (${KINDS[p.kind]})`).join('\n') : 'There are no cards yet. The person makes them under "Dashboard" in the office.');
else {
  const part = parts.find((p) => p.name.toLowerCase() === card.toLowerCase());
  if (!part) stop(`There is no card by that name. The cards are: ${parts.map((p) => p.name).join(', ') || 'none yet'}.`);
  let text = ''; process.stdin.setEncoding('utf8');
  for await (const d of process.stdin) { text += d; if (text.length > 4000) stop('That line is too long.'); }
  let b; try { b = JSON.parse(text); } catch { stop('Send one line as JSON, such as {"text":"the Miller job","date":"2027-01-08"}.'); }
  try { addEntry(project, part.id, b, 'agent'); console.log(`Added to ${part.name}, marked as added by your agent.`); }
  catch (e) { stop(e instanceof No ? e.message : 'That could not be done.'); }
}
