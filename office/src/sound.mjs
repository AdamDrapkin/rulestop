// Sound the person adds to their own office: lines in .office/voices, one music file in .office/music. No sound file comes
// with the office. Only these two folders are read, and only mp3, wav or ogg are ever handed out. A line is text, never code.
import fs from 'node:fs'; import path from 'node:path';
import { readState } from './readers/index.mjs';

export const MOST_VOICE = 2 << 20, MOST_MUSIC = 20 << 20, MOST_TEXT = 120;
export const TYPES = { mp3: 'audio/mpeg', wav: 'audio/wav', ogg: 'audio/ogg' };
export const KINDS = ['finished', 'needsYou'];
const object = (v) => v && typeof v === 'object' && !Array.isArray(v);
const q = (v) => `"${(typeof v === 'object' ? '' : String(v)).replace(/[\u0000-\u001f]/g, ' ').slice(0, 40)}"`;
const exists = (f) => { try { fs.lstatSync(f); return true; } catch { return false; } };
const inside = (dir, f) => f.startsWith(dir + path.sep);

// the sounds of the building's movements: .office/voices/<place>.mp3, .wav or .ogg
export const PLACES = ['building', 'floor', 'floor-away', 'skyscraper', 'lift-start', 'lift-ride', 'lift-arrive', 'lift-call'];
const moving = (project) => PLACES.some((p) => Object.keys(TYPES).some((e) => exists(path.join(project, '.office/voices', `${p}.${e}`))));
export const wanted = (project) => exists(path.join(project, '.office/voices/lines.json')) || moving(project) || list(path.join(project, '.office/music')).length > 0;
function list(dir) { try { return fs.readdirSync(dir).filter((n) => !n.startsWith('.')).sort(); } catch { return []; } }

// the folder, if it is inside the project and not a link to somewhere else
export function folder(project, which) {
  const dir = path.join(project, '.office', which);
  try { return fs.realpathSync(dir) === path.join(fs.realpathSync(project), '.office', which) && fs.statSync(dir).isDirectory() ? dir : null; } catch { return null; }
}
// { file } when the name may be played, otherwise { why }
export function soundFile(project, which, name) {
  const dir = folder(project, which), at = `.office/${which}`;
  if (typeof name !== 'string' || !name || name.startsWith('.') || /[/\\\u0000]/.test(name)) return { why: `${q(name)} has a path in it, so it is left out; give only the name of a file in ${at}.` };
  if (!Object.hasOwn(TYPES, path.extname(name).slice(1).toLowerCase())) return { why: `${q(name)} is not an mp3, wav or ogg file, so it is left out.` };
  if (!dir) return { why: `${at} is missing, or is a link to somewhere else, so ${q(name)} is left out.` };
  try {
    const real = fs.realpathSync(path.join(dir, name));
    if (!inside(fs.realpathSync(dir), real)) return { why: `${q(name)} is a link that leads outside ${at}, so it is left out.` };
    const s = fs.statSync(real), most = which === 'music' ? MOST_MUSIC : MOST_VOICE;
    if (!s.isFile()) return { why: `${q(name)} is not a file, so it is left out.` };
    if (s.size > most) return { why: `${q(name)} is larger than ${most >> 20} MB, so it is left out.` };
    return { file: real };
  } catch { return { why: `There is no file called ${q(name)} in ${at}.` }; }
}

export function sounds(project) {
  const out = { voices: false, music: '', lines: new Map(), wrong: [] };
  const no = (why) => out.wrong.push(why);
  const file = path.join(project, '.office/voices/lines.json');
  if (moving(project)) out.voices = true; // the Sound button is wanted for them too
  if (exists(path.join(project, '.office/voices')) && !folder(project, 'voices')) no('.office/voices is a link to somewhere else, or not a folder, so no voice is used.');
  else if (exists(file)) {
    out.voices = true;
    let j = null;
    try { const s = fs.lstatSync(file); if (s.isFile() && s.size <= 64 << 10) j = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')); } catch {}
    if (!object(j)) no('lines.json is not plain JSON with { } around it (or is a link, or over 64 KB), so no line is spoken.');
    else for (const [agent, v] of Object.entries(j)) {
      if (!object(v)) { no(`${q(agent)} has to hold "finished" or "needsYou".`); continue; }
      const got = {};
      for (const [kind, line] of Object.entries(v)) {
        if (!KINDS.includes(kind)) { no(`${q(agent)}: ${q(kind)} is not "finished" or "needsYou".`); continue; }
        const say = typeof line === 'string' ? line : typeof line?.say === 'string' ? line.say : '';
        let sound = object(line) && line.sound !== undefined ? line.sound : '';
        if (!say.trim() && !sound) { no(`${q(agent)}: ${q(kind)} has no words and no sound file.`); continue; }
        if (say.length > MOST_TEXT) { no(`${q(agent)}: the ${q(kind)} line is ${say.length} letters; the most is ${MOST_TEXT}.`); continue; }
        if (sound !== '') { const s = soundFile(project, 'voices', sound); if (s.why) { no(s.why); sound = ''; } }
        if (say.trim() || sound) got[kind] = { say: say.replace(/[\u0000-\u001f]/g, ' ').trim(), sound };
      }
      out.lines.set(agent, got);
    }
  }
  out.voiceWrong = out.wrong.length; // what follows is about music
  const music = list(path.join(project, '.office/music')).filter((n) => !/\.(txt|md)$/i.test(n));
  for (const name of music) {
    const s = soundFile(project, 'music', name);
    if (s.why) no(s.why);
    else if (out.music) no(`Only one music file plays: ${q(out.music)}. ${q(name)} is left out.`);
    else out.music = name;
  }
  return out;
}

// what the page asks for: what may be spoken now, and which jobs are at work again
export function soundState({ project, home, now = Date.now() }) {
  const { voices, music, lines, wrong } = sounds(project), events = [], working = [];
  const state = readState({ project, home, now }), midnight = new Date(now).setHours(0, 0, 0, 0);
  const add = (id, agent, kind) => { const line = lines.get(agent)?.[kind]; if (line) events.push({ id, ...line }); };
  for (const r of state.runs) {
    if (r.ended && r.at >= midnight) add('done:' + r.id, r.agent, 'finished');
    else if (!r.ended) working.push('done:' + r.id);
  }
  for (const a of new Set([...state.main.asks, ...state.runs.filter((r) => r.asks).map((r) => r.agent)])) add('needs:' + a, 'main', 'needsYou');
  return { voices, music, wrong: wrong.slice(0, 8), events, working };
}
