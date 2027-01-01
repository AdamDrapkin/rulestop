// Agents made for other coding tools: only each tool's own documented agent folders (pages in the README), and of each
// file only its name and description. Nothing outside the folder is opened.
import fs from 'node:fs'; import path from 'node:path';
import { header, once, field, NOT_NAMES, README } from './finder.mjs';

const MOST = 200; // files of one folder; assumed
export const TOOLS = [
  { id: 'codex', label: 'Codex', project: '.codex/agents', home: '.codex/agents', ext: /\.toml$/, needs: ['name', 'description'] },
  { id: 'cursor', label: 'Cursor', project: '.cursor/agents', home: '.cursor/agents', ext: /\.md$/, needs: [] },
  { id: 'gemini', label: 'Gemini command', project: '.gemini/agents', home: '.gemini/agents', ext: /\.md$/, needs: ['name', 'description'] },
  { id: 'copilot', label: 'GitHub Copilot', project: '.github/agents', home: '.copilot/agents', ext: /(\.agent)?\.md$/, needs: ['description'] },
  { id: 'opencode', label: 'OpenCode', project: '.opencode/agents', home: '.config/opencode/agents', ext: /\.md$/, needs: [], deep: true },
];
const clean = (v, max) => String(v).replace(/[\u0000-\u001f#]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);

// TOML: the two keys at the top level, a byte at a time, stopping once both are found or a table starts
function toml(file) {
  const fd = fs.openSync(file, 'r'), one = Buffer.alloc(1), bytes = [], out = {};
  let open = '', key = '', held = [];
  const basic = (s) => { try { return JSON.parse(`"${s}"`); } catch { return s; } };
  const done = () => out.name !== undefined && out.description !== undefined;
  // one line; true when nothing further is wanted
  const take = (line) => {
    if (open) {
      const end = line.indexOf(open);
      if (key) held.push(end < 0 ? line : line.slice(0, end));
      if (end >= 0) { if (key) out[key] = held.join(' '); open = ''; }
      return done();
    }
    const t = line.trim();
    if (t.startsWith('[')) return true;
    const m = t.match(/^([A-Za-z0-9_-]+)\s*=\s*(.*)$/);
    if (!m) return false;
    const [, k, v] = m, wanted = k === 'name' || k === 'description', many = v.startsWith('"""') ? '"""' : v.startsWith("'''") ? "'''" : '';
    if (many) {
      const rest = v.slice(3), end = rest.indexOf(many);
      if (end >= 0) { if (wanted) out[k] = rest.slice(0, end); } else { open = many; key = wanted ? k : ''; held = wanted ? [rest] : []; }
    } else if (wanted) {
      const s = v.match(/^"((?:\\.|[^"\\])*)"/), l = v.match(/^'([^']*)'/);
      if (s) out[k] = basic(s[1]); else if (l) out[k] = l[1];
    }
    return done();
  };
  try {
    for (let n = 0; n < 65536 && fs.readSync(fd, one, 0, 1, null); n++) {
      if (one[0] !== 10) { bytes.push(one[0]); continue; }
      const line = Buffer.from(bytes).toString('utf8').replace(/\r$/, ''); bytes.length = 0;
      if (take(line)) return out;
    }
    if (bytes.length) take(Buffer.from(bytes).toString('utf8'));
    return out;
  } finally { fs.closeSync(fd); }
}
// every file of one agent folder, by name only: [path inside it, path on disk]
function files(root, deep, dir = root, parts = [], out = []) {
  let list; try { list = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  for (const e of list.sort((a, b) => a.name.localeCompare(b.name))) {
    const f = path.join(dir, e.name), rel = [...parts, e.name];
    if (e.isDirectory()) { if (deep && parts.length < 3) files(root, deep, f, rel, out); continue; }
    out.push([rel.join('/'), f]);
  }
  return out;
}
// the file's real path, or why it is not read
function inside(root, f) {
  try {
    const file = fs.realpathSync(f);
    if (!file.startsWith(root + path.sep)) return { why: 'a link that leads out of the agent folder' };
    return fs.statSync(file).isFile() ? { file } : { why: 'not a file' };
  } catch { return { why: fs.lstatSync(f, { throwIfNoEntry: false })?.isSymbolicLink() ? 'a link that points at nothing' : 'could not be read' }; }
}
export function findOthers(project, home) {
  const agents = [], broken = [], cut = [], seen = new Set();
  for (const tool of TOOLS) {
    const taken = new Map();
    for (const [from, base] of [['project', project], ['home', home]]) {
      const where = from === 'project' ? 'this project' : 'your home folder', no = (file, why) => broken.push({ tool: tool.id, file: `${where}: ${file}`, why });
      let root, real;
      try { root = path.join(fs.realpathSync(base), tool[from]); real = fs.realpathSync(root); } catch { continue; }
      if (seen.has(real)) continue; // the project is the home folder
      seen.add(real);
      if (real !== root) { no(tool[from], 'the agent folder is a link to somewhere else'); continue; }
      const theirs = files(root, tool.deep).filter(([rel]) => tool.ext.test(rel) && !README.test(path.basename(rel)));
      if (theirs.length > MOST) cut.push({ tool: tool.id, file: `${where}: ${tool[from]}`, more: theirs.length - MOST });
      for (const [rel, at] of theirs.slice(0, MOST)) {
        const { file, why } = inside(root, at);
        if (!file) { no(rel, why); continue; }
        try {
          let got;
          if (rel.endsWith('.toml')) got = once(file, toml);
          else {
            const h = header(file);
            if (!h) { no(rel, 'no header at the top'); continue; }
            got = { name: field(h, 'name'), description: field(h, 'description') };
          }
          const description = clean(got.description || '', 200);
          // where the tool does not ask for a name, the file's own name is it
          const name = clean(got.name || (tool.needs.includes('name') ? '' : rel.replace(tool.ext, '')), 60);
          if (!name || NOT_NAMES.includes(name)) { no(rel, 'no usable name'); continue; }
          if (!description && tool.needs.includes('description')) { no(rel, 'no description'); continue; }
          const n = (taken.get(name) || 0) + 1; taken.set(name, n);
          agents.push({ tool: tool.id, name, id: `@${tool.id}:${name}${n > 1 ? `~${n}` : ''}`, description, from });
        } catch { no(rel, 'could not be read'); }
      }
    }
  }
  return { agents, broken, cut };
}
