// The file of cloud sessions: written one line at a time, and read by the office. Apart from cloud.mjs, which draws them
// and which the browser loads: nothing here may reach a page.
import fs from 'node:fs'; import path from 'node:path';
import { officeDir, readPlain } from './store.mjs';
import { mask, BLANK } from './mask.mjs';

export const FRESH = 30 * 60e3, GONE = 4 * 3600e3, LEFT = 10 * 60e3;
const LONG = { name: 40, job: 120, room: 40, lead: 40 }, MOST = 4 << 20;
const ROLES = ['project lead', 'builder'];
const fileOf = (project) => path.join(project, '.office', 'cloud.jsonl');
const BIG = 'The file of cloud sessions is over 4 MB. Remove .office/cloud.jsonl to start it anew. Nothing was written.';

// the words are cut to plain ones: whatever could point at a person, a machine or a way in is three dots. Turned round on
// purpose: a list of known keys and addresses always has one missing
const HIDDEN = /[\p{Cc}\p{Cf}\p{Co}\p{Cn}\p{Default_Ignorable_Code_Point}\u2800]/u;
const WAY = /@|:\/\/|\bwww\.|\p{L}\p{M}*[./\\]+\p{L}|\b(?:session|cse|env)_[A-Za-z0-9]{8}|\blocalhost\b|\d{1,3}(?:\.\d{1,3}){3}|[0-9a-f]{0,4}::[0-9a-f]|(?:[0-9a-f]{1,4}:){4}/iu;
const private_ = (word) => {
  if (HIDDEN.test(word)) return true;
  const w = word.normalize('NFKC');
  return WAY.test(w) || (w.match(/\p{Nd}/gu) || []).length >= 5 || (w.match(/[\p{L}\p{N}]{10,}/gu) || []).some((run) => /\p{L}/u.test(run) && /\p{N}/u.test(run));
};
export function plain(v) {
  const words = String(v).split(/(?:(?!\uFEFF)\s)+/u).filter(Boolean).map((w) => (private_(w) ? '...' : w)).join(' ');
  // a number written in pieces, such as a telephone number, and what mask.mjs knows as a key
  return mask(words.replace(/[+(]?\p{Nd}(?:[\s().+/-]*\p{Nd}){4,}\)?/gu, '...')).replaceAll(BLANK, '...');
}

// a link standing in the file's place is not followed
const stat = (file) => { try { return fs.lstatSync(file); } catch (e) { return e.code === 'ENOENT' || e.code === 'ENOTDIR' ? null : {}; } };
const WRITING = 10e3; // assumed: a line with no end that has not changed for this long was cut short
const live = (c, at) => !!c && !c.ended && at - c.news < GONE;
function replay(project, now) {
  let starts = 0;
  const by = new Map(), s = stat(fileOf(project));
  if (!s) return { by };
  if (!s.isFile?.()) return { by, unread: true }; // a folder, a pipe, a link or a closed folder in its place
  if (s.size > MOST) return { by, tooBig: true };
  let text = '';
  try { text = readPlain(fileOf(project), MOST).toString('utf8'); } catch { return { by, unread: true }; }
  const rows = text.split('\n');
  let unread = !text; // no bytes: what was written is gone
  let damaged = !text; // read, but not all of it makes sense: only removing the file ends that
  for (const [i, row] of rows.entries()) {
    let l; try { l = JSON.parse(row); } catch {
      if (row.trim() && (i < rows.length - 1 || Date.now() - s.mtimeMs > WRITING)) unread = damaged = true;
      continue;
    }
    const at = Date.parse(l?.at);
    let name = typeof l?.name === 'string' ? plain(l.name).slice(0, LONG.name) : '';
    if (!name || !(at <= now + 2 * 60e3)) continue;
    let was = by.get(name);
    if (l.event === 'start') { name = free(by, name, at); was = { name, started: at, nth: ++starts }; by.set(name, was); }
    if (!was || was.ended) continue; // only start opens an ended one again
    for (const key of ['job', 'room', 'lead']) if (typeof l[key] === 'string') was[key] = plain(l[key]).slice(0, LONG[key]);
    // a role given and not taken drops senior: no crown without a role under it
    if (typeof l.senior === 'boolean' && !(l.senior && l.role !== undefined && !ROLES.includes(l.role))) was.senior = l.senior;
    if (ROLES.includes(l.role)) was.role = l.role;
    was.news = at; was.ended = l.event === 'end' ? at : 0; was.waiting = l.event === 'waiting';
  }
  return { by, unread, damaged };
}
// only one is senior: among the living who were written so, the latest start. A restart keeps the crown that way
const after = (a, b) => a.started - b.started || a.nth - b.nth;
const crowned = (by, at) => [...by.values()].filter((c) => live(c, at) && c.senior && c.role !== 'builder').sort(after).pop();
// the second of one name, while the first is still there, is "Nora 2"
function free(by, name, at) {
  let n = name;
  for (let i = 2; live(by.get(n), at); i++) n = `${name.slice(0, LONG.name - 4)} ${i}`;
  return n;
}

