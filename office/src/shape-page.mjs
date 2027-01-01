// What the person's layout file (shape.mjs reads and checks it) changes on the page: the name, rooms and hidden panels,
// the groups of planned work, and the steps of the bottom bar. Nothing here throws: a fault leaves the usual page.
import fs from 'node:fs'; import path from 'node:path';
import { ROOMS, suggestRoom } from './rooms.mjs';
import { readShape } from './shape.mjs';

const LINES = 8, GROUPS = 6, STEPS = 5, WRONG = 12, BYTES = 256 << 10;
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const list = (v) => (Array.isArray(v) ? v.filter(Boolean) : []);
const str = (v) => (typeof v === 'string' ? v.trim() : '');
const meta = (text, style = '') => `<p class="meta"${style ? ` style="${style}"` : ''}>${text}</p>`;
const sec = (title, big, body, p) => `<section class="sec" data-p="${p}"><div class="head"><h2>${title}</h2><span class="big">${big}</span></div>${body}</section>`;

export function layoutOf(project, read = readShape) {
  try { const r = read(project); return { shape: r?.shape || null, wrong: list(r?.wrong) }; } catch { return { shape: null, wrong: [] }; }
}

// the business file as read, with the layout's name, rooms and panels over it
export function merge(biz, shape) {
  if (!shape) return biz;
  try {
    const out = { ...biz, name: str(shape.name) || biz.name, panels: { ...biz.panels } };
    for (const [k, v] of Object.entries(shape.panels || {})) if (typeof v === 'boolean') out.panels[k] = v;
    delete out.panels.needs; // what waits for the person always shows
    const names = list(shape.rooms).map((r) => str(r.name ?? r)).filter(Boolean);
    if (names.length) {
      out.rooms = names.map((name, i) => { const id = Object.keys(ROOMS)[i] || 'r' + (i + 1); // a business's own rooms keep their words, found by name or else by place
        const own = biz.rooms?.find((r) => r.name.toLowerCase() === name.toLowerCase()) || biz.rooms?.[i];
        return { id, name, words: own?.words || [], ...(biz.rooms ? {} : { usual: true }), ...(ROOMS[id] ? {} : { kind: suggestRoom(name) }) }; });
      // an id stands for a place in the list, so whoever was sent to a room follows it by its name
      const was = (id) => (biz.rooms ? biz.rooms.find((r) => r.id === id)?.name : ROOMS[id]?.name);
      const to = (id) => out.rooms.find((r) => r.name.toLowerCase() === was(id)?.toLowerCase())?.id;
      out.agents = new Map([...biz.agents].map(([a, id]) => [a, to(id)]).filter(([, id]) => id));
      out.others = biz.others.map((o) => ({ ...o, room: o.room ? to(o.room) || null : null }));
    }
    return out;
  } catch { return biz; }
}

