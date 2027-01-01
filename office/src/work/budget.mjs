// What may be spent: the lines of .rulestop/budget.json. What an open line has used is not in the file, so it is not said here.
import { open, words, dayIn, dayOf, wrongs } from './text.mjs';
export const FILL = 'No spending limit is written down. It shows here once one is asked for with Rulestop\'s budget command and you approve it.';
export const amount = (n, unit) => (unit === 'dollars' ? '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : `${Math.round(n).toLocaleString('en-US')} word pieces`);
const MOST = 1000; // the newest are at the end; assumed
export function budget({ project, now = Date.now() }) {
  const got = open(project, '.rulestop/budget.json'), lines = [], wrong = wrongs(got);
  let all = [];
  if (got && !got.wrong) try { all = JSON.parse(got.raw.trim() || '[]'); if (!Array.isArray(all)) throw 0; } catch { all = []; wrong.push(`${got.rel} is broken: it is not a plain JSON list.`); }
  const rows = got?.raw?.split('\n') || [], today = dayOf(now);
  if (all.length > MOST) { wrong.push(`${got.rel}: only the last ${MOST} limits are read, ${all.length - MOST} more are left out.`); all = all.slice(-MOST); }
  for (const x of all) {
    const unit = x && typeof x === 'object' ? ['tokens', 'dollars'].find((u) => u in x) : '';
    if (!unit || !Number.isFinite(x[unit])) continue;
    const id = words(x.id, 20), said = ['string', 'number'].includes(typeof x.id) ? JSON.stringify(x.id) : null, at = said === null ? -1 : rows.findIndex((l) => l.includes('"id"') && l.includes(said)), until = dayIn(x.until);
    const state = x.closed ? 'closed' : !x.approved_by ? 'waiting' : !until || until < today ? 'past' : 'open';
    lines.push({ id, text: words(x.for) || 'No words for what', limit: amount(x[unit], unit), used: x.closed && Number.isFinite(x.used) ? amount(x.used, unit) : '', until, by: words(x.approved_by, 60), state, file: got.rel, line: at + 1 || 1 });
  }
  return { lines, wrong, ...(lines.length ? {} : { empty: FILL }) };
}