// one line for one piece of news. Only the named fields are kept. Gives back the name it goes by
export function note(project, event, said, at = Date.now()) {
  if (!['start', 'news', 'waiting', 'end'].includes(event)) throw new Error('Use start, news, waiting or end.');
  const line = { event, at: new Date(at).toISOString() };
  let cut = false;
  for (const [key, most] of Object.entries(LONG)) {
    if (typeof said?.[key] !== 'string' || !said[key].trim()) continue;
    const v = plain(said[key]);
    if (!v) continue;
    cut ||= v !== said[key].replace(/\s+/g, ' ').trim();
    if (v.length > most) throw new Error(`The ${key} is too long: ${most} letters at most. Nothing was written.`);
    line[key] = v;
  }
  const also = [];
  if (ROLES.includes(said?.role)) line.role = said.role;
  else if (said?.role !== undefined) also.push('The role can be project lead or builder; what was given is left out.');
  if (typeof said?.senior === 'boolean') line.senior = said.senior;
  if (line.senior && said.role !== undefined && !line.role) { delete line.senior; also[0] = also[0].replace('left out.', 'left out, and senior with it.'); }
  if (!line.name) throw new Error('Give a name. Nothing was written.');
  if (event === 'start' && !line.job) throw new Error('Give the job in plain words. Nothing was written.');
  const { by, tooBig } = replay(project, at);
  if (tooBig) throw new Error(BIG);
  const was = by.get(line.name);
  if (event !== 'start' && was?.ended) throw new Error('that session has ended; use start');
  if (event !== 'start' && !live(was, at)) throw new Error('No cloud session by that name is written down. Nothing was written.');
  if (line.senior && (line.role || (event !== 'start' && was?.role)) === 'builder') { delete line.senior; also.push('A builder is not a senior, so that was not written.'); }
  const name = event === 'start' ? free(by, line.name, at) : line.name, holder = line.senior && event !== 'end' && crowned(by, at);
  if (holder && holder !== was && event !== 'start' && after(holder, was) > 0) { delete line.senior; also.push(`Only one is senior: ${holder.name} started later and keeps the crown, so senior was not written.`); }
  else if (holder && (event === 'start' || holder !== was)) also.push(`Only one is senior, and the latest start keeps the crown: ${holder.name} now shows without the crown.`);
  officeDir(project);
  const fd = fs.openSync(fileOf(project), fs.constants.O_RDWR | fs.constants.O_APPEND | fs.constants.O_CREAT | (fs.constants.O_NOFOLLOW || 0), 0o600);
  try {
    // a line left half written is closed first, or it would swallow this one
    const size = fs.fstatSync(fd).size, last = Buffer.alloc(1);
    if (size) fs.readSync(fd, last, 0, 1, size - 1);
    fs.writeSync(fd, `${size && last[0] !== 10 ? '\n' : ''}${JSON.stringify(line)}\n`);
  } finally { fs.closeSync(fd); }
  return { name, cut, also };
}

// who is in the cloud now, from the file alone; the newest hundred
export function cloudFolk(project, now = Date.now()) {
  const { by, tooBig, unread, damaged } = replay(project, now);
  const top = crowned(by, now);
  const folk = [...by.values()].filter((c) => (c.ended ? now - c.ended < LEFT : now - c.news < GONE)).sort((a, b) => b.news - a.news).slice(0, 100)
    .map((c) => ({ ...c, job: c.job || '', crown: c === top,
      title: c.role === 'builder' ? 'Cloud builder' : c.role ? `${c === top ? 'Senior cloud' : 'Cloud'} project lead` : '', state: c.ended ? 'idle' : c.waiting ? 'waiting' : now - c.news <= FRESH ? 'working' : 'unknown' }));
  return Object.assign(folk, { tooBig: !!tooBig, unread: !!unread, damaged: !!damaged });
}
