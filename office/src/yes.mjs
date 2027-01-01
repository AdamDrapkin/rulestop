// What this computer knows of a project's office, kept outside the project, in the person's own Rulestop folder: which keys
// were made here and whether the person said yes to the office. A .office folder that came with a project counts for nothing
// until that yes: its keys are replaced, and what it says is read and what it turns on stays off. No file modes are relied on.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { createHash, randomBytes } from 'node:crypto';
import { officeDir, settings, write, writeOff, readPlain } from './store.mjs';
import { phoneOf, privateOf } from './phone.mjs';

const KEY = /^[0-9a-f]{48}$/;
const hash = (t) => createHash('sha256').update(t).digest('hex');
const keyIn = (file) => { try { const k = readPlain(file, 1024).toString('utf8').trim(); return KEY.test(k) ? k : ''; } catch { return ''; } };
// the path with its links followed, also where its last parts are not there yet
const real = (p) => { try { return fs.realpathSync(p); } catch { const up = path.dirname(p); return up === p ? p : path.join(real(up), path.basename(p)); } };
// the same choice as scripts/lib.py. A project can set variables for its sessions and can arrive with folders beside it, so a
// named folder is taken only if it is a full path outside the folder the project lies in
function memory(project) {
  const own = path.join(os.homedir(), '.claude', 'rulestop');
  const named = process.env.RULESTOP_MEMORY || (process.env.CLAUDE_CONFIG_DIR ? path.join(process.env.CLAUDE_CONFIG_DIR, 'rulestop') : '');
  if (!named || !path.isAbsolute(named)) return own;
  const at = real(named), from = path.relative(path.dirname(project), at);
  return from === '..' || from.startsWith('..' + path.sep) || path.isAbsolute(from) ? at : own;
}
const fileOf = (project) => path.join(memory(project), 'office', hash(project).slice(0, 32) + '.json');
// another file of this computer's about the project, beside the record
export const besideRecord = (project, end) => fileOf(fs.realpathSync(project)).replace(/\.json$/, end);
export function record(project) {
  try { const r = JSON.parse(readPlain(fileOf(fs.realpathSync(project)), 1 << 20).toString('utf8')); return r && typeof r === 'object' ? r : {}; } catch { return {}; }
}
// Every change of the record goes through `update`: one program at a time, the record read afresh inside the lock, and each
// change sets only its own field, so that "off" is never written back over by a save that started before it
function locked(project, fn) {
  const file = fileOf(fs.realpathSync(project)), lock = file + '.lock', nap = new Int32Array(new SharedArrayBuffer(4));
  fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  for (let i = 0; ; i++) {
    try { fs.closeSync(fs.openSync(lock, 'wx')); break; } catch (e) {
      if (!['EEXIST', 'EPERM'].includes(e.code) || i > 12000) throw new Error("The office's own record is busy or cannot be written. Nothing was saved. Try again.");
      // left by a program that was stopped in the middle
      try { if (Date.now() - fs.statSync(lock).mtimeMs > 10000) fs.rmSync(lock, { force: true }); } catch {}
      Atomics.wait(nap, 0, 0, 1);
    }
  }
  try { return fn(); } finally { fs.rmSync(lock, { force: true }); }
}
const update = (project, change) => locked(project, () => { const next = change(record(project)); if (next) save(project, next); return !!next; });
function save(project, r) {
  project = fs.realpathSync(project);
  const file = fileOf(project);
  fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  write(file, JSON.stringify({ ...r, project }), 0o600);
}
// what this computer keeps of the project, some of it replaced
export const keep = (project, fields) => save(project, { ...record(project), ...fields });
// the key in .office, if it was made on this computer; else a new one in its place. The one replaced is set aside, only so
// that an office still running with it can be closed (running.mjs)
export const keptKey = (project, name) => locked(project, () => keyNow(project, name));
function keyNow(project, name) {
  const file = path.join(officeDir(project), name), had = keyIn(file), r = record(project);
  if (had && r.made?.[name] === hash(had)) return had;
  const k = randomBytes(24).toString('hex');
  if (had) r.old = { ...r.old, [name]: had };
  if (name === 'key') { delete r.yes; delete r.devices; delete r.out; delete r.write; } // a new office folder: the yes and the devices were for another
  r.made = { ...r.made, [name]: hash(k) };
  save(project, r);
  write(file, k, 0o600);
  return k;
}
export function forgetOld(project) { update(project, (r) => { if (!r.old) return null; delete r.old; return r; }); }
// the person's yes holds only while .office holds the key it was said over
export function saidYes(project) {
  const r = record(project), k = keyIn(path.join(project, '.office', 'key'));
  return r.yes === true && !!k && r.made?.key === hash(k);
}
export function sayYes(project) { keptKey(project, 'key'); const ways = waysIn(project); update(project, (r) => ({ ...r, yes: true, ways })); }
// the ways in as .office has them now. The record holds those agreed at the yes, or set by the person since
function waysIn(project) {
  const sky = settings(project).sky;
  return { phone: phoneOf(project), private: privateOf(project), weather: sky?.answer === 'yes' && sky.on?.weather === true ? JSON.stringify(sky.place) : '' };
}
export function agree(project, name) { if (saidYes(project)) { const way = waysIn(project)[name]; update(project, (r) => r.yes === true && { ...r, ways: { ...r.ways, [name]: way } }); } }
// the yes to one way in taken back. Kept outside the project, so it shuts the door when .office cannot be written
export function disagree(project, name) {
  const shut = () => {
    const r = record(project);
    if (r.ways?.[name]) writeOff(fileOf(fs.realpathSync(project)), JSON.stringify({ ...r, ways: { ...r.ways, [name]: '' } }), 0o600);
  };
  // under the record's lock; shut all the same where the lock cannot be made
  try { locked(project, shut); } catch { shut(); }
}
export function agreed(project, name) { const now = waysIn(project)[name]; return !!now && saidYes(project) && record(project).ways?.[name] === now; }
// writing from the page to the person's Claude (notes.mjs): the switch and its signing secret are kept here, outside the
// project, so nothing that comes with a project turns it on. Off throws the secret away.
export function writeSwitch(project) { return saidYes(project) ? record(project).write || null : null; }
export function setWrite(project, on) {
  if (on && !saidYes(project)) return false;
  return update(project, (r) => {
    const { write: had, ...rest } = r;
    if (!on) return rest;
    return r.yes === true && { ...rest, write: had || { secret: randomBytes(32).toString('hex'), since: new Date().toISOString() } };
  });
}
// the count belongs to one switch-on: after "off", or off and on again, a late save of it changes nothing
export function countWrite(project, count, secret) { update(project, (r) => r.write && (!secret || r.write.secret === secret) && { ...r, write: { ...r.write, count } }); }
