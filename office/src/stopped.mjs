// "Stopped today": actions the rules plugin refused today, from the project's own .rulestop/log, in plain words.
// Only the reason is shown, never what was tried. Without a log there is nothing to say: null.
import fs from 'node:fs'; import path from 'node:path';
import { lastLines } from './readers/record.mjs';
import { plain, dropBrackets } from './sentences.mjs';
import { rulesLog } from './reads.mjs';
const p2 = (n) => String(n).padStart(2, '0');
export function stoppedToday(project, now) {
  const dir = rulesLog(project);
  if (!fs.existsSync(dir)) return null;
  const d = new Date(now), file = path.join(dir, `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}.jsonl`);
  // looked at first: opening a pipe would wait for ever. What is no plain file says nothing, as below
  try { if (fs.lstatSync(file, { throwIfNoEntry: false })?.isFile() === false) return null; } catch { return null; }
  // a log that is there and cannot be opened says nothing: never "none stopped"
  try { fs.closeSync(fs.openSync(file, 'r')); } catch (e) { if (e.code !== 'ENOENT') return null; }
  const lines = lastLines(file, 4 << 20).slice(-2000), said = (v) => (typeof v === 'string' ? v.slice(0, 2000) : '');
  const found = new Map();
  for (const line of lines) {
    let e; try { e = JSON.parse(line); } catch { continue; }
    if (e?.result !== 'block') continue;
    const why = (said(e.why) || said(e.text).split(' What to do: ')[0]).replace(/^Action stopped:\s*/i, '').replace(/^[\w-]+\/[\w-]+:\s*/, '');
    const words = dropBrackets(plain(why)).replace(/[\s:;,.]+$/, '').slice(0, 140) || 'A rule said no';
    found.set(said(e.tried) || said(e.time), { what: words.charAt(0).toUpperCase() + words.slice(1), ms: Date.parse(e.time) || now });
  }
  return [...found.values()].sort((a, b) => b.ms - a.ms);
}
