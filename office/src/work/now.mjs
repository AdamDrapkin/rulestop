// The one answer, fresh: made from the files as they are at this moment, whenever it is asked for. While past jobs are
// still being read for the first time, the days before today are left out and `reading` says so, so that nobody waits.
import { settings } from '../store.mjs';
import { business } from '../business.mjs';
import { workOut } from '../limits.mjs';
import { readState } from '../readers/index.mjs';
import { gather, spendRows } from './index.mjs';
export function workNow({ project, home, past, spend, now = Date.now() }) {
  const hidden = [settings(project).hidden].flat().filter(Boolean), { history, reading, folders, unread } = past.look(hidden, now);
  const lim = workOut({ history, set: business(project).limits });
  const state = readState({ project, home, now, limitsOf: lim.of, reading, folders });
  state.unread ||= unread;
  const out = { ...gather({ project, home, now, state, hidden, folders, old: !reading, idle: lim.plain.stuck }), spend: spendRows(project, home, spend.look(now, hidden), now), reading };
  out.any ||= out.spend.lines.length > 0;
  return out;
}
