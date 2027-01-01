// The one way the office opens the person's own notes (tickets, decisions, rules and the like): only a plain file inside the
// project, never a link that leads out of it, never written to, and read again only when the file system says it changed.
// What comes out is plain text with the number of its line. Nothing in it is followed or taken for markup.
import fs from 'node:fs'; import path from 'node:path';
import { mask } from '../mask.mjs';

const MOST = 1 << 20, KEEP = 5000; // assumed: larger than any note a person can read
const kept = new Map();
import { miss } from '../missed.mjs';
const stat = (f) => { try { return fs.lstatSync(f); } catch (e) { miss(e); return null; } };
const inside = (root, f) => { try { const r = fs.realpathSync(f); return r === root || r.startsWith(root + path.sep) ? r : ''; } catch { return ''; } };
const slashes = (f) => f.split(path.sep).join('/');

// a name from a settings file is used only when it stays in the project
export const safeName = (v) => (typeof v === 'string' && v.trim() && v.length < 200 && !path.isAbsolute(v.trim()) && !/^[a-z]:|[\u0000-\u001f\\]/i.test(v.trim()) && !v.split('/').includes('..') ? v.trim().replace(/^\.\//, '').replace(/\/+$/, '') : '');

// comments and fenced examples say nothing, but the lines after them keep their numbers
const blank = (t) => t.replace(/[^\n]/g, '');
const bare = (t) => t.replace(/<!--[\s\S]*?(?:-->|$)/g, blank).replace(/^[ \t]*(```|~~~)[\s\S]*?(?:^[ \t]*\1[ \t]*$|(?![\s\S]))/gm, blank);

// -> null when it is not there, { rel, wrong } when it cannot be used, or { rel, at, raw, lines }
export function open(project, rel) {
  const file = path.join(project, ...rel.split('/')), s = stat(file);
  if (!s) { kept.delete(file); return null; }
  const out = { rel: slashes(rel) };
  const from = s.isSymbolicLink() ? inside(project, file) : file, t = from && from !== file ? stat(from) : s;
  if (!from || !inside(project, path.dirname(file))) return miss(), { ...out, wrong: `${out.rel} is a link that leads out of this project, so it is not opened.` };
  if (!t?.isFile()) return miss(), { ...out, wrong: `${out.rel} is not a plain file, so it is not opened.` };
  if (t.size > MOST) return miss(), { ...out, wrong: `${out.rel} is too large to read here.` };
  const key = `${t.ino}:${t.size}:${t.mtimeMs}:${t.ctimeMs}`, was = kept.get(file);
  if (was?.key === key) return was.got;
  let raw; try { raw = fs.readFileSync(from, 'utf8'); } catch { miss(); return { ...out, wrong: `${out.rel} could not be read.` }; }
  raw = raw.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  const got = { ...out, at: t.mtimeMs, raw, lines: bare(raw).split('\n') };
  if (kept.size > KEEP) kept.clear();
  kept.set(file, { key, got });
  return got;
}
// the first of these that is there
export function first(project, names) { for (const n of names) { const got = open(project, n); if (got) return got; } return null; }
// the plain names in a folder of the project, sorted; none when it is a link leading out
export function names(project, rel) {
  const dir = path.join(project, ...rel.split('/'));
  try { const l = fs.readdirSync(dir).sort((a, b) => a.localeCompare(b, 'en', { numeric: true })); if (inside(project, dir)) return l; miss(); return []; } catch (e) { miss(e); return []; }
}
// words as a person reads them: no marks of the file's own form, nothing that turns the direction of the text round
export function words(v, most = 240) {
  let raw = typeof v === 'object' ? '' : String(v ?? '');
  // a very long line is cut before the patterns run, and a short last word with it, so that no half of a key is left at the end
  if (raw.length > 8000) raw = raw.slice(0, 8000).replace(/\s\S{0,200}$/, '');
  const t = raw.replace(/[\p{Cc}\p{Zl}\p{Zp}\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/gu, ' ').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/\*\*|__|`/g, '').replace(/\s+/g, ' ').trim();
  return cut(mask(t), most);
}
// masked before it is cut short, so that no half of a key is left
function cut(t, most) {
  return t.length > most ? t.slice(0, most - 1).trimEnd() + '\u2026' : t;
}
export const nothing = (v) => /^(?:|none|no|nothing|nobody|no one|n\/?a|not yet|[-\u2013\u2014.?]+)$/i.test(words(v).replace(/\s*\(.*\)$/, '').replace(/\.$/, ''));
// a day that is on the calendar, or ''
export function dayIn(v) {
  for (const [d] of (typeof v === 'string' ? v : '').matchAll(/(?<!\d)\d{4}-\d\d-\d\d(?!\d)/g)) { const t = new Date(d + 'T00:00:00Z'); if (!isNaN(t) && t.toISOString().startsWith(d)) return d; }
  return '';
}
const p2 = (n) => String(n).padStart(2, '0');
export const dayOf = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`; };
// the lines under one "## heading", with their numbers
export function under(got, title) {
  const out = []; let on = false;
  got.lines.forEach((l, i) => { const h = l.match(/^#{1,6}\s+(.*)$/); if (h) on = h[1].trim().replace(/:$/, '').trim().toLowerCase() === title.toLowerCase(); else if (on && l.trim()) out.push({ text: l, line: i + 1 }); });
  return out;
}
export const item = (l) => l.replace(/^\s*(?:[-*+]|\d+[.)])\s+/, '');
export const wrongs = (got) => (got?.wrong ? [got.wrong] : []);
// the names the person gave these files in .rulestop/packs.json, if they did
export function chosen(project, pack, key) {
  const got = open(project, '.rulestop/packs.json');
  try { return safeName(JSON.parse(got.raw)?.[pack]?.[key]); } catch { return ''; }
}
