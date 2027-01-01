// One answer from everything the project and the tools' records already say: what needs the person, what is planned, in
// progress, stuck or failed, finished, and what was used. Each piece of work stands in one of the lists, each line says
// where it is written, and a list with nothing in it says what would fill it.
import { missed, CANT } from '../missed.mjs';
import { weekWords } from '../week.mjs';
import path from 'node:path';
import { tickets } from './tickets.mjs';
import { decisions } from './decisions.mjs';
import { rules } from './rules.mjs';
import { progress } from './progress.mjs';
import { handovers, questions } from './handovers.mjs';
import { budget, amount } from './budget.mjs';
import { helpers, weekFrom, recordName } from './helpers.mjs';
import { have, clientLists } from './have.mjs';
import { SILENT } from './spend.mjs';
import { since, gone, saysBlocked, unattended } from './trouble.mjs';
import { states } from './states.mjs';
import { dayOf, words } from './text.mjs';
import { mask, maskDeep } from '../mask.mjs';
import { ROOMS, suggestRoom } from '../rooms.mjs';
import { titleWords, ASKED, askedWords, STEPS } from '../sentences.mjs';

const MOST = 500, DAY = 24 * 3600e3, LEFT = 3 * 3600e3; // LEFT: hours without a change and no run behind a claim
// an owner's words that mean the session the person talks to, which writes no run of its own
const LEAD = /^(?:your |the )?(?:main(?: assistant| session)?|lead|claude(?: code)?|codex|assistant)$/i;
const FILL = {
  needs: 'Nothing that is written down waits for you. A question from your agent, or a ticket that says "Waiting for: person", shows here.',
  doing: 'Nothing is in progress. A ticket shows here once an agent claims it, and an agent while it works.',
  stuck: 'Nothing is stuck or failed, as far as the tickets and records say.',
  finished: 'Nothing finished in the last 7 days. A ticket shows here once its status is resolved, and an agent\'s job once it ends.',
};
const short = (day) => new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(day + 'T00:00:00Z'));
const ago = (ms, now) => { const m = Math.max(0, Math.round((now - ms) / 60e3)); return m < 1 ? 'just now' : m < 90 ? `${m} min ago` : m < 2880 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`; };
// the kind of work from its words, as the rooms are chosen; no word that tells it means no kind
const kindOf = (t) => { const id = suggestRoom(t, ''); return id ? ROOMS[id].name : ''; };
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export function gather({ project, home, now = Date.now(), state, hidden = [], folders, old = true, idle = 20 * 60e3 }) {
  const before = missed(), c = { project, home, now, state, hidden, folders, old }, today = dayOf(now), from = dayOf(weekFrom(now));
  const T = tickets(c), D = decisions(c), R = rules(c), P = progress(c), H = handovers(c), Q = questions(c), B = budget(c), J = helpers(c);
  for (const l of J.lines) l.title = mask(l.title);
  const records = (tool) => (tool === 'Codex' ? 'Codex\'s records' : 'Claude Code\'s records');
  const row = (x) => ({ who: '', kind: '', why: [], day: '', since: null, mends: '', done: '', ...x, source: `${x.from || x.file}${x.line ? `, ${typeof x.line === 'number' ? `line ${x.line}` : x.line}` : ''}` });
  // a record's whole path is long: the line shows whose it is and its name, and `file` has all of it
  const recordOf = (l) => (l.file ? `${records(l.tool)}, ${l.file.split('/').at(-1)}` : '');
  const needs = [], planned = [], doing = [], stuck = [], ended = [], unsure = [];

  for (const a of state?.main.asks || []) needs.push(row({ text: ASKED[a] || ASKED.waiting, who: a === 'codex-question' ? 'Codex' : 'Claude Code', file: records(a === 'codex-question' ? 'Codex' : ''), line: 'last entry' }));
  const desks = (state?.runs || []).filter((r) => r.desk && !hidden.includes(r.source)), record = '.rulestop/state/session-record.jsonl';
  for (const r of desks.filter((r) => r.asks)) needs.push(row({ text: askedWords(r.desk), who: r.desk, file: '.rulestop/log', line: '' }));
  for (const q of Q.lines) needs.push(row({ text: q.text, why: ['Asked in writing'], note: true, file: q.file, line: q.line }));
  for (const h of H.list) for (const w of h.waits) needs.push(row({ text: w.text, why: ['Left for you in a handover'], note: true, file: w.file, line: w.line }));

  // a ticket and the run that did it, by the same owner under the same title, are one piece of work and counted once.
  // The ticket speaks for both, but a run at work, silent or failed is not hidden behind the ticket
  const same = (who, title) => `${who}|${mask(String(title))}`.toLowerCase().replace(/[^\p{L}\p{N}|]+/gu, ' ').trim();
  const ticketed = new Set(T.list.filter((t) => t.owner && t.state !== 'dropped').map((t) => same(t.owner, t.title)));
  const byWork = new Map(T.list.filter((t) => t.owner).map((t) => [same(t.owner, t.title), t]));
  // a job that failed and was then done again by the same helper is no longer a failure
  const again = (l) => J.lines.some((o) => o.at > l.at && o.agent === l.agent && o.title === l.title);
  const troubled = new Set(J.lines.filter((l) => l.title && (l.end === 'working' || l.end === 'silent' || (l.end === 'failed' && now - l.at < DAY && !again(l)))).map((l) => same(l.agent, titleWords(l.title))));
  // a ticket that waits for the person stands under Needs you, so its silent or failed run is not counted again
  const yours = new Set(T.list.filter((t) => t.owner && t.person && t.state !== 'finished' && t.state !== 'dropped').map((t) => same(t.owner, t.title)));

  // said by a helper itself; a ticket of that job that is finished has answered it
  const blocked = saysBlocked(project, now).filter((b) => !T.list.some((t) => t.state === 'finished' && same(t.owner, t.title) === same(b.who, b.text)) && !yours.has(same(b.who, b.text)));
  const said = new Set(blocked.map((b) => same(b.who, b.text)));
  for (const t of T.list) {
    if (t.owner && (t.state === 'doing' || t.state === 'planned') && !t.person && said.has(same(t.owner, t.title))) continue;
    if (t.owner && (t.state === 'doing' || t.state === 'planned') && !t.person && troubled.has(same(t.owner, t.title))) continue;
    const why = [], late = t.due && t.due < today;
    const dated = t.due ? [`${late ? 'Was due' : 'Due'} ${short(t.due)}`] : [];
    // what stands in its way, for whoever reads it: a ticket by its name, not only its number
    const waits = t.blocked.map((b) => (b.gone ? `Blocked by ticket ${b.n}, which is not there` : `Blocked by: ${b.title}`)).concat(t.outside ? [`Blocked by: ${t.outside}`] : []);
    const base = { id: t.file, text: t.title, who: t.owner, kind: t.kind ? cap(t.kind) : kindOf(t.title), file: t.file, line: t.line, ticket: true, mends: t.mends, done: t.done };
    if (t.state === 'finished') { ended.push(row({ ...base, day: t.day, at: t.at, why: t.dayFrom === 'file' ? ['Day taken from the file\'s last change'] : t.day ? [] : ['The day is not written'] })); continue; }
    if (t.state === 'dropped') continue;
    if (t.reason) why.push(words(t.reason));
    why.push(...waits);
    if (t.waits) why.push(`Waits for: ${t.waits}`);
    why.push(...dated);
    const x = { ...base, why, due: t.due, late: !!late, since: t.at || null }; // a ticket: its last change
    // what waits for the person stands under Needs you, and there only
    if (t.person) { needs.push(row({ ...base, why: ['This ticket waits for you', ...dated], due: t.due, late: !!late, note: true, line: t.waitsLine || t.line })); continue; }
    if (t.state === 'unsure') { unsure.push(row({ ...x, why: [t.status ? `Its status says "${words(t.status, 40)}"` : 'No status is written on it', ...why] })); continue; }
    if (t.state === 'planned') { planned.push(row(x)); continue; }
    const bad = t.state === 'stuck' || t.state === 'failed';
    if (bad || waits.length) { stuck.push(row({ ...x, failed: t.state === 'failed', why: bad && !why.length ? [`${t.state === 'failed' ? 'It failed; the' : 'The'} ticket does not say why`] : t.state === 'failed' ? [`Failed: ${why[0]}`, ...why.slice(1)] : why })); continue; }
    const left = t.owner && gone(J.lines.filter((l) => l.title && same(l.agent, titleWords(l.title)) === same(t.owner, t.title)), t.at, now, idle);
    if (left) { stuck.push(row({ ...x, since: left.at, why: [left.why, ...why] })); continue; }
    // claimed by nobody, untouched past the stuck time and no helper at work under its title: it is not in progress
    if (t.state === 'doing' && !t.owner && !t.person && now - t.at >= idle && !J.lines.some((l) => l.end === 'working' && same('', titleWords(l.title || '')) === same('', t.title))) { stuck.push(row({ ...x, since: t.at, failed: false, why: ['Nobody is on it', ...why] })); continue; }
    // claimed by name, untouched for hours and nothing behind it: no run of this job, and its owner is not at work
    if (t.state === 'doing' && t.owner && !t.person && now - t.at >= Math.max(LEFT, idle) && !J.lines.some((l) => (l.title && same(l.agent, titleWords(l.title)) === same(t.owner, t.title)) || (l.end === 'working' && same(l.agent, '') === same(t.owner, '')))
      && !desks.some((r) => r.state === 'working' && same(r.desk, '') === same(t.owner, '')) && !(state?.main.state === 'working' && LEAD.test(t.owner))) {
      stuck.push(row({ ...x, since: t.at, failed: false, why: [`Claimed by ${t.owner}, but no run of it is recorded and the ticket was last changed ${ago(t.at, now)}`, ...why] })); continue;
    }
    if (!t.owner) why.unshift('Nobody is named on it');
    // a ticket nobody touched for a day is still in progress by its own words; the page says how old they are
    if (now - t.at > DAY) why.push(`Ticket last changed ${ago(t.at, now)}`);
    doing.push(row(x));
  }
  for (const x of B.lines) if (x.state === 'waiting') needs.push(row({ text: `A spending limit waits for your yes: ${x.text}, ${x.limit}`, note: true, file: x.file, line: x.line }));

  if (state?.main.state === 'working') doing.push(row({ text: Object.hasOwn(STEPS, state.main.step) ? STEPS[state.main.step] : 'Working', who: 'Your main assistant', why: ['At work now'], file: records(state.main.tools?.[0]), line: 'last entry', live: true }));
  const carried = new Set(); // tickets whose run already stands under In progress as that ticket
  for (const l of J.lines) {
    const bad = l.end === 'working' || l.end === 'silent' || l.end === 'failed';
    if (l.title && (l.end === 'silent' || l.end === 'failed') && yours.has(same(l.agent, titleWords(l.title)))) continue;
    if (l.title && ticketed.has(same(l.agent, titleWords(l.title))) && !(bad && !T.list.some((t) => t.state === 'finished' && same(t.owner, t.title) === same(l.agent, titleWords(l.title))))) continue;
    const x = { id: l.id, text: l.title ? titleWords(l.title) : 'A job with no title', who: l.agent, kind: kindOf(l.title), file: l.file, from: recordOf(l), line: l.line, live: true, since: l.born || null };
    const t = l.title && byWork.get(same(l.agent, titleWords(l.title)));
    if (l.title && said.has(same(l.agent, titleWords(l.title))) && l.end !== 'working') continue;
    if (t) { x.mends = t.mends; x.done = t.done; }
    // the ticket of this job already stands under Stuck: one thing, one line, and what the run says is added to it
    const held = l.title && stuck.find((s) => s.ticket && same(s.who, s.text) === same(l.agent, titleWords(l.title)));
    if (held && (l.end === 'silent' || (l.end === 'failed' && now - l.at < DAY && !again(l)))) {
      held.why.push(l.end === 'silent' ? since(l.at, now).replace('Since', 'No word from its agent since') : `An error ended its turn, ${ago(l.at, now)}`);
      continue;
    }
    if (l.end === 'working') {
      // the run of a ticket that is under way is that ticket: it counts as a ticket in progress, and only once
      const of = t && !yours.has(same(l.agent, titleWords(l.title))) && (t.state === 'doing' || t.state === 'planned') && !carried.has(t.file) && carried.add(t.file) ? { ticket: true, since: l.at || null } : {};
      doing.push(row({ ...x, ...of, why: [`Started ${ago(l.born, now)}`, ...(l.quiet ? [`Quiet for ${l.quiet} min`] : [])] }));
    }
    else if (l.end === 'silent') stuck.push(row({ ...x, since: l.at, why: [since(l.at, now).replace('Since', 'No word since')] }));
    else if (l.end === 'failed' && now - l.at < DAY && !again(l)) stuck.push(row({ ...x, since: l.at, failed: true, why: [`An error ended its turn, ${ago(l.at, now)}`] }));
    else if (l.end === 'finished') ended.push(row({ ...x, day: l.day, at: l.at, why: l.refused ? [l.refused === 1 ? 'One step was refused' : `${l.refused} steps were refused`] : [] }));
  }
  for (const r of desks) {
    const last = `Last action ${ago(r.at, now)}`, x = { id: r.id, who: r.desk, file: record, line: 'last entries', live: true, since: r.born || null };
    if (r.state === 'working') doing.push(row({ ...x, text: Object.hasOwn(STEPS, r.step) ? STEPS[r.step] : 'Working', why: [last] }));
    else if (!r.asks) unsure.push(row({ ...x, text: `${r.desk} may still be at work`, why: [last, 'It does not say when it finishes'] }));
  }

  for (const b of blocked) stuck.push(row({ id: `blocked:${b.id}`, text: b.text, who: b.who, kind: kindOf(b.text), why: [b.why], since: b.at, file: '.rulestop/state/helpers.jsonl', line: '', tell: true }));
  // a team on another machine says one line on its branch; only BLOCKED is somebody who is stuck
  for (const s of states({ project, now }).lines) if (s.word === 'BLOCKED') stuck.push(row({ id: `team:${s.branch}`, text: s.job || 'A team\'s job', who: s.branch, why: [`Says it is blocked${s.note ? `: ${s.note}` : ''}`], since: s.at, file: 'STATE', from: `branch ${s.branch}, file STATE`, tell: true }));
  const ready = T.list.filter((t) => t.state === 'planned' && !t.person && !t.waits && !t.blocked.length && !t.outside).length;
  const alone = unattended(project, !!state?.available && state.main.state === 'idle' && !state.main.asks.length && ready > 0 && !J.lines.some((l) => l.end === 'working') && !desks.some((r) => r.state === 'working' || r.asks), now, idle);
  if (alone) stuck.push(row({ id: 'lead:waiting', text: `${ready} ${ready === 1 ? 'ticket is' : 'tickets are'} ready and nobody is on ${ready === 1 ? 'it' : 'them'}`, who: 'Your main assistant', why: ['Work waits and no agent is at work'], since: alone, file: T.folder, line: '', tell: true }));
  for (const s of stuck) if (s.since && !s.why.some((w) => /^No word since/.test(w))) s.told = since(s.since, now);

  const seen = new Set(), once = needs.filter((n) => { const k = n.text.toLowerCase().replace(/\W+/g, ' ').trim(); return !k || (!seen.has(k) && seen.add(k)); });
  const late = (a, b) => (b.late ? 1 : 0) - (a.late ? 1 : 0);
  planned.sort(late); doing.sort(late); stuck.sort(late);
  ended.sort((a, b) => b.day.localeCompare(a.day) || b.at - a.at);
  // "finished" counts tickets, everywhere it is said; a helper's job is listed with them and counted beside them
  const week = ended.filter((e) => e.day && e.day >= from && e.day <= today), count = (l) => ({ today: l.filter((e) => e.day === today).length, week: l.length });
  const done = { ...count(week.filter((e) => e.ticket)), helperJobs: count(week.filter((e) => !e.ticket)), undated: ended.filter((e) => !e.day).length, undatedLines: ended.filter((e) => !e.day).slice(0, MOST), lines: week.slice(0, MOST) };
  const unread = !!state?.unread || missed() > before;
  const part = (l, fill) => ({ total: l.length, lines: l.slice(0, MOST), ...(l.length ? {} : { empty: unread && fill ? CANT : fill }) });
  const plain = (l) => l.map((x) => row(x));
  const out = {
    built: new Date(now).toISOString(), unread, today, have: have({ project, home, hidden, read: { rules: R, decisions: D, budget: B } }),
    needs: part(once, FILL.needs), planned: part(planned, T.empty || 'Nothing is planned: every ticket is started or finished.'), doing: part(doing, FILL.doing), stuck: part(stuck, FILL.stuck),
    finished: { ...done, total: done.week, ...(week.length ? {} : { empty: unread ? CANT : done.undated ? `${done.undated} finished ${done.undated === 1 ? 'ticket does' : 'tickets do'} not say on which day.` : FILL.finished }) },
    unsure: part(unsure, ''), tickets: T.list.length,
    next: { total: P.next ? 1 : 0, lines: P.next ? [row(P.next)] : [], ...(P.next ? {} : { empty: unread ? CANT : P.empty.next }) },
    decisions: part(plain([...D.lines].reverse().map((d) => ({ ...d, who: d.by, why: [] }))), D.empty),
    rules: part(R.lines.map((r) => row({ text: r.text, why: [r.note ? `${r.word}: ${r.note}` : r.word], held: r.held, file: r.file, line: r.line })), R.empty),
    progress: part(plain([...P.lines].reverse()), P.empty.done),
    handovers: part(H.list.map((h) => row({ text: (h.next[0] || h.left[0] || h.asked[0] || h.waits[0]).text, who: h.name, why: [`Written ${ago(h.at, now)}`, ...(h.left.length ? [`Not done: ${h.left[0].text}`] : [])], file: h.file, line: h.line })), H.empty),
    helpers: { today: J.today, ...part(J.lines.map((l) => row({ text: l.title ? titleWords(l.title) : 'A job with no title', who: l.agent, day: l.day, end: l.end, file: l.file, from: recordOf(l), line: l.line })), J.empty) },
    budget: part(B.lines.map((b) => row({ text: b.text, limit: b.limit, used: b.used, state: b.state, why: [{ waiting: 'Waits for your yes', open: `Approved by ${b.by}`, past: 'Past its date', closed: 'Closed' }[b.state], b.used ? `Used ${b.used}` : '', b.until ? `Until ${short(b.until)}` : ''].filter(Boolean), file: b.file, line: b.line })), B.empty),
    verdicts: part(T.verdicts.sort((a, b) => b.at - a.at).map((v) => row({ text: v.title, why: [v.says || 'Nothing is written in it', v.by ? `By ${v.by}` : 'No name on it'], file: v.file, line: v.line })), 'No verdict yet. A check of a ticket\'s work shows here once it is written beside the ticket, such as tickets/01-verdict.md.'),
    clients: part(clientLists(project).flatMap((p) => p.entries.map((e) => row({ text: e.text, why: [p.name], file: p.from, line: '' }))), 'No list of clients.'),
    wrong: [...new Set([T, D, R, P, H, Q, B].flatMap((x) => x.wrong))],
  };
  // is there anything to show at all? An office with nothing of this stays as it was
  out.any = ['needs', 'planned', 'doing', 'stuck', 'unsure', 'finished', 'next', 'decisions', 'rules', 'progress', 'handovers', 'helpers', 'budget', 'verdicts'].some((k) => out[k].total) || out.wrong.length > 0 || out.tickets > 0;
  return maskDeep(out);
}
// what each tool recorded as used, in the same form as the other lines
export function spendRows(project, home, { tools, reading, unread }, now = Date.now()) {
  const limitWords = weekWords(home, now);
  const tokens = (n) => amount(n, 'tokens');
  const lines = tools.map((t) => {
    // a figure an hour old or more says its age; one older than its own window says nothing about the window now
    const age = t.limit && Number.isFinite(t.limit.t) ? Math.round((now - t.limit.t) / 60000) : 0;
    const l = t.limit && !(t.limit.minutes && age >= t.limit.minutes) ? t.limit : null, window = !l ? '' : l.minutes >= 1440 ? ` of its ${Math.round(l.minutes / 1440)}-day limit` : l.minutes ? ` of its ${Math.round(l.minutes / 60)}-hour limit` : ' of its limit';
    const inside = path.relative(project, t.file), file = inside.startsWith('..') ? recordName(home, t.file) : inside.split(path.sep).join('/');
    return { text: t.tool, says: t.says, today: t.today, week: t.week, used: t.says ? `${tokens(t.today)} today, ${tokens(t.week)} in 7 days` : SILENT, limit: t.tool === 'Claude Code' && limitWords ? limitWords : l ? `${Math.round(l.percent)}%${window} used${age >= 60 ? `, reported ${ago(t.limit.t, now)}` : ''}` : SILENT, source: inside.startsWith('..') ? `${t.tool}'s records` : file, file, line: '' };
  });
  return { total: lines.length, lines: maskDeep(lines), reading, ...(lines.length ? {} : { empty: unread ? CANT : 'No tool has recorded any use here in the last 7 days.' }) };
}
