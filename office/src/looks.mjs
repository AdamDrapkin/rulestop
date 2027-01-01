// A person's look. Everyone starts with their room's character; only changes are saved, each with a way back.
import path from 'node:path'; import { randomInt } from 'node:crypto';
import { read, write } from './store.mjs';
export const LISTS = {
  skin: ['#f6d3b8', '#f0c4a0', '#e0ac80', '#c68a5e', '#a66e47', '#8d5a3a', '#70452c', '#563322', '#40271b'],
  style: ['crop', 'long', 'bun', 'curly', 'swept', 'ponytail', 'fringe', 'spiky', 'bald'],
  hair: ['#1d1b22', '#4a3426', '#7b4a2c', '#8a5a2e', '#c69a62', '#9a4f2a', '#9a9aa0', '#c9ccd3', '#3f6fd8', '#3fa45b', '#b6577a'],
  cloth: ['shirt', 'roll', 'cardigan', 'hoodie', 'blazer', 'coat', 'dungarees', 'waistcoat', 'lanyard', 'scarf', 'wrap'],
  shirt: ['#c8683f', '#4a5a96', '#d19a2f', '#6f9a6b', '#4f8fa3', '#9d8cc8', '#b6577a', '#4f7fb0', '#7a52a8', '#26304f', '#26242b'],
  glasses: [false, true], beard: [false, true], tache: [false, true], earrings: [false, true], pencil: [false, true], big: [false, true], grin: [false, true], flat: [false, true],
};
const COLOURS = ['skin', 'hair', 'shirt'], FLAGS = Object.keys(LISTS).filter((k) => typeof LISTS[k][0] === 'boolean');
const colour = (v) => typeof v === 'string' && /^#[0-9a-f]{6}$/.test(v);
// whole, and nothing in it can carry markup into the drawing
export const check = (f) => !!f && typeof f === 'object' && COLOURS.every((k) => colour(f[k])) && LISTS.style.includes(f.style) && LISTS.cloth.includes(f.cloth) && FLAGS.every((k) => typeof f[k] === 'boolean');
export const whole = (head) => ({ ...Object.fromEntries(FLAGS.map((k) => [k, false])), ...Object.fromEntries(Object.keys(LISTS).filter((k) => Object.hasOwn(head, k)).map((k) => [k, head[k]])) });
const pick = (list) => list[randomInt(list.length)];
// the main lead's hair (swept, with a roll sweater) and clothes (that sweater in this blue): a look drawn by chance gets
// neither (n picks another style)
export const HIS_BLUE = '#4a5a96';
export const unlike = (f, n) => {
  const g = f.style === 'swept' && f.cloth === 'roll' ? { ...f, style: LISTS.style.filter((s) => s !== 'swept' && s !== 'bald')[n % 7] } : f;
  return g.cloth === 'roll' && g.shirt === HIS_BLUE ? { ...g, shirt: '#c8683f' } : g;
};
// a dice roll: nothing about the agent goes into it
const chance = () => unlike({ skin: pick(LISTS.skin), style: pick(LISTS.style), hair: pick(LISTS.hair.slice(0, 8)), cloth: pick(LISTS.cloth), shirt: pick(LISTS.shirt), glasses: randomInt(4) === 0, beard: false, tache: false, earrings: randomInt(5) === 0, pencil: false, big: false, grin: randomInt(3) === 0, flat: false }, randomInt(7));
const file = (dir) => path.join(dir, 'looks.json');
export function saved(dir, key) {
  const e = read(file(dir));
  return Object.hasOwn(e, key) && check(e[key]?.form) ? e[key].form : null;
}
function put(dir, key, next) {
  const all = read(file(dir)), e = Object.hasOwn(all, key) ? all[key] : {}, past = Array.isArray(e.past) ? e.past : [];
  all[key] = { form: next, past: [...past, check(e.form) ? e.form : null].slice(-30), ...(typeof e.role === 'string' ? { role: e.role } : {}) };
  write(file(dir), JSON.stringify(all, null, 1));
  return next;
}
// the role on the plate over the head, kept with the saved look. Only ours are given one; nothing is read or guessed from a file.
export function setRole(dir, key, role) {
  const all = read(file(dir));
  if (!Object.hasOwn(all, key)) return;
  all[key].role = role;
  write(file(dir), JSON.stringify(all, null, 1));
}
// is the saved look still exactly the one that was given
export const same = (dir, key, look) => JSON.stringify(saved(dir, key)) === JSON.stringify(whole(look));
export function drop(dir, key) {
  const all = read(file(dir));
  if (!Object.hasOwn(all, key)) return;
  delete all[key];
  write(file(dir), JSON.stringify(all, null, 1));
}
export function roleOf(dir, key) {
  const e = read(file(dir));
  return Object.hasOwn(e, key) && typeof e[key]?.role === 'string' ? e[key].role.slice(0, 40) : '';
}
export const shuffle = (dir, key) => { const old = JSON.stringify(saved(dir, key)); let next; do next = chance(); while (JSON.stringify(next) === old); return put(dir, key, next); };
export function set(dir, key, head, parts) {
  const form = whole(saved(dir, key) || head);
  for (const [k, raw] of parts) {
    if (!Object.hasOwn(LISTS, k)) throw new Error(`no such part. Parts: ${Object.keys(LISTS).join(', ')}`);
    const v = LISTS[k].find((x) => String(x) === String(raw).toLowerCase());
    if (v === undefined) throw new Error(`${k} can be: ${LISTS[k].join(' ')}`);
    form[k] = v;
  }
  return put(dir, key, form);
}
export function undo(dir, key) {
  const all = read(file(dir));
  if (!Object.hasOwn(all, key) || !all[key].past?.length) return false;
  const form = all[key].past.pop();
  if (form === null && !all[key].past.length) delete all[key]; else all[key].form = form;
  write(file(dir), JSON.stringify(all, null, 1));
  return true;
}

// The owner's own figure: asked on the welcome page, never worked out from a name or anything else. null: skipped or not asked.
export const BODIES = ['man', 'woman', 'neither'];
export const OWNER_PARTS = ['skin', 'style', 'hair', 'cloth', 'shirt'];
const ownerFile = (dir) => path.join(dir, 'owner.json');
const chosen = (o) => !!o && BODIES.includes(o.body) && OWNER_PARTS.every((k) => LISTS[k].includes(o[k]));
const plainOwner = (o) => Object.fromEntries(['body', ...OWNER_PARTS].map((k) => [k, o[k]]));
let office = '';
// the folder of the office that is open, so that whoever draws the owner need not know it
export const ownerAt = (dir) => { office = dir; };
export function ownerLook(dir = office) {
  const o = dir && read(ownerFile(dir)).look;
  return chosen(o) ? plainOwner(o) : null;
}
export const ownerAnswered = (dir) => read(ownerFile(dir)).skipped === true || !!ownerLook(dir);
export function setOwner(dir, o) {
  if (o.skip !== true && !chosen(o)) return false;
  write(ownerFile(dir), JSON.stringify(o.skip === true ? { skipped: true } : { look: plainOwner(o) }, null, 1));
  return true;
}
