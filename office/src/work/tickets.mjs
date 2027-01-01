// Tickets: one Markdown file each, tickets/NN-short-name.md (or .scratch/<work>/issues/). The words at the top say how it
// stands: Status, Owner, Blocked by, Waiting for, Due. They are read the way Rulestop's Tickets pack reads them.
import { open, names, words, nothing, dayIn, dayOf, under, item, chosen } from './text.mjs';

const NAME = /^(\d+)[-_][^/]*(?<![-_]verdict)\.md$/i;
// the second check of a ticket's work, beside it: the first line is the verdict, a By: line says whose it is
const VERDICT = /^(\d+)[-_](?:[^/]*[-_])?verdict\.md$/i;
const HEADS = ['Status', 'Owner', 'Kind', 'Type', 'Limit', 'Due', 'Blocked by', 'Waiting for', 'Finished', 'Resolved', 'Closed', 'Reason', 'Why'];
const HEAD = new RegExp(`^[ \\t]*(?:[-+*][ \\t]+)?\\**(${HEADS.join('|')})\\**[ \\t]*:\\**[ \\t]*(.*)$`, 'i');
const KINDS = [
  ['finished', /^(?:resolved\b|(?:done|closed|finished|completed?)(?:\s+by\b|(?![\w-])(?!\s*[\p{L}]))|shipped\b|merged\b)/u],
  ['doing', /^(?:claimed|in[ -]progress|in[ -]review|doing|started|working)\b/],
  ['failed', /^fail(?:ed|ing|s)?\b/],
  ['stuck', /^(?:stuck|blocked|on[ -]hold|paused|stopped)\b/],
  ['dropped', /^(?:wont[ -]?fix|won't|cancell?ed|dropped|superseded|duplicate|out of scope)\b/],
  ['planned', /^(?:open|to[ -]?do|planned|new|ready|backlog|next|needs|later|not started|unclaimed)\b/],
];
const mark = (s) => s.toLowerCase().replace(/[`*\u2705\u2714\ufe0f"[\]()]/g, '').trim();
export const FILL = 'No tickets yet. A ticket is one small file for one piece of work, such as tickets/01-price-page.md. Ask your agent to write one for each job and they show here.';

const parsed = new WeakMap(); // by what was read of the file, so an unchanged ticket is not worked out again
function parse(got, name) {
  if (parsed.has(got)) return parsed.get(got);
  const head = {}, end = got.lines.findIndex((l) => /^##\s/.test(l));
  got.lines.slice(0, end < 0 ? undefined : end).forEach((l, i) => {
    const m = l.match(HEAD); if (m && !head[m[1].toLowerCase()]) head[m[1].toLowerCase()] = { text: words(m[2].slice(0, 2000).replace(/^\*+|\*+$/g, '')), line: i + 1 };
  });
  const says = (k) => (head[k] && !nothing(head[k].text) ? head[k].text : '');
  const h1 = got.lines.findIndex((l) => /^#\s+\S/.test(l)), goal = under(got, 'Goal')[0];
  const title = h1 >= 0 ? words(got.lines[h1].slice(1), 160).replace(/^#?\d+\s*[:.)-]\s*/, '') : goal ? words(item(goal.text), 160) : words(name.replace(/^\d+[-_]|\.md$/gi, '').replace(/[-_]+/g, ' '), 160);
  const status = mark(says('status')), state = KINDS.find(([, re]) => re.test(status))?.[0] || 'unsure';
  const by = says('blocked by'), owner = says('owner'), waits = says('waiting for');
  const body = (title) => words(under(got, title).map((l) => item(l.text)).join(' '), 240);
  const out = {
    n: Number(name.match(NAME)[1]), title, status: says('status'), state, line: head.status?.line || (h1 >= 0 ? h1 + 1 : goal?.line || 1),
    // a session's own long number is no name to a person
    owner: /^[0-9a-f]{8}-[0-9a-f-]{20,}$/i.test(owner) ? 'An agent session' : words(owner, 60), kind: words(says('kind') || says('type'), 40), limit: says('limit'), due: dayIn(says('due')), dueLine: head.due?.line || 0,
    refs: [...by.matchAll(/\d+/g)].map((m) => Number(m[0])), by, byLine: head['blocked by']?.line || 0,
    waits, person: /^(?:the )?(?:person|you|owner|human|me)\b/i.test(waits) || status.startsWith('ready-for-human'), waitsLine: head['waiting for']?.line || 0,
    day: ['finished', 'resolved', 'closed'].map((k) => dayIn(says(k))).find(Boolean) || dayIn(state === 'finished' ? says('status') : ''),
    reason: says('reason') || says('why'), mends: body('Goal'), done: body('Done looks like'), over: /^(?:resolved|done|closed|finished|completed?)\b/.test(status),
  };
  parsed.set(got, out);
  return out;
}
export function tickets({ project, now = Date.now() }) {
  const home = chosen(project, 'tickets', 'folder') || 'tickets', wrong = [], list = [], verdicts = [];
  const dirs = [home, ...names(project, '.scratch').filter((n) => !n.startsWith('.')).map((n) => `.scratch/${n}/issues`)];
  for (const dir of dirs) {
    const here = [], byNumber = new Map();
    for (const name of names(project, dir)) {
      if (!NAME.test(name)) continue;
      const got = open(project, `${dir}/${name}`);
      if (!got) continue;
      if (got.wrong) { wrong.push(got.wrong); continue; }
      const t = { ...parse(got, name), file: got.rel, at: got.at };
      here.push(t); byNumber.set(t.n, t);
    }
    for (const name of names(project, dir)) {
      const m = name.match(VERDICT), got = m && open(project, `${dir}/${name}`);
      if (!got) continue;
      if (got.wrong) { wrong.push(got.wrong); continue; }
      const at = got.lines.findIndex((l) => l.trim()), by = got.lines.map((l) => l.match(/^[ \t]*\**By[ \t]*:\**(.*)$/i)).find(Boolean);
      verdicts.push({ title: byNumber.get(Number(m[1]))?.title || `Ticket ${Number(m[1])}`, says: words(got.lines[at]?.replace(/^[#* \t]+/, ''), 80), by: words(by?.[1], 60), file: got.rel, line: at < 0 ? '' : at + 1, at: got.at });
    }
    // what a ticket waits on: another ticket of its folder that is not finished or not there, or something in plain words
    for (const t of here) {
      t.blocked = t.refs.map((n) => byNumber.get(n) || { n, gone: true }).filter((b) => b.gone || !b.over).map((b) => ({ n: b.n, title: b.gone ? '' : b.title, gone: !!b.gone }));
      t.outside = !t.refs.length && t.by ? t.by : '';
    }
    list.push(...here);
  }
  // The day a ticket was finished: the day written on it, or else the last change of its file. Files that all changed in
  // the same moment were copied here (a download, a git clone), and then their time says nothing.
  const times = list.map((t) => t.at).sort((a, b) => a - b), today = dayOf(now);
  const near = (at) => { let lo = 0, hi = times.length; while (lo < hi) { const m = (lo + hi) >> 1; if (times[m] < at - 2000) lo = m + 1; else hi = m; } let n = 0; for (let i = lo; i < times.length && times[i] <= at + 2000; i++) n++; return n; };
  for (const t of list) if (t.state === 'finished') { const day = t.day && t.day <= today ? t.day : ''; t.dayFrom = day ? 'written' : near(t.at) > 4 || t.at > now + 60e3 ? '' : 'file'; t.day = day || (t.dayFrom ? dayOf(t.at) : ''); }
  return { list, verdicts, wrong, folder: home, ...(list.length ? {} : { empty: FILL }) };
}
