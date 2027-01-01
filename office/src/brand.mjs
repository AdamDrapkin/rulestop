// The person's own name and logo. Both stay in the project's .office folder and are sent nowhere.
// The logo is png, jpg or webp, told by the file's first bytes. svg is refused: it can hold code, and cleaning one safely
// needs more than this program carries.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
import { officeDir, settings, change, write, remove } from './store.mjs';
import { business } from './business.mjs';
import { readShape } from './shape.mjs';
import { trades } from './suggest.mjs';

export const MOST = 1 << 20;
const COLOURS = [['#F6BD4B', 'amber'], ['#86E0A8', 'mint green'], ['#DDBE8E', 'sand'], ['#FF9A8A', 'coral'], ['#A9C4FF', 'sky blue']];
const KINDS_OF = 'A logo has to be a png, jpg or webp file. An svg can hold code, so it is not taken: save it as a png.';
const kindOf = (b) => (b.length > 8 && b.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])) ? 'png'
  : b.length > 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff ? 'jpeg'
  : b.length > 12 && b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 12) === 'WEBP' ? 'webp' : '');
const fileOf = (project) => path.join(project, '.office', 'logo');
function stored(project) {
  try {
    const s = fs.lstatSync(fileOf(project));
    if (!s.isFile() || s.size > MOST) return null;
    const bytes = fs.readFileSync(fileOf(project)), type = kindOf(bytes);
    return type ? { bytes, type, v: createHash('sha1').update(bytes).digest('hex').slice(0, 16) } : null;
  } catch { return null; }
}
// the first letters of the first two words that say something
export function lettersOf(name) {
  const words = name.split(/[^\p{L}\p{N}]+/u).filter(Boolean), telling = words.filter((w) => !/^(the|and|a|of)$/i.test(w));
  return (telling.length ? telling : words).slice(0, 2).map((w) => Array.from(w)[0].toUpperCase()).join('');
}
// have: the logo the page already holds, so that it is not sent again
export function brandOf(project, have = '') {
  const set = settings(project), shaped = readShape(project).shape?.name || '', file = shaped || business(project).name, own = typeof set.name === 'string' ? set.name.trim().slice(0, 60) : '';
  const name = file || own, logo = stored(project);
  const colour = COLOURS[createHash('sha1').update(name).digest()[0] % COLOURS.length];
  const kind = set.records?.kind, work = (typeof set.records?.work === 'string' && set.records.work) || trades().find((t) => t[0] === kind)?.[1] || '';
  return { name, folder: path.basename(project).slice(0, 60), from: shaped ? 'layout' : file ? 'file' : own ? 'page' : '', letters: lettersOf(name), colour: colour[0], colourName: colour[1], work,
    logo: logo?.v || '', ...(logo && logo.v !== have ? { data: `data:image/${logo.type};base64,${logo.bytes.toString('base64')}` } : {}) };
}
// one press; nothing when done, else the plain reason it was not
export function brandAct(project, b) {
  if (b.a === 'name' && typeof b.name === 'string') return void change(project, { name: b.name.replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, 60) });
  if (b.a === 'remove') { officeDir(project); return void remove(fileOf(project)); } // never through a linked .office
  if (b.a !== 'logo' || typeof b.data !== 'string') return 'That could not be done.';
  const bytes = Buffer.from(b.data, 'base64');
  if (bytes.length > MOST) return 'That file is larger than 1 MB. Save a smaller one.';
  if (!kindOf(bytes)) return KINDS_OF;
  officeDir(project);
  write(fileOf(project), bytes);
}
