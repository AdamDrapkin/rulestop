// The side panel and the strip under the floor: what is planned, in progress, stuck or failed, what was used, and what
// comes next. Every figure is one that was read; where there is none the words say what would fill the place.
const ORDER = 'Order: late ones first, then by ticket number. Nothing else ranks them.';
const NEXT = 3;

// the rows of a task's card: a ticket that does not say is said to not say
export const taskRows = (x) => [['Who', x.who || 'Nobody is named'], ['Kind of work', x.kind || 'Not said'],
  ['What it mends', x.mends || 'The ticket does not say (it has no Goal section).'],
  ['Since', x.told?.slice(6)],
  ['Why it stands here', x.why.join('. ') || 'Nothing more is written about why.'],
  ['Done looks like', x.done || 'The ticket does not say (it has no "Done looks like" section).'], ['Written in', x.source]];

export function panelParts({ work, used, show, needsCount, blind, esc, ago, now, sec, li, lineCard }) {
  const own = (k) => work[k].lines.filter((x) => x.ticket);
  const has = work.tickets > 0; // without tickets there is nothing to list by how it stands
  const meta = (words) => `<p class="meta">${esc(words)}</p>`;
  // where something could not be read, an empty list is not said as none
  const none = blind ? "Can't tell" : 'None', or = (words) => (blind ? 'Not everything could be read just now.' : words);
  const rows = (lines, mark, label, extra = () => []) => `<ul>${lines.map((x) => li(mark(x), label(x), {
    who: (x.who.length > 30 ? `${x.who.slice(0, 30)}…` : x.who) || 'Nobody yet',
    what: [x.text.replace(/\.$/, ''), ...x.why.filter((w) => !/^(?:Day taken from|Nobody is named on it$|Ticket last changed)/.test(w)), ...extra(x)].join('. '),
    card: lineCard(x),
  })).join('')}</ul>`;
  // as many as the side panel holds; the dashboard has all
  // the button opens the part of the dashboard that holds these same lines; `tickets` asks for the tickets alone
  const some = (all, most, body, part, tickets = true) => body(all.slice(0, most)) + (all.length > most ? `<button type="button" class="see more" data-records data-part="${part}"${tickets ? ' data-tickets' : ''}>All ${all.length}${tickets ? ' tickets' : ''} on the dashboard</button>` : '');

  return (most) => {
    const out = { needs: '', plan: '', doing: '', planned: '', stuck: '', spend: '', finished: '', strip: '' };
    if (has && !needsCount && show('needs')) out.needs = `<section class="sec pk-wide" data-p="needs-none"><div class="head"><h2>Needs you</h2><span class="big">${none}</span></div>${meta(or(work.needs.empty || 'Nothing waits for you.'))}</section>`;
    const doing = own('doing'), planned = own('planned'), finished = own('finished');
    const bad = work.stuck.lines; // the same lines as the dashboard's Stuck: tickets, silent jobs and failed ones
    if (has && show('running')) {
      const kinds = new Map();
      for (const x of [...doing, ...planned]) { const k = x.kind || 'Kind of work not named'; kinds.set(k, (kinds.get(k) || 0) + 1); }
      const chips = [...kinds].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k, n]) => `<li class="chip">${esc(k)} ${n}</li>`).join('');
      out.plan = sec('Tickets planned / in progress', doing.length + planned.length || none, (chips ? `<ul class="pk-kinds" aria-label="Count for each kind of work">${chips}</ul>${meta(ORDER)}` : meta(or('No ticket is planned or in progress. A ticket shows here once it is written.'))), 'plan');
      out.doing = sec('Tickets in progress', doing.length || none, doing.length ? some(doing, most, (l) => rows(l, () => 'work', () => 'In progress', (x) => (x.since ? [`Last change ${ago(x.since, now)}`] : [])), 'running') : meta(or('No ticket is in progress. A ticket shows here once an agent claims it.')), 'w-doing');
    }
    if (has) out.planned = sec('Planned', planned.length || none, planned.length ? some(planned, most, (l) => rows(l, () => 'quiet', () => 'Planned'), 'planned') : meta(or(work.planned.empty || 'No ticket waits to be started. An open ticket shows here.')), 'w-planned');
    if (has && show('silent')) out.stuck = sec('Stuck or failed work', work.stuck.total || none, bad.length ? some(bad, most, (l) => rows(l, (x) => (x.failed && !x.ticket ? 'error' : 'stuck'), (x) => (x.failed ? 'Failed' : x.why.some((w) => /^No word/.test(w)) && !x.ticket ? 'Silent' : 'Stuck'), (x) => (x.told ? [x.told] : [])), 'stuck', false) : meta(blind ? or('') : work.stuck.empty || 'Nothing is stuck or failed.'), 'w-stuck');
    if (has && show('done')) {
      const said = `${finished.filter((x) => x.day === work.today).length} today, ${finished.length} in 7 days`;
      const list = (l) => some(l, most, (x) => rows(x, () => 'fin', () => 'Finished'), 'finished');
      // those whose day is not written are named too, under the others
      const undated = work.finished.undatedLines || [], more = undated.length ? meta('Finished, the day not written:') + list(undated) : '';
      out.finished = sec('Tickets finished', finished.length ? said : undated.length ? '' : none, (finished.length ? list(finished) : undated.length ? '' : meta(blind ? or('') : work.finished.empty || 'No ticket finished in the last 7 days. A ticket shows here once its status is resolved.')) + more, 'w-finished');
    }
    // only what a tool recorded; no figure is worked out here
    if (used) {
      const body = used.lines.length
        ? `<ul>${used.lines.map((l) => `<li class="pk-spend"><b>${esc(l.text)}</b><span class="meta">Used: ${esc(l.used)}</span><span class="meta">Limit: ${esc(l.limit)}</span></li>`).join('')}</ul>`
        : meta(`This tool does not say. ${used.reading ? 'Its records are still being read.' : used.empty || ''}`.trim());
      out.spend = sec('Spend and limits', '', body, 'spend');
    }
    if (has) {
      const btn = (x, words) => `<button type="button" class="latest pk-task" data-card="${esc(lineCard(x))}" title="${esc(words)}">${esc(words)}</button>`;
      const today = finished.filter((x) => x.day === work.today);
      out.strip = `<div class="done pk-next" data-p="next"><p class="meta">Next up</p>${planned.length ? planned.slice(0, NEXT).map((x) => btn(x, x.text)).join('') : `<p class="latest">${or('Nothing planned. An open ticket shows here.')}</p>`}</div>`
        + (show('done') ? `<div class="done pk-fin" data-p="fin"><p class="meta">Tickets finished today: ${today.length || (blind ? "can't tell" : 'none')}</p>${today.length ? today.slice(0, NEXT).map((x) => btn(x, x.text)).join('') : '<p class="latest">A resolved ticket shows here.</p>'}</div>` : '');
    }
    return out;
  };
}
