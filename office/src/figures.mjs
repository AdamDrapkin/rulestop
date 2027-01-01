// Every team its own figure. The first team of a kind keeps the figure of its kind; every further one is put together from
// the same parts. A figure is noted in .office/figures.json under the team's id the first time the team is seen, so it
// stays through a restart and when other teams come or go. A look a person chose is kept elsewhere and always wins.
import path from 'node:path'; import { createHash } from 'node:crypto';
import { read, write } from './store.mjs';
import { HEADS } from './people.mjs';
import { LISTS, HIS_BLUE, check, whole } from './looks.mjs';

// no bald (all hair colours look alike on it) and no blue or green hair
const STYLES = LISTS.style.filter((s) => s !== 'bald'), HAIR = LISTS.hair.slice(0, 8), BROWN = HAIR.slice(1, 6);
const KINDS = Object.keys(HEADS).filter((k) => k !== 'front');
// two tones that nobody would tell apart on a small figure count as one
const near = (a, b) => [1, 3, 5].reduce((n, i) => n + Math.abs(parseInt(a.slice(i, i + 2), 16) - parseInt(b.slice(i, i + 2), 16)), 0) < 40;
// hair, clothes, colour: what two figures are told apart by
const shared = (a, b) => (a.style === b.style && near(a.hair, b.hair)) + (a.cloth === b.cloth) + near(a.shirt, b.shirt);

// The least alike of all the figures the parts give. Sharing two of the three is far worse than sharing one, and a figure
// of a kind that has no team yet is only kept clear of being nearly the same.
function make(id, there, kept) {
  const h = createHash('sha1').update(id).digest();
  const from = (list, i) => list.map((_, k) => list[(h[i] + k) % list.length]);
  const cost = (f) => there.reduce((n, o) => { const s = shared(f, o); return n + [0, 100, 1e5, 1e8][s] + (f.style === o.style) * 10 + near(f.hair, o.hair); }, 0)
    + kept.reduce((n, o) => n + [0, 1, 1e4, 1e7][shared(f, o)], 0);
  // hair first, then clothes, then colour: each is chosen against what is there, and together again at the end
  let best = null, least = Infinity;
  for (const style of from(STYLES, 0)) for (const hair of from(HAIR, 1)) for (const cloth of from(LISTS.cloth, 2)) for (const shirt of from(LISTS.shirt, 3)) {
    if (cloth === 'roll' && (style === 'swept' || shirt === HIS_BLUE)) continue;   // the main lead's hair and clothes are the lead's own
    const f = { style, hair, cloth, shirt }, c = cost(f);
    if (c < least) { best = f; least = c; }
  }
  return whole({ skin: LISTS.skin[h[4] % LISTS.skin.length], ...best, glasses: h[5] % 4 === 0, earrings: h[6] % 5 === 0, beard: BROWN.includes(best.hair) && h[7] % 6 === 0, grin: h[8] % 3 === 0 });
}

// teams: [{ id, kind, standard }]; standard: the kind's own room, the first of it unless the id already says so. Gives Map id -> figure.
export function teamFigures(dir, teams) {
  const file = path.join(dir, 'figures.json'), known = new Map();
  for (const [id, e] of Object.entries(read(file))) if (e && KINDS.includes(e.kind) && (e.form === undefined || check(e.form))) known.set(id, e);
  const figure = (e) => e.form || HEADS[e.kind];
  const kindOf = (t) => (KINDS.includes(t.kind) ? t.kind : 'building');
  // the standard room of a kind before its others, so that the order the teams are handed in says nothing
  const news = teams.filter((t) => !known.has(t.id)).sort((a, b) => !(a.standard ?? a.id === kindOf(a)) - !(b.standard ?? b.id === kindOf(b)) || String(a.id).localeCompare(String(b.id), 'en', { numeric: true }));
  // every first of its kind first, so that the made-up figures are chosen around all of them
  const later = [];
  for (const t of news) {
    const kind = kindOf(t);
    if (known.has(t.id)) continue;
    if ([...known.values()].some((e) => e.kind === kind && !e.form)) later.push(t); else known.set(t.id, { kind });
  }
  for (const t of later) {
    const there = [...known.values()].map(figure), used = new Set([...known.values()].filter((e) => !e.form).map((e) => e.kind));
    known.set(t.id, { kind: kindOf(t), form: make(String(t.id), there, [...KINDS.filter((k) => !used.has(k)), 'front'].map((k) => HEADS[k])) });
  }
  // a note; if it cannot be written the figures are made again from the same teams
  if (news.length) try { write(file, JSON.stringify(Object.fromEntries(known), null, 1)); } catch {}
  return new Map(teams.map((t) => [t.id, figure(known.get(t.id))]));
}
