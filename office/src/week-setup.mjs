// The week's limit: what is changed, and how it is taken back. One file is changed, the person's own Claude settings, and
// only where no status line stands in them: nothing of anyone's is wrapped, moved or copied. No project is read or
// written. The script and the two figures it writes are kept in one folder of the person's own, beside those settings.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { write, remove } from './store.mjs';
import { claudeHome } from './reads.mjs';
import { weekFile } from './week.mjs';

export class Stop extends Error {}
const stop = (why) => { throw new Stop(why); };
const claude = () => path.resolve(claudeHome(os.homedir()));
const script = () => path.join(claude(), 'rulestop', 'week', 'status-line.mjs');
export const userFile = () => path.join(claude(), 'settings.json');

// a project can set variables for its sessions, so a settings folder named inside its repository is not the person's
export function ownSettings(project) {
  if (!process.env.CLAUDE_CONFIG_DIR) return;
  const real = (p) => { try { return fs.realpathSync(p); } catch { const up = path.dirname(p); return up === p ? p : path.join(real(up), path.basename(p)); } };
  const home = real(os.homedir());
  let top = real(project);
  for (let d = top; d !== home && d !== path.dirname(d); d = path.dirname(d)) if (fs.existsSync(path.join(d, '.git'))) { top = d; break; }
  const from = path.relative(top, real(claude()));
  if (from !== '..' && !from.startsWith('..' + path.sep) && !path.isAbsolute(from)) stop('CLAUDE_CONFIG_DIR names a folder inside this project.');
}
export function read() {
  const file = userFile();
  let text;
  try { text = fs.readFileSync(file, 'utf8'); } catch (e) { if (e.code === 'ENOENT') return {}; stop(`${file} cannot be read.`); }
  try { const v = JSON.parse(text); if (v && typeof v === 'object' && !Array.isArray(v)) return v; } catch {}
  return stop(`${file} is not readable as settings. Mend it first.`);
}
// their own settings kept as a link (among their dotfiles) stay a link: what it points at is written
const save = (value) => { const file = userFile(); fs.mkdirSync(path.dirname(file), { recursive: true }); write(fs.existsSync(file) ? fs.realpathSync(file) : file, JSON.stringify(value, null, 2) + '\n'); };

function quote(s) {
  if (process.platform !== 'win32') return `'${s.replace(/'/g, "'\\''")}'`;
  return /["$`%]/.test(s) ? stop('a folder name holds a sign a command cannot carry.') : `"${s.replace(/\\/g, '/')}"`;
}
export const command = () => `node ${quote(script())}`;
// what off leaves where the person added words of their own to our line: an entry needs a command, and this one prints nothing
export const QUIET = 'node -e ""';
const additions = (line) => Object.keys(line).filter((k) => k !== 'type' && k !== 'command');
// 'on' is our line exactly; 'changed' still names our script but is not our line; 'theirs' is anything else
export function stands(settings) {
  const line = settings.statusLine;
  if (line === undefined || line === null || line.command === QUIET) return 'none';
  if (line.command === command()) return 'on';
  return String(line.command || '').includes(quote(script())) ? 'changed' : 'theirs';
}
// their file must be one that can be written where it stands: not a link that leads nowhere, not one they made read-only
export function unwritable() {
  const file = userFile();
  const there = fs.statSync(file, { throwIfNoEntry: false });
  if (!there) return fs.lstatSync(file, { throwIfNoEntry: false }) ? `${file} is a link that leads nowhere. It is left as it is.` : '';
  return there.mode & 0o200 ? '' : `${file} is read-only. Make it writable if you want it changed.`;
}
// each step that changes something is named. When one fails, what was done before it and what was not are both said
export class Half extends Error {}
function steps(list) {
  const done = [];
  list.forEach(([run, did, notDone], i) => {
    try { run(); } catch (e) {
      if (!done.length) throw e;
      throw new Half(`Done: ${done.join('; ')}. Not done: ${list.slice(i).map((s) => s[2]).join('; ')}. ${e.message}`);
    }
    done.push(did);
  });
}
const mine = (settings) => {
  const now = stands(settings);
  if (now === 'theirs' || now === 'changed') stop(`you have a status line already, in ${userFile()}. It is left as it is, and the week's limit is offered only where there is none.`);
  return now;
};
// says what was in fact written, so that nothing is called changed that was not
export function on() {
  const wrote = { script: false, settings: false };
  if (mine(read()) === 'none') { const why = unwritable(); if (why) stop(why); }
  steps([
    [() => {
      fs.mkdirSync(path.dirname(script()), { recursive: true, mode: 0o700 });
      const ours = fs.readFileSync(new URL('./status-line.mjs', import.meta.url), 'utf8');
      let had; try { had = fs.readFileSync(script(), 'utf8'); } catch {}
      if (had !== ours) { write(script(), ours, 0o600); wrote.script = true; }
    }, `the script was written to ${script()}`, `the script was not written to ${script()}`],
    // read again directly before writing: another program may have changed their settings meanwhile
    [() => {
      const settings = read();
      if (mine(settings) === 'none') { save({ ...settings, statusLine: { ...settings.statusLine, type: 'command', command: command() } }); wrote.settings = true; }
    }, `${userFile()} was changed`, `${userFile()} was not changed`],
  ]);
  return wrote;
}
// null when there was no line of ours; else the names of what the person had added to it, which stays
export function off() {
  const settings = read(), now = stands(settings), week = weekFile(os.homedir());
  if (now === 'changed') stop(`the status line in ${userFile()} was changed since. Take it out by hand if you want it gone.`);
  let added = null;
  const list = [];
  if (now === 'on') {
    const why = unwritable(); if (why) stop(why);
    added = additions(settings.statusLine);
    if (added.length) settings.statusLine.command = QUIET; else delete settings.statusLine;
    list.push([() => save(settings), `the status line was taken out of ${userFile()}`, `the status line is still in ${userFile()}`]);
  }
  list.push([() => remove(week), `the kept figures in ${week} were removed`, `the kept figures in ${week} were not removed`]);
  steps(list);
  return added;
}
