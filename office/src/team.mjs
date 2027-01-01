// The project's table of agents, TEAM.md, as far as the floor needs it: whom each agent works as and reports to. Only read.
import fs from 'node:fs'; import path from 'node:path';

const cells = (line) => line.trim().replace(/^\||(?<!\\)\|$/g, '').split(/(?<!\\)\|/).map((c) => c.trim());
const plain = (c) => (c || '').replace(/[`*]/g, '').replace(/\\\|/g, '|').trim().slice(0, 40);

// a Map of agent name to { works, reports }, or null when no row names a role or a lead: the floor then stays as it was
export function team(project) {
  let lines;
  try {
    const file = path.join(project, 'TEAM.md'), s = fs.lstatSync(file);
    if (!s.isFile() || s.size > 256 << 10) return null;
    lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
  } catch { return null; }
  const at = lines.findIndex((l) => { const h = cells(l).map((c) => c.toLowerCase()); return h[0] === 'name' && h.includes('what it does'); });
  if (at < 0) return null;
  const heads = cells(lines[at]).map((c) => c.toLowerCase()), out = new Map();
  let said = false;
  for (let i = at + 2; i < lines.length && lines[i].includes('|'); i++) {
    const row = cells(lines[i]), of = (h) => plain(row[heads.indexOf(h)]);
    const name = of('name'), works = of('works as'), reports = of('reports to');
    said ||= !!(works || reports);
    if (name) out.set(name, { works: works || name, reports });
  }
  return said ? out : null;
}
export const roleId = (role) => (role.toLowerCase() === 'lead' ? 'lead' : 'k-' + role.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').slice(0, 40));
