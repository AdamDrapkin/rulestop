// Reader for Claude Code's records under the home folder. See README for what it takes from them.
// Takes only: agent name, the finished mark, the short title, the last entry's type, stop reason and the name of a
// question tool, whether it is a stop by the person or by an error, the main session's newest tool name, how many steps of an ended job were refused, the session list's status, and file times. No message text leaves this file.
import fs from 'node:fs'; import path from 'node:path';
import { STANDARD, WINDOW } from '../limits.mjs';
import { stamps, jsonAt } from '../stamps.mjs';
import { slug, claudeHome, recordsDir, sessionsDir } from '../reads.mjs';
import { readPlain } from '../store.mjs';
export { slug };
export const base = claudeHome;
const FRESH = 120e3, RECENT = 600e3, DAY = 24 * 3600e3; // assumed
const ASKS = ['AskUserQuestion', 'ExitPlanMode'];
import { miss, whole } from '../missed.mjs';
const dirOf = (c) => recordsDir(c.project, c.home);
const list = (d) => { try { return fs.readdirSync(d); } catch (e) { miss(e); return []; } };
const json = (f) => { try { return JSON.parse(readPlain(f, 4 << 20).toString('utf8')); } catch { return null; } };
const stat = (f) => { try { return fs.statSync(f); } catch { return null; } };
const agentName = (t) => t.replace(/[\u0000-\u001f<>]/g, '').slice(0, 130);
const isEnd = (j) => (j?.type === 'assistant' || j?.type === 'user' ? j.type === 'assistant' && j.message?.stop_reason === 'end_turn' : undefined);
export function cleanTitle(t) {
  return (typeof t === 'string' || typeof t === 'number' ? String(t) : '').split('\n')[0].slice(0, 2000).replace(/[([]?\b[A-Z]{1,10}-\d+\b[)\]]?|#\d+/g, '').replace(/\s+/g, ' ').replace(/^[\s:,.-]+|[\s:,.-]+$/g, '').slice(0, 100);
}
// how a record was cut off, if its last entry says so: by the person, or by an error
const cut = (j, blocks) => (j.type === 'assistant' && j.isApiErrorMessage === true ? 'error'
  : j.type === 'user' && blocks.length === 1 && String(blocks[0]?.text || '').startsWith('[Request interrupted by user') ? 'stopped' : '');
// the last user or assistant entry: only these facts leave this function
function tail(file, max = 64 << 10) {
  let fd;
  try {
    if (!fs.statSync(file).isFile()) { miss(); return null; } // opening a pipe would wait for ever
    fd = fs.openSync(file, 'r');
    const { size } = fs.fstatSync(fd), n = Math.min(size, max), buf = Buffer.alloc(n);
    fs.readSync(fd, buf, 0, n, size - n);
    const lines = buf.toString('utf8').split('\n');
    let last = null;
    for (let i = lines.length - 1; i >= 0; i--) {
      let j; try { j = JSON.parse(lines[i]); } catch { continue; }
      if (j?.type !== 'assistant' && j?.type !== 'user') continue;
      const blocks = Array.isArray(j.message?.content) ? j.message.content : [];
      if (!last) {
        const calls = j.type === 'assistant' ? blocks.filter((b) => b?.type === 'tool_use') : [];
        last = { ended: j.type === 'assistant' && j.message?.stop_reason === 'end_turn', asks: calls.find((b) => ASKS.includes(b.name))?.name || '', step: String(calls.at(-1)?.name || ''), stop: cut(j, blocks) };
      }
      return last;
    }
    return last || (n < size && max < 4 << 20 ? tail(file, 4 << 20) : null);
  } catch (e) { miss(e); return null; } finally { if (fd !== undefined) fs.closeSync(fd); }
}
// How many steps a rule or the person refused. A command that ran and ended with an error is not one.
// Claude Code marks a refusal with `toolDenialKind`; a record without the mark is judged by how the result begins.
const DENIED = ['permission-rule', 'user-rejected', 'automode-blocked'];
const DENIED_TEXT = /^(?:PreToolUse:\S+ hook (?:blocking )?error|The user doesn't want to proceed with this tool use|Permission to use [^\n]{0,400}has been denied)/;
const counted = new Map();
function refusals(file) {
  const s = stat(file); if (!s?.isFile()) return 0;
  const key = `${s.size}:${s.mtimeMs}`, was = counted.get(file);
  if (was?.key === key) return was.n;
  let n = 0;
  try {
    for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
      if (!line.includes('"tool_result"')) continue;
      let j; try { j = JSON.parse(line); } catch { continue; }
      if (j?.type !== 'user' || !Array.isArray(j.message?.content)) continue;
      for (const b of j.message.content) {
        if (b?.type !== 'tool_result' || b.is_error !== true) continue;
        const text = typeof b.content === 'string' ? b.content : Array.isArray(b.content) ? String(b.content[0]?.text || '') : '';
        if (j.toolDenialKind ? DENIED.includes(j.toolDenialKind) : DENIED_TEXT.test(text)) n++;
      }
    }
  } catch (e) { miss(e); return 0; }
  counted.set(file, { key, n });
  return n;
}
function alive(pid) { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } }
function sessions(c) {
  const sdir = sessionsDir(c.home);
  // a session's file is named for its process: one that cannot be read counts while that process runs
  const one = (f) => {
    try { return JSON.parse(readPlain(path.join(sdir, f), 4 << 20).toString('utf8')); }
    catch (e) { const pid = Number(f.slice(0, -5)); if (!(pid > 0) || alive(pid)) miss(e); return null; }
  };
  return list(sdir).filter((f) => f.endsWith('.json')).map(one)
    .filter((s) => s && s.cwd === c.project && Number.isInteger(s.pid) && s.pid > 0 && alive(s.pid));
}
// each open chat of this project by itself, the oldest first: with two or more, each is a lead of its own
function chatsOf(dir, live) {
  // two windows on one chat are two records of it: one chat, at work if either is, asking if either waits
  const each = new Map();
  for (const s of live) if (typeof s.sessionId === 'string' && /^[\w-]+$/.test(s.sessionId)) each.set(s.sessionId, [...(each.get(s.sessionId) || []), s]);
  return [...each.values()].map((all) => {
    all.sort((a, b) => (a.startedAt || 0) - (b.startedAt || 0));
    const has = (status) => all.some((s) => s.status === status);
    return { ...(all.find((s) => s.nameSource === 'user') || all[0]), sessionId: all[0].sessionId, startedAt: all[0].startedAt, window: `${all[0].pid}:${all[0].procStart || all[0].startedAt || 0}`,
      status: has('busy') ? 'busy' : has('idle') ? 'idle' : has('waiting') ? 'waiting' : all[0].status, waits: has('waiting') };
  }).sort((a, b) => (a.startedAt || 0) - (b.startedAt || 0) || (a.sessionId < b.sessionId ? -1 : 1)).map((s) => {
    const t = tail(path.join(dir, s.sessionId + '.jsonl'));
    return { id: s.sessionId, window: s.window, born: s.startedAt || 0,
      // only a name the person typed: one the tool made up says nothing to them
      name: s.nameSource === 'user' ? cleanTitle(s.name) : '',
      state: t?.stop || ['idle', 'waiting'].includes(s.status) ? 'idle' : s.status === 'busy' ? 'working' : 'unknown',
      step: s.status === 'busy' ? t?.step || '' : '', stop: t?.stop || '', asks: t?.asks || (s.waits ? 'waiting' : '') };
  });
}
function mainOf(c, dir, live) {
  const asks = [], asked = new Set(); // one question for a chat, however many records it has
  let step = '', stop = '', busy = false;
  for (const s of live) {
    const t = typeof s.sessionId === 'string' && /^[\w-]+$/.test(s.sessionId) ? tail(path.join(dir, s.sessionId + '.jsonl')) : null;
    // a turn that was cut off is over, whatever the session list still says
    if (t?.stop) stop = t.stop; else if (s.status === 'busy') busy = true;
    if (s.status === 'busy' && t?.step) step = t.step;
    const ask = t?.asks || (s.status === 'waiting' ? 'waiting' : '');
    if (ask && !asked.has(s.sessionId ?? s)) { asks.push(ask); asked.add(s.sessionId ?? s); }
  }
  // every session open on this project, each once, those at work first: a second one is shown beside the first
  const each = new Map();
  for (const s of live) if (typeof s.sessionId === 'string' && /^[\w-]+$/.test(s.sessionId)) each.set(s.sessionId, s.status === 'busy' && !tail(path.join(dir, s.sessionId + '.jsonl'))?.stop ? 'working' : 'idle');
  const open = [...each.values()].sort((a, b) => (b === 'working') - (a === 'working'));
  const chats = chatsOf(dir, live);
  if (busy) return { state: 'working', asks, step, open, chats };
  if (stop) return { state: 'idle', asks, stop, open, chats };
  if (live.length && live.every((s) => ['idle', 'waiting'].includes(s.status))) return { state: 'idle', asks, open, chats };
  const logs = list(dir).filter((f) => f.endsWith('.jsonl')).map((f) => path.join(dir, f)).map((f) => [stat(f)?.mtimeMs || 0, f]).sort((a, b) => b[0] - a[0]);
  const t = logs.length ? tail(logs[0][1]) : null;
  if (!t) return { state: 'unknown', asks };
  if (t.stop) return { state: 'idle', asks, stop: t.stop };
  return { state: t.ended ? 'idle' : c.now - logs[0][0] < FRESH ? 'working' : 'unknown', asks, step: t.step };
}
export const claudeCode = {
  id: 'claude-code', label: 'Claude Code',
  // records that are there and may not be looked at are not the same as none
  available: (c) => { try { fs.statSync(dirOf(c)); return true; } catch (e) { return e.code !== 'ENOENT' && e.code !== 'ENOTDIR'; } },
  changed: (c) => [dirOf(c), ...list(dirOf(c)).map((sess) => path.join(dirOf(c), sess, 'subagents'))].map((d) => stat(d)?.mtimeMs || 0).join(),
  // past jobs, for the limits: an agent's name, its times and whether it ended
  *past(c) {
    const dir = dirOf(c);
    for (const sess of list(dir)) {
      const sub = path.join(dir, sess, 'subagents');
      const seen = stamps(sub, c.now, c.folders);
      for (const f of list(sub)) {
        if (!f.endsWith('.meta.json')) continue;
        const rec = path.join(sub, f.slice(0, -10) + '.jsonl'), r = seen(rec);
        if (!r || c.now - r.mtimeMs > WINDOW) { yield; continue; }
        yield { file: rec, size: r.size, at: r.mtimeMs, isEnd, job: (t) => {
          const file = path.join(sub, f), meta = jsonAt(file, seen(file, r.mtimeMs), json), agent = typeof meta?.agentType === 'string' ? agentName(meta.agentType) : '';
          return agent ? { agent, pause: t.pause, spans: t.spans, ended: meta.finished === true || t.ended } : null;
        } };
      }
    }
  },
  read(c) {
    const dir = dirOf(c), runs = [], live = sessions(c), open = new Set(live.map((s) => s.sessionId)), seen = new Map();
    let unread = false; // a helper wrote just now and its note cannot be read: nobody can say who it is
    // a folder of records that is there and cannot be listed: nobody can say who is in it
    const look = (d) => { try { return fs.readdirSync(d); } catch (e) { if (e.code !== 'ENOENT' && e.code !== 'ENOTDIR') unread = true; return []; } };
    for (const sess of look(dir)) {
      const sub = path.join(dir, sess, 'subagents');
      const stamp = stamps(sub, c.now, c.folders);
      for (const f of look(sub)) {
        if (!f.endsWith('.meta.json')) continue;
        const file = path.join(sub, f), rec = path.join(sub, f.slice(0, -10) + '.jsonl'), r = stamp(rec);
        // while past jobs are still being read, their notes are left to that pass, which does not hold the office up
        if (c.reading && r && c.now - r.mtimeMs > DAY) continue;
        const m = stamp(file, r?.mtimeMs), meta = jsonAt(file, m, json);
        if (!meta && m && c.now - (r?.mtimeMs || m.mtimeMs) < RECENT) unread = true;
        if (!meta || typeof meta.agentType !== 'string') continue;
        const agent = agentName(meta.agentType);
        if (!agent) continue;
        const at = r?.mtimeMs || m?.mtimeMs || 0, born = m?.birthtimeMs || at, since = c.now - at;
        if (at > (seen.get(agent) || 0)) seen.set(agent, at);
        // records older than a day are settled from their times alone, so a long history is not reread
        if (since > DAY) continue;
        const t = tail(rec), ended = meta.finished === true || !!t?.ended;
        const stop = ended ? '' : t?.stop || '';
        let state = 'unknown';
        const lim = c.limitsOf ? c.limitsOf(agent) : STANDARD;
        if (ended) state = since < RECENT ? 'finished' : 'idle';
        else if (stop) state = 'idle';
        else if (t && open.has(sess)) state = since < lim.stuck ? 'working' : since < lim.give ? 'stuck' : 'unknown';
        else if (t && since < FRESH) state = 'working';
        const quietMin = !ended && !stop && since >= lim.quiet ? Math.round(since / 60000) : 0;
        runs.push({ id: f.slice(0, -10), agent, sess, state, title: cleanTitle(meta.description), at, born, ended, stop, refused: ended ? refusals(rec) : 0, quietMin, file: rec });
      }
    }
    return { main: mainOf(c, dir, live), runs, seen, unread };
  },
};
// helpers that last wrote between a day and `from` ago: the end of each record, read once while it stays as it is
const ends = new Map();
export function older(c) {
  const dir = dirOf(c), out = [];
  for (const sess of list(dir)) {
    const sub = path.join(dir, sess, 'subagents'), stamp = stamps(sub, c.now, c.folders);
    for (const f of list(sub)) {
      if (!f.endsWith('.meta.json')) continue;
      const file = path.join(sub, f), rec = path.join(sub, f.slice(0, -10) + '.jsonl'), r = stamp(rec);
      if (!r || c.now - r.mtimeMs <= DAY || r.mtimeMs < c.from) continue;
      const meta = jsonAt(file, stamp(file, r.mtimeMs), json), agent = typeof meta?.agentType === 'string' ? agentName(meta.agentType) : '';
      if (!agent) continue;
      const key = `${r.size}:${r.mtimeMs}`;
      let e = ends.get(rec);
      if (e?.key !== key) {
        const [got, read] = whole(() => { const t = tail(rec), ended = meta.finished === true || !!t?.ended; return { key, t, ended, refused: ended ? refusals(rec) : 0 }; });
        e = got; if (read) ends.set(rec, e);
      }
      const { t, ended, refused } = e;
      out.push({ id: f.slice(0, -10), agent, state: ended ? 'idle' : 'unknown', title: cleanTitle(meta.description), at: r.mtimeMs, born: r.birthtimeMs || r.mtimeMs, ended, stop: ended ? '' : t?.stop || '', refused, quietMin: 0, file: rec });
    }
  }
  return out;
}
