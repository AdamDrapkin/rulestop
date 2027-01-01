// Helper runs of today and of the last 7 days, from Claude Code's and Codex's own records: who, the job's short title, how it
// ended. The last day comes from the readers the floor uses. Of the days before, each record's end is read once.
import { miss } from '../missed.mjs';
import path from 'node:path';
import { older as claudeOlder } from '../readers/claude-code.mjs';
import { older as codexOlder } from '../readers/codex.mjs';
import { dayOf } from './text.mjs';
import { claudeHome } from '../reads.mjs';
export const FILL = 'No agent job has run here in the last 7 days, as far as the records of Claude Code and Codex show.';
export const WEEK = 7;
// the first day of the last seven, today among them
export const weekFrom = (now) => { const d = new Date(now); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - WEEK + 1); return d.getTime(); };
export const recordName = (home, file) => { const up = path.relative(home, file || ''); return !file ? '' : up.startsWith('..') ? path.relative(path.dirname(claudeHome(home)), file) : '~/' + up.split(path.sep).join('/'); };
// old: also the days before the last one, which opens their records.
// state: what the readers said of the last day. hidden: the tools the person hid.
export function helpers({ project, home, now = Date.now(), state, hidden = [], folders = new Map(), old = true }) {
  const from = weekFrom(now), c = { project, home, now, folders, from }, show = (id) => !hidden.includes(id);
  const runs = (state?.runs || []).filter((r) => !r.desk && show(r.tool === 'Codex' ? 'codex' : 'claude'));
  const known = new Set(runs.map((r) => r.id));
  if (old) for (const [id, tool, read] of [['claude', 'Claude Code', claudeOlder], ['codex', 'Codex', codexOlder]]) {
    if (show(id)) try { for (const r of read(c)) if (!known.has(r.id)) runs.push({ ...r, tool }); } catch { miss(); /* a reader that fails says nothing */ }
  }
  const lines = runs.filter((r) => r.at >= from && r.at <= now + 60e3).sort((a, b) => b.at - a.at).map((r) => ({
    id: r.id, agent: r.agent, title: r.title, tool: r.tool, at: r.at, born: r.born, day: dayOf(r.at), refused: r.refused || 0, quiet: r.quietMin || 0,
    // working, silent, finished, failed (an error ended it), stopped (by the person), or unknown: the record does not say
    end: r.state === 'working' ? 'working' : r.state === 'stuck' ? 'silent' : r.ended ? 'finished' : r.stop === 'error' ? 'failed' : r.stop === 'stopped' ? 'stopped' : 'unknown',
    file: recordName(home, r.file), line: r.file ? 'last entry' : '',
  }));
  const today = dayOf(now);
  return { lines, today: lines.filter((l) => l.day === today).length, wrong: [], ...(lines.length ? {} : { empty: FILL }) };
}
