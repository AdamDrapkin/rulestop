// Our eight agents, for a person with few or none. The files are in team/; only these names are ever written, and only
// into the project's own .claude/agents. Nothing that is there is written over.
import fs from 'node:fs'; import path from 'node:path';
import { claudeAgents } from './reads.mjs';

// their rooms and their first looks
export const OURS = {
  fran: { name: 'Fran', role: 'Project lead', room: 'planning', look: { skin: '#f6c6a4', hair: '#7b4a2c', style: 'ponytail', shirt: '#d19a2f', cloth: 'cardigan', grin: true } },
  margot: { name: 'Margot', role: 'Reviewer', room: 'design', look: { skin: '#f6c6a4', hair: '#9a4f2a', style: 'curly', shirt: '#b6577a', cloth: 'scarf', big: true } },
  ash: { name: 'Ash', role: 'Researcher', room: 'helping', look: { skin: '#f6c6a4', hair: '#c69a62', style: 'spiky', shirt: '#9d8cc8', cloth: 'hoodie', grin: true } },
  vera: { name: 'Vera', role: 'Auditor', room: 'audit', look: { skin: '#d9a273', hair: '#26222a', style: 'bun', shirt: '#7a52a8', cloth: 'blazer' } },
  wren: { name: 'Wren', role: 'Money and usage', room: 'money', look: { skin: '#f5cfae', hair: '#3a3436', style: 'long', shirt: '#4f7fb0', cloth: 'waistcoat', glasses: true, flat: true } },
  bob: { name: 'Bob', role: 'Builder', room: 'building', look: { skin: '#f4c09a', hair: '#8a4f2b', style: 'bald', shirt: '#6f9a6b', cloth: 'dungarees', beard: true, pencil: true } },
  ivy: { name: 'Ivy', role: 'Checker', room: 'checking', look: { skin: '#f6c9a8', hair: '#1f1d24', style: 'fringe', shirt: '#4f8fa3', cloth: 'coat' } },
  cora: { name: 'Cora', role: 'Writer', room: 'writing', look: { skin: '#b97a50', hair: '#4a2c20', style: 'curly', shirt: '#d89a3c', cloth: 'wrap', earrings: true } },
};
// the lead is no file: it is the chat the person types in, which gets this name and look in the office
export const LEAD = { name: 'Nash', role: 'Lead', look: { skin: '#f3c7a0', hair: '#1d1b22', style: 'swept', shirt: '#4a5a96', cloth: 'roll' } };
export const text = (key) => fs.readFileSync(new URL(`../team/${key}.md`, import.meta.url), 'utf8');
const CAN = [[/\b(Read|Grep|Glob)\b/, 'read and search files'], [/\bWeb(Search|Fetch)\b/, 'search and open web pages'], [/\b(Write|Edit)\b/, 'write and change files'], [/\bBash\b/, 'run commands']];
export const may = (key) => { const tools = text(key).match(/^tools:(.*)$/m)[1]; return 'May ' + CAN.filter(([re]) => re.test(tools)).map(([, t]) => t).join(', ') + '.'; };

// all eight team files are there to be read; with one missing, there is no such step
const whole = () => { try { for (const key of Object.keys(OURS)) may(key); return true; } catch { return false; } };
const at = (f) => fs.lstatSync(f, { throwIfNoEntry: false });
// why nothing at all may be written there, or nothing
function refused(project) {
  for (const f of [path.join(project, '.claude'), claudeAgents(project)]) {
    let s; try { s = at(f); } catch { return `${f} could not be looked at, so nothing is written.`; }
    if (s?.isSymbolicLink()) return `${f} is a link to somewhere else, so nothing is written.`;
    if (s && !s.isDirectory()) return `${f} is not a folder, so nothing is written.`;
  }
  return '';
}
// taken: the names of every agent the office already knows of
export function plan(project, taken) {
  const why = refused(project), has = new Set(taken.map((n) => String(n).split(':').pop().toLowerCase())), write = [], left = [];
  if (why || !whole()) return { why, write, left };
  let there = []; try { there = fs.readdirSync(claudeAgents(project)).map((n) => n.toLowerCase()); } catch {}
  for (const [key, o] of Object.entries(OURS)) {
    const file = path.join(claudeAgents(project), key + '.md');
    if (there.includes(key + '.md')) left.push({ key, name: o.name, why: at(file)?.isSymbolicLink() ? 'there is a link where its file would go' : 'a file of that name is already there' });
    else if (has.has(key)) left.push({ key, name: o.name, why: 'you already have an agent of that name' });
    else write.push({ key, name: o.name, role: o.role, file, may: may(key) });
  }
  return { why, write, left };
}
export function put(project, taken, names) {
  const p = plan(project, taken), written = [], left = [...p.left];
  let why = p.why;
  // write: what could still be written. After a press it is nothing; the card shows why and what was left
  const done = () => ({ why, write: [], written, left });
  if (why) return done();
  try { fs.mkdirSync(claudeAgents(project), { recursive: true }); } catch { why = `${claudeAgents(project)} could not be made, so nothing is written.`; return done(); }
  for (const a of p.write.filter((x) => names.includes(x.key))) {
    try {
      why = refused(project);
      if (why) break;
      fs.writeFileSync(a.file, text(a.key), { flag: 'wx' }); // fails on anything already there, a link too
      written.push(a);
    } catch { left.push({ key: a.key, name: a.name, why: 'it could not be written' }); }
  }
  return done();
}

// what we gave by name (role, room, look) stays only while that name is still in the file we wrote, and the file still says
// what we wrote: its description line, or the text below it. Both changed: it is another agent. -> the names to take it back from
const line = (t, k) => (t.match(new RegExp(`^${k}:.*$`, 'm')) || [''])[0].trim();
const below = (t) => t.replace(/\r\n/g, '\n').split(/^---$/m).slice(2).join('---').trim();
const still = (t, o) => line(t, 'name') === line(o, 'name') && (line(t, 'description') === line(o, 'description') || below(t) === below(o));
export function notOurs(project, given) {
  try { if (!at(claudeAgents(project))) return []; } catch { return []; } // the whole folder is away (another branch, say): nothing is forgotten
  return Object.entries(given && typeof given === 'object' ? given : {}).filter(([name, key]) => {
    if (!Object.hasOwn(OURS, key) || OURS[key].name !== name) return false;
    const file = path.join(claudeAgents(project), key + '.md');
    try { const s = at(file); return !s || !s.isFile() || !still(fs.readFileSync(file, 'utf8'), text(key)); } catch { return false; } // cannot tell: left as it is
  }).map(([name]) => name);
}
