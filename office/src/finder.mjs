// Finds agent files. Reads the header of each (name, description) and stops there.
import fs from 'node:fs'; import path from 'node:path';
import { write } from './store.mjs';
import { pluginFiles } from './plugins.mjs';
import { claudeAgents } from './reads.mjs';
export const NOT_NAMES = ['__proto__', 'constructor', 'prototype'];
export const README = /^readme(\.agent)?\.md$/i; // a note about the folder, not an agent
// what was last read of a file, whole or broken, kept until the file changes: its size, its times and which file it is
const kept = new Map(), MOST_KEPT = 20000; // assumed; past it everything is read once more
export function once(file, read) {
  const s = fs.statSync(file), stamp = `${s.dev} ${s.ino} ${s.size} ${s.mtimeMs} ${s.ctimeMs}`, had = kept.get(file);
  if (had?.stamp === stamp) return had.got;
  const got = read(file);
  if (kept.size >= MOST_KEPT) kept.clear();
  kept.set(file, { stamp, got });
  return got;
}
export const header = (file) => once(file, readHeader);
function readHeader(file) {
  const fd = fs.openSync(file, 'r'), one = Buffer.alloc(1), bytes = [];
  const lines = [];
  try {
    // one byte at a time, so nothing after the closing fence is ever read
    for (let n = 0; n < 16384 && fs.readSync(fd, one, 0, 1, null); n++) {
      if (one[0] !== 10) { bytes.push(one[0]); continue; }
      const line = Buffer.from(bytes).toString('utf8').replace(/^\uFEFF/, '').replace(/\r$/, ''); bytes.length = 0;
      if (!lines.length && line.trim() !== '---') return null;
      if (lines.length && line.trim() === '---') return lines.slice(1);
      lines.push(line);
    }
    return lines.length && Buffer.from(bytes).toString().trim() === '---' ? lines.slice(1) : null;
  } finally { fs.closeSync(fd); }
}
export function field(lines, key) {
  const i = lines.findIndex((l) => l.startsWith(key + ':'));
  if (i < 0) return '';
  let v = lines[i].slice(key.length + 1).trim();
  if (/^[|>][+-]?$/.test(v) || !v) {
    const rest = [];
    for (let k = i + 1; k < lines.length && /^(\s|$)/.test(lines[k]); k++) rest.push(lines[k].trim());
    v = rest.join(' ').trim();
  } else v = v.replace(/^(["'])(.*)\1$/, '$2');
  return v.replace(/\\n.*$/, '').replace(/\s+/g, ' ').trim().slice(0, 200);
}
export function* agentFiles(dir, depth = 0, cannot = () => {}) {
  let list; try { list = fs.readdirSync(dir, { withFileTypes: true }); } catch (e) { if (e.code !== 'ENOENT' && e.code !== 'ENOTDIR') cannot(dir); return; }
  for (const e of list.sort((a, b) => a.name.localeCompare(b.name))) {
    const f = path.join(dir, e.name);
    if (e.name.endsWith('.md')) yield f; else if (e.isDirectory() && depth < 3) yield* agentFiles(f, depth + 1, cannot);
  }
}
// the project's own agent files that lie outside it through a link, and whether .rulestop does. They are read all the
// same; the page says so.
export function linkedOut(project) {
  const root = fs.realpathSync(project), out = (f) => { try { return !fs.realpathSync(f).startsWith(root + path.sep); } catch { return false; } };
  const dir = claudeAgents(root), whole = out(dir);
  let files = 0;
  for (const f of agentFiles(dir)) {
    if (README.test(path.basename(f))) continue;
    if (whole || (fs.lstatSync(f, { throwIfNoEntry: false })?.isSymbolicLink() && out(f))) files++;
  }
  return { files, rules: out(path.join(root, '.rulestop')) };
}
export function findAgents(project, home) {
  const agents = [], broken = [], taken = new Map();
  let unread = false; const cannot = () => { unread = true; };
  for (const [from, root] of [['project', project], ['home', home]]) {
    for (const f of agentFiles(claudeAgents(root), 0, cannot)) {
      const file = from + ': ' + path.basename(f);
      if (README.test(path.basename(f))) continue;
      try {
        if (!fs.statSync(f).isFile()) { broken.push({ file, why: 'not a file' }); continue; } // opening a pipe would wait for ever
        const h = header(f);
        if (!h) { broken.push({ file, why: 'no header at the top' }); continue; }
        const name = field(h, 'name').slice(0, 60);
        if (!name || NOT_NAMES.includes(name)) { broken.push({ file, why: 'no usable name' }); continue; }
        // two files with one name both stay: the first keeps the name as its id (records belong to it), the next gets a number
        const n = (taken.get(name) || 0) + 1; taken.set(name, n);
        agents.push({ name, id: n > 1 ? `${name}~${n}` : name, description: field(h, 'description'), from });
      } catch { broken.push({ file, why: 'could not be read' }); }
    }
  }
  // a plugin's agent goes by plugin:name (plugin:folder:name in a subfolder), which is what its records carry
  for (const { plugin, files: list } of pluginFiles(fs.realpathSync(project), home)) {
    for (const { file: f, parts, stem } of list) {
      const file = `from ${plugin}: ${stem}.md`;
      if (README.test(`${stem}.md`)) continue;
      try {
        if (!fs.statSync(f).isFile()) { broken.push({ file, why: 'not a file' }); continue; }
        const h = header(f);
        if (!h) { broken.push({ file, why: 'no header at the top' }); continue; }
        const own = field(h, 'name') || stem, name = [plugin, ...parts, own].join(':').slice(0, 130);
        if (NOT_NAMES.includes(own) || taken.has(name)) continue;
        taken.set(name, 1);
        agents.push({ name, id: name, description: field(h, 'description'), from: 'plugin', plugin });
      } catch { broken.push({ file, why: 'could not be read' }); }
    }
  }
  return { agents: agents.sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true })), broken, unread };
}
export function writeFound(file, found) { fs.mkdirSync(path.dirname(file), { recursive: true }); write(file, JSON.stringify(found, null, 1)); }
