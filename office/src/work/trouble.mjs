// What stands in the way and is written nowhere as "stuck": a job whose helper is gone, a helper that ended by saying
// it is blocked, and work that waits while nobody is on it. Each is taken only from what was read, never guessed.
import { open, words } from './text.mjs';

const DAY = 24 * 3600e3, GAP = 5 * 60e3;
export function since(ms, now) {
  const d = new Date(ms), clock = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return `Since ${d.toDateString() === new Date(now).toDateString() ? clock : `${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}, ${clock}`}`;
}
// runs: those of one claimed ticket, newest first. touched: the ticket's last change. A job somebody still writes to,
// or whose ticket was changed in the meantime, is not left alone.
export function gone(runs, touched, now, idle) {
  if (!runs.length || runs.some((r) => r.end === 'working' || r.end === 'silent')) return null;
  const l = runs[0];
  if (now - Math.max(l.at, touched || 0) < idle) return null;
  const how = { stopped: 'it was stopped', finished: 'it ended', failed: 'an error ended its turn' }[l.end] || 'nothing has been heard of it';
  return { at: l.at, why: `Its helper is gone: ${how}, and the ticket is still claimed` };
}
// the project's own record of its helpers: one whose last answer begins with BLOCKED, until the same job is begun again
export function saysBlocked(project, now) {
  const got = open(project, '.rulestop/state/helpers.jsonl');
  if (!got?.raw) return [];
  const found = new Map(), tasks = new Map();
  for (const line of got.raw.split('\n')) {
    let e; try { e = JSON.parse(line); } catch { continue; }
    if (!e || typeof e.id !== 'string') continue;
    if (e.event === 'task') tasks.set(e.id, words(e.task, 160));
    if (e.event !== 'start' && e.event !== 'stop') continue;
    const who = words(e.kind, 60) || 'A helper', key = `${who}|${tasks.get(e.id) || e.id}`, said = String(e.result || '').match(/^\s*blocked\b[\s:,.-]*(.*)$/i);
    if (e.event === 'start') { for (const [k, v] of found) if (v.id === e.id) found.delete(k); continue; }
    const at = Date.parse(e.at);
    if (said && at && now - at < DAY) found.set(key, { id: e.id, who, text: tasks.get(e.id) || 'A job with no title', why: `Says it is blocked${said[1] ? `: ${words(said[1], 120)}` : ''}`, at });
    else found.delete(key);
  }
  return [...found.values()];
}
// Work is ready, the main session's turn is over, it asks nothing and no helper is at work. Only once that has stayed so
// for the set time, as seen by the looks of this office: after a gap in the looking the time begins again.
const waiting = new Map();
export function unattended(project, free, now, idle) {
  if (!free) { waiting.delete(project); return null; }
  let w = waiting.get(project);
  if (!w || now - w.seen > GAP || now < w.seen) waiting.set(project, w = { from: now });
  w.seen = now;
  return now - w.from >= idle ? w.from : null;
}
