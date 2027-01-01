// Everything the search can find: what the office already reads, through the office's own readers, as flat entries.
// Nothing else is opened and nothing is written. Whatever looks like a key or a token is blanked before it leaves.
import fs from 'node:fs'; import os from 'node:os';
import { findAgents } from '../finder.mjs';
import { findOthers } from '../others.mjs';
import { business } from '../business.mjs';
import { settings } from '../store.mjs';
import { readState } from '../readers/index.mjs';
import { workOut } from '../limits.mjs';
import { list as records } from '../records.mjs';
import { stoppedToday } from '../stopped.mjs';
import { gather, spendRows } from '../work/index.mjs';
import { tickets } from '../work/tickets.mjs';
import { decisions } from '../work/decisions.mjs';
import { progress } from '../work/progress.mjs';
import { handovers } from '../work/handovers.mjs';
import { spendOf } from '../work/spend.mjs';
import { open, under, item, words } from '../work/text.mjs';
import { mask } from '../mask.mjs';

const BLANK = '[hidden]';
// shapes of keys that are recognised on their own
const KEYS = [
  /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)/g,
  /\b(?:sk|rk|pk)[-_][A-Za-z0-9_-]{16,}/g, /\bgh[pousr]_[A-Za-z0-9]{16,}/g, /\bgithub_pat_\w{20,}/g, /\bAKIA[0-9A-Z]{16}\b/g,
  /\bAIza[\w-]{30,}/g, /\bxox[abprs]-[\w-]{10,}/g, /\beyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]+/g, /\b[0-9a-fA-F]{32,}\b/g,
  /\b(?=[A-Za-z0-9+=]*\d)(?=[A-Za-z0-9+=]*[a-z])(?=[A-Za-z0-9+=]*[A-Z])[A-Za-z0-9+=]{32,}/g,
];
// and what is written after a word that says it is one
const SAID = /\b((?:password|passwd|passcode|pwd|secret|token|api[ _-]?key|access[ _-]?key|private[ _-]?key|key|bearer)\b["'`]?\s*(?:[:=]|\bis\b)\s*|bearer\s+)(?!\[hidden\])["'`]?[^\s"'`,;]{6,}/gi;
const URL_PASS = /(\b[a-z][a-z0-9+.-]*:\/\/[^\s/:@]+:)[^\s/@]+@/gi;
// what is blanked here, and then all that the page's own mask hides
const blank = (v) => mask(KEYS.reduce((s, re) => s.replace(re, BLANK), String(v ?? '')).replace(SAID, `$1${BLANK}`).replace(URL_PASS, `$1${BLANK}@`));
const noon = (day) => (day ? new Date(day + 'T12:00:00').getTime() : null);

export function collect({ project, home = os.homedir(), now = Date.now() }) {
  project = fs.realpathSync(project);
  const set = settings(project), hidden = [set.hidden].flat().filter(Boolean), out = [], ids = new Set();
  const add = (kind, id, title, { text = '', date = null, who = '', view, ref = id }) => {
    title = words(blank(title), 240);
    if (!title) return;
    // an id can be made of a line's own words, so it is blanked like them
    const own = blank(id);
    let key = `${kind}:${own}`;
    for (let n = 2; ids.has(key); n++) key = `${kind}:${own}~${n}`;
    ids.add(key);
    out.push({ id: key, kind, title, text: blank(text), date: Number.isFinite(date) && date > 0 ? date : null, who: blank(who), where: { view, ref: mask(ref) } });
  };

  // agents: Claude Code's, other tools' and those the person wrote down; a source the person hid gives nobody
  const found = findAgents(project, home), theirs = findOthers(project, home);
  const biz = business(project, [...found.agents, ...theirs.agents].map((a) => a.name));
  const agents = [...found.agents.map((a) => ({ ...a, tool: 'claude' })), ...theirs.agents, ...biz.others.map((o) => ({ tool: 'others', name: o.name, description: o.what }))];
  for (const a of agents) if (!hidden.includes(a.tool)) add('agent', a.id || a.name, a.name, { text: a.description, who: a.name, view: 'agents', ref: a.id || a.name });

  const state = readState({ project, home, now, limitsOf: workOut({ history: [], set: biz.limits }).of });
  const c = { project, home, now, state, hidden }, work = gather({ ...c, old: true });

  // every ticket, also those the dashboard no longer lists
  const stands = new Map();
  for (const view of ['doing', 'stuck', 'planned', 'finished', 'unsure']) for (const r of work[view].lines) if (r.ticket) stands.set(r.id, { view, r });
  const filed = new Set();
  for (const t of tickets(c).list) {
    const got = open(project, t.file), at = stands.get(t.file);
    const waits = t.person && t.state !== 'finished' && t.state !== 'dropped';
    const kind = waits ? 'question' : t.state === 'planned' ? 'planned' : 'work';
    const view = waits ? 'needs' : at?.view || (t.state === 'planned' ? 'planned' : 'finished');
    const goal = got?.lines ? under(got, 'Goal').map((x) => words(blank(item(x.text)))) : [];
    filed.add(t.file);
    add(kind, t.file, t.title, { text: [...goal, t.reason, ...(at?.r.why || []), t.status && `Status: ${t.status}`, t.due && `Due ${t.due}`].filter(Boolean).join('\n'), date: noon(t.day) ?? t.at, who: t.owner, view, ref: t.file });
  }
  for (const n of work.needs.lines) {
    const file = n.source.split(',')[0];
    if (filed.has(file) || file === '.rulestop/budget.json') continue; // said by the ticket or the limit itself
    add('question', n.source, n.text, { text: n.why.join('\n'), date: n.note ? open(project, file)?.at : now, who: n.who, view: 'needs', ref: n.source });
  }
  for (const d of decisions(c).lines) add('decision', `${d.file}:${d.line}`, d.text, { text: [d.why, d.by && `Said by ${d.by}`].filter(Boolean).join('\n'), date: noon(d.day), view: 'decisions', ref: `${d.file}:${d.line}` });
  for (const r of work.rules.lines) add('rule', r.source, r.text, { text: r.why.join('\n'), view: 'rules', ref: r.source });
  const P = progress(c);
  for (const l of P.lines) add('work', `${l.file}:${l.line}`, l.text, { date: noon(l.day), view: 'progress', ref: `${l.file}:${l.line}` });
  if (P.next) add('work', 'next', P.next.text, { text: 'Next step', view: 'next', ref: `${P.next.file}:${P.next.line}` });
  for (const h of handovers(c).list) {
    const all = [['Not done', h.left], ['Next step', h.next], ['Waiting on the person', h.waits], ['Asked', h.asked]].flatMap(([k, l]) => l.map((x) => `${k}: ${x.text}`));
    add('work', h.file, `Handover${h.name ? `: ${h.name}` : ''}`, { text: all.join('\n'), date: h.at, view: 'handovers', ref: h.file });
  }
  for (const l of work.helpers.lines) add('work', `helper:${l.source}:${l.who}:${l.text}`, l.text, { text: `A helper's job, ${l.end}`, date: noon(l.day), who: l.who, view: 'helpers', ref: l.source });

  for (const b of work.budget.lines) add('spend', `budget:${b.source}`, b.text, { text: [`Spending limit ${b.limit}`, ...b.why].join('\n'), view: 'budget', ref: b.source });
  const spend = spendOf({ project, home, wait: true });
  for (const s of spendRows(project, home, spend.look(now, hidden)).lines) add('spend', `tool:${s.text}`, `${s.text}: what was used`, { text: `Used ${s.used}\nLimit: ${s.limit}`, date: now, view: 'spend', ref: s.text });
  spend.stop();

  if (biz.panels.stopped !== false) for (const [i, s] of (stoppedToday(project, now) || []).entries()) add('refusal', `${s.ms}:${i}`, s.what, { text: 'Stopped by a rule', date: s.ms, view: 'stopped', ref: `s:${i}` });

  for (const p of records(project).parts) for (const e of p.entries) {
    add('record', `${p.id}/${e.id}`, [e.value, e.text].filter(Boolean).join(' '), { text: [`Card: ${p.name}`, e.date, e.state].filter(Boolean).join('\n'), date: noon(e.date), view: 'records', ref: `${p.id}/${e.id}` });
  }
  return out;
}
