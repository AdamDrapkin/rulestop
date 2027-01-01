// "Your limits": each number the office goes by, in plain words, what it is now and where it comes from.
import { STANDARD, JOBS, DAYS, FLOOR } from './limits.mjs';

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const MOST = 10; // agents named under one limit; the rest are counted
const min = (ms) => `${Math.round(ms / 60e3)} min`;
const line = (now, from) => `<p><b>${esc(now)}</b><span>${esc(from)}</span></p>`;
export function limitsList(lim, label, reading = false) {
  const from = (mine) => (mine ? 'Set by you' : 'The standard one');
  const set = (value, standard) => from(value !== standard);
  const pause = (key, title) => {
    const own = lim.agents.filter((a) => a[key] !== lim.plain[key]);
    const rows = own.slice(0, MOST).map((a) => `<p><b>${esc(label(a.agent))}: ${min(a[key])}</b><span>worked out from ${a.jobs} finished jobs</span></p>`).join('') + (own.length > MOST ? `<p><span>And ${own.length - MOST} more agents with longer numbers of their own.</span></p>` : '');
    return `<section class="lim"><h4>${title}</h4>${line(min(lim.plain[key]), set(lim.plain[key], STANDARD[key]))}${rows}</section>`;
  };
  const one = (title, now, where) => `<section class="lim"><h4>${title}</h4>${line(now, where)}</section>`;
  const seats = lim.seats.from === 'records' ? `Worked out from ${lim.seats.days} days of work. Your project's own agents are all seated while there are ${FLOOR} or fewer` : from(lim.seats.from === 'you');
  return `<div class="pop-in" tabindex="0"><h3>Your limits</h3>`
    + (reading ? '<p class="also">Your past jobs are still being worked out. Until then these are the standard numbers, or yours.</p>' : '')
    + pause('quiet', 'Called quiet after no word for') + pause('stuck', 'Called silent after no word for')
    + one('Given up, "Can\'t tell", after', `${lim.plain.give / 3600e3} h`, set(lim.plain.give, STANDARD.give))
    + one('Most seated before the rest are only listed', `${lim.seats.n}`, seats)
    + one('An agent counts as seen for', `${lim.seen} days`, set(lim.seen, STANDARD.seen))
    + one('Lines a panel shows', `${lim.lines}`, set(lim.lines, STANDARD.lines))
    + `<p class="also">An agent gets its own quiet and silent numbers after ${JOBS} finished jobs in 30 days, and the seats follow after ${DAYS} days with work. To set any of these yourself, write "limits" in .office/business.json.</p></div>`;
}