// whether a word of the line begins with these words
const begins = (text, w) => new RegExp(`(?<![\\p{L}\\p{N}])${w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'u').test(text);

function groupsPanel(shape, work) {
  const jobs = list(shape.jobs).filter((j) => str(j.text)), planned = list(work?.planned?.lines).filter((l) => str(l.text));
  const groups = list(shape.groups).filter((g) => str(g.name)).slice(0, GROUPS).map((g) => ({ name: str(g.name), later: g.later === true, why: str(g.why), words: list(g.words).map((w) => str(w).toLowerCase()).filter(Boolean), jobs: [] }));
  if (!jobs.length && !list(shape.groups).length) return '';
  const other = { name: 'Other', jobs: [] };
  const named = (n) => groups.find((g) => g.name.toLowerCase() === str(n).toLowerCase());
  for (const j of jobs) (named(j.group) || other).jobs.push(str(j.text));
  for (const l of planned) (groups.find((g) => g.words.some((w) => begins(l.text.toLowerCase(), w))) || other).jobs.push(str(l.text));
  const unread = Math.max(0, (work?.planned?.total || 0) - list(work?.planned?.lines).length);
  const part = (g, cut = 0) => {
    const more = Math.max(0, g.jobs.length - LINES) + cut;
    return meta(esc(g.name), 'font-weight:600;margin-top:10px') + (g.why ? meta(`Why: ${esc(g.why)}`, 'overflow-wrap:anywhere') : '') + (g.jobs.length ? g.jobs.slice(0, LINES).map((t) => meta(esc(t), 'overflow-wrap:anywhere')).join('') : meta('Nothing here.')) + (more ? meta(`And ${more} more.`) : '');
  };
  const now = groups.filter((g) => !g.later), later = groups.filter((g) => g.later);
  const body = now.map((g) => part(g)).join('') + (other.jobs.length || unread ? part(other, unread) : '')
    + (later.length ? meta('These can wait', 'font-weight:600;margin-top:16px') + later.map((g) => part(g)).join('') : '');
  return sec('What is planned', jobs.length + planned.length + unread || 'None', body || meta('Nothing is planned.'), 'layout-groups');
}

// the entries of a file inside the project, or null when it may not or cannot be read
function entries(project, file) {
  const hidden = (p) => p.split(/[\\/]/).some((s) => s.startsWith('.'));
  const kind = (p) => /\.(md|txt|csv|json)$/i.exec(p)?.[1].toLowerCase();
  if (path.isAbsolute(file) || hidden(file) || !kind(file)) return { why: 'cannot be read' };
  try {
    const root = fs.realpathSync(project), real = fs.realpathSync(path.join(root, file)), inside = path.relative(root, real);
    const s = fs.statSync(real);
    if (path.isAbsolute(inside) || hidden(inside) || !kind(inside) || !s.isFile() || s.size > BYTES) return { why: 'cannot be read' };
    const text = fs.readFileSync(real, 'utf8').replace(/^\uFEFF/, '');
    if (kind(inside) === 'json') { const j = JSON.parse(text); return Array.isArray(j) ? { all: j.map((v) => (typeof v === 'string' ? v : JSON.stringify(v))) } : { why: 'cannot be read' }; }
    if (kind(inside) === 'csv') {
      const rows = ['']; let quoted = false; // a line break inside quotes belongs to its row
      for (const c of text) { if (c === '"') quoted = !quoted; if (c === '\n' && !quoted) rows.push(''); else rows[rows.length - 1] += c; }
      return { all: rows.filter((r) => r.trim()).slice(1) };
    }
    const lines = text.split('\n').filter((l) => l.trim()), items = lines.filter((l) => /^\s*(?:[-*]|\d+\.)\s+/.test(l));
    if (kind(inside) === 'txt') return { all: items.length ? items : lines };
    // in a .md file only list lines and the rows of a table are entries: a heading or a sentence is not one
    const rule = (l) => /^\s*\|[\s|:-]*-[\s|:-]*$/.test(l || '');
    const rows = lines.filter((l, i) => /^\s*\|/.test(l) && !rule(l) && !rule(lines[i + 1]));
    return !lines.length || items.length || rows.length || lines.some(rule) ? { all: [...items, ...rows] } : { why: 'holds no list or table to count' };
  } catch (e) { return { why: e.code === 'ENOENT' ? 'is not there' : 'cannot be read' }; }
}

// how many entries a step's file holds now, or why there is no figure. A mark counts where a word begins with it
export function countOf(project, step) {
  const file = str(step.file), mark = str(step.mark).toLowerCase(), got = entries(project, file);
  if (!got.all) return { why: `${file} ${got.why}` };
  return { n: got.all.filter((e) => !mark || begins(e.toLowerCase(), mark)).length };
}

function stepsBlock(project, steps) {
  const cells = steps.slice(0, STEPS).map((s) => {
    const file = str(s.file);
    let count = '', note = '';
    if (!file) note = str(s.fill) ? `To fill it: ${str(s.fill)}` : 'Name a file in this project that lists them.';
    else {
      const c = countOf(project, s);
      if (c.n === undefined) note = `${c.why}.`; else count = c.n;
    }
    return `<div style="flex:1 1 84px;min-width:0;overflow-wrap:anywhere"><p class="count2"><span class="big">${count === '' ? '–' : count}</span> <span class="meta">${esc(str(s.name))}</span></p>${note ? meta(esc(note)) : ''}${str(s.why) ? meta(`Why: ${esc(str(s.why))}`) : ''}</div>`;
  });
  const more = steps.length - STEPS;
  return `<div class="done" data-p="6"><div style="display:flex;flex-wrap:wrap;gap:6px 14px">${cells.join('')}</div>${more > 0 ? meta(`And ${more} more ${more === 1 ? 'step' : 'steps'}.`) : ''}</div>`;
}

export function dress(page, { project, shape, wrong = [], work }) {
  let { slab, strip } = page;
  try {
    let top = '', end = '';
    if (wrong.length) top = sec('Your layout file', `${wrong.length} to fix`, wrong.slice(0, WRONG).map((w) => meta(esc(w))).join('') + (wrong.length > WRONG ? meta(`And ${wrong.length - WRONG} more.`) : ''), 'layout-wrong');
    if (shape) {
      if (shape.panels?.work === false) slab = slab.replace(/<section class="sec" data-p="w-[a-z]+">.*?<\/section>/gs, '');
      end = groupsPanel(shape, work);
      const steps = list(shape.steps);
      if (steps.length) strip = stepsBlock(project, steps) + strip.replace(/<div class="done" data-p="6">.*?<\/div>/s, '');
    }
    if (top || end) {
      const open = '<div class="panels-in">', foot = '<button type="button" class="see more" data-card="limits">';
      if (!slab.includes(open)) slab = slab.replace(foot, () => `<div class="panels">${open}${foot}`) + '</div></div>';
      slab = slab.replace(open, () => open + top).replace(foot, () => end + foot);
    }
  } catch { return page; }
  return { slab, strip };
}
