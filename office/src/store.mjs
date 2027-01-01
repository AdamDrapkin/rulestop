// The only place anything is written: the project's own .office folder.
import fs from 'node:fs'; import path from 'node:path'; import { randomBytes } from 'node:crypto';
export function officeDir(project) {
  const dir = path.join(project, '.office');
  fs.mkdirSync(dir, { recursive: true });
  if (fs.lstatSync(dir).isSymbolicLink()) throw new Error('.office is a link to somewhere else; nothing is written');
  if (!fs.existsSync(path.join(dir, '.gitignore'))) write(path.join(dir, '.gitignore'), '*\n'); // stays out of the person's git
  return dir;
}
// written beside, then moved into place, so a link standing in the way is replaced and never followed. A file that is there
// keeps what the person narrowed: the new one gets no right that either the old one or the asked mode lacks. Not on Windows
export function write(file, text, mode = 0o644) {
  const tmp = `${file}.${randomBytes(6).toString('hex')}.tmp`;
  try {
    // the new file has its target's mode from its first byte, never a wider one: a write cut short must not leave a part copy open to others
    let was;
    if (process.platform !== 'win32') try { const s = fs.lstatSync(file); if (s.isFile()) was = s.mode & mode; } catch {} // no file yet: the write goes on
    fs.writeFileSync(tmp, text, { flag: 'wx', mode: was ?? mode });
    if (was !== undefined) try { fs.chmodSync(tmp, was); } catch {} // a disk that keeps no modes
    fs.renameSync(tmp, file);
  } catch (e) { try { fs.rmSync(tmp, { force: true }); } catch {} throw e; }
}
// written over the file that is there, with no new file made: a full disk lets a shorter text in, and a folder that may not
// be written does not matter. A link is not followed. Cut short, it reads as damaged, which opens nothing
export function overwrite(file, text) {
  if (!fs.lstatSync(file).isFile()) throw new Error('not a plain file');
  const fd = fs.openSync(file, fs.constants.O_WRONLY | (fs.constants.O_NOFOLLOW || 0) | (fs.constants.O_NONBLOCK || 0));
  try {
    const all = Buffer.from(text);
    for (let at = 0; at < all.length;) at += fs.writeSync(fd, all, at, all.length - at, at);
    fs.ftruncateSync(fd, all.length);
  } finally { fs.closeSync(fd); }
}
// for taking something away only: by whichever of the two works
export function writeOff(file, text, mode) {
  try { write(file, text, mode); } catch (e) { try { overwrite(file, text); } catch { throw e; } }
}
export const remove = (file) => fs.rmSync(file, { force: true });
// only a plain file (or a link to one) no larger than `most` is read: a pipe would wait for ever and a device never ends
// Opened without waiting and then asked what it is, so that nothing can be swapped in between the asking and the reading
export function readPlain(file, most) {
  const fd = fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NONBLOCK || 0));
  try {
    const s = fs.fstatSync(fd);
    return s.isFile() && s.size <= most ? fs.readFileSync(fd) : null;
  } finally { fs.closeSync(fd); }
}
const MOST = 16 << 20, DEEP = 64, said = new Set();
// nothing the office writes nests deeper than a few; a value nested without end stops whatever turns it into words
function shallow(v) {
  for (const stack = [[v, 0]]; stack.length;) {
    const [x, d] = stack.pop();
    if (d > DEEP) return false;
    if (x && typeof x === 'object') for (const y of Object.values(x)) stack.push([y, d + 1]);
  }
  return true;
}
// file: one of .office's own. A link that stays in the project is followed; one that leads out of it is not, and that is said once
export function read(file) {
  try {
    const root = fs.realpathSync(path.dirname(path.dirname(file))), real = fs.realpathSync(file);
    if (!real.startsWith(root + path.sep)) {
      if (!said.has(file)) { said.add(file); console.warn(`${path.basename(file)} in .office is a link that leads out of this project, so it is not read.`); }
      return {};
    }
    const s = fs.statSync(real);
    if (!s.isFile()) return {};
    // too large to read: a copy is kept, since the next change writes the file anew
    if (s.size > MOST) throw new Error('too large');
    const j = JSON.parse(fs.readFileSync(real, 'utf8'));
    if (!shallow(j)) throw new Error('nested too deep');
    return j && typeof j === 'object' && !Array.isArray(j) ? j : {};
  } catch (e) {
    // the spare copy is no more open than the file it was made from
    if (e.code !== 'ENOENT') try { const tmp = `${file}.${randomBytes(6).toString('hex')}.tmp`; fs.copyFileSync(file, tmp, fs.constants.COPYFILE_EXCL); fs.chmodSync(tmp, fs.statSync(file).mode & 0o644); fs.renameSync(tmp, file + '.broken'); } catch {}
    return {};
  }
}
// which of .office's own files are links that read() does not follow, for the page to say
export function leadsOut(project) {
  return ['settings.json', 'looks.json'].filter((name) => {
    try { return !fs.realpathSync(path.join(project, '.office', name)).startsWith(fs.realpathSync(project) + path.sep); } catch { return false; }
  });
}
// the settings that are turned into words or numbers elsewhere: of another shape, each is as if not set
export function settings(project) {
  const s = read(path.join(project, '.office', 'settings.json'));
  if (s.hidden !== undefined) s.hidden = [s.hidden].flat().filter((x) => typeof x === 'string');
  if (typeof s.officeOpened !== 'number') delete s.officeOpened;
  if (typeof s.phone !== 'string') delete s.phone;
  return s;
}
export function change(project, patch) {
  const file = path.join(officeDir(project), 'settings.json'), all = { ...read(file), ...patch };
  write(file, JSON.stringify(all, null, 1));
  return all;
}
// a way in or a mark taken out of the settings, also when no new file can be made
export function takeBack(project, patch) {
  try { change(project, patch); } catch (e) {
    const dir = path.join(project, '.office'), file = path.join(dir, 'settings.json');
    try { if (fs.lstatSync(dir).isSymbolicLink()) throw e; overwrite(file, JSON.stringify({ ...read(file), ...patch }, null, 1)); } catch { throw e; }
  }
}
export function officeName(project) {
  const n = settings(project).name; // words or a number; anything else is no name
  return ((typeof n === 'string' || typeof n === 'number' ? String(n || '').trim() : '') || path.basename(project)).slice(0, 60);
}
