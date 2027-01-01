// Reader for Codex's session records (the .jsonl files under its sessions folder). See README for what it takes from them.
// Takes only: the folder, session id and kind from a file's first line; from its end, the kinds of the last turn events,
// whether a written answer or an error is there, tool names and call ids; and file times. No message text leaves this file.
import fs from 'node:fs'; import path from 'node:path';
import { stamps } from '../stamps.mjs';
import { codexSessions } from '../reads.mjs';
const FRESH = 120e3, RECENT = 600e3, ASKED = 3600e3, DAY = 24 * 3600e3, MONTH = 30 * DAY, HEAD = 4 << 20; // assumed
const QUESTION = 'request_user_input';
// Codex's tool names, said in the names the page already has words for
const STEPS = { exec_command: 'Bash', shell_command: 'Bash', shell: 'Bash', apply_patch: 'Edit', spawn_agent: 'Agent', web_search: 'WebSearch' };
const root = (c) => codexSessions(c.home);
import { miss, whole } from '../missed.mjs';
const list = (d) => { try { return fs.readdirSync(d, { withFileTypes: true }); } catch (e) { miss(e); return []; } };
export const word = (s) => String(s ?? '').replace(/[\u0000-\u001f<>#:]/g, '').slice(0, 60);

function files(dir, depth = 0) {
  return list(dir).flatMap((e) => (e.isDirectory() ? (depth < 3 ? files(path.join(dir, e.name), depth + 1) : [])
    : e.isFile() && e.name.startsWith('rollout-') && e.name.endsWith('.jsonl') ? [path.join(dir, e.name)] : []));
}
// the first line says whose the file is; it never changes, so it is read once
const heads = new Map();
function head(file) {
  if (heads.has(file)) return heads.get(file);
  let fd, got = null;
  try {
    fd = fs.openSync(file, 'r');
    const parts = [], buf = Buffer.alloc(64 << 10);
    for (let at = 0; at < HEAD;) {
      const n = fs.readSync(fd, buf, 0, buf.length, at); if (!n) return null; // no whole line yet
      const end = buf.subarray(0, n).indexOf(10);
      parts.push(Buffer.from(buf.subarray(0, end < 0 ? n : end)));
      if (end >= 0) {
        const j = JSON.parse(Buffer.concat(parts).toString('utf8')), m = j?.payload;
        if (j?.type === 'session_meta' && typeof m?.cwd === 'string' && typeof m.id === 'string') {
          const sub = m.source?.subagent?.thread_spawn;
          // a session someone started has a source that is a word; helpers and Codex's own jobs have an object
          got = { id: m.id, cwd: m.cwd, kind: sub ? 'helper' : typeof m.source === 'object' || (m.thread_source && m.thread_source !== 'user') ? 'other' : 'main', role: word(sub?.agent_role) };
        }
        break;
      }
      at += n;
    }
  } catch (e) { miss(e); return null; /* a file that cannot be read says nothing, and nothing of it is kept */ } finally { if (fd !== undefined) fs.closeSync(fd); }
  heads.set(file, got);
  return got;
}
// the end of a file: the last turn event, and after it the newest tool and any question not yet answered
function tail(file, max = 64 << 10) {
  let fd;
  try {
    fd = fs.openSync(file, 'r');
    const { size } = fs.fstatSync(fd), n = Math.min(size, max), buf = Buffer.alloc(n);
    fs.readSync(fd, buf, 0, n, size - n);
    const lines = buf.toString('utf8').split('\n'), answered = new Set();
    let step = '', asked = false;
    for (let i = lines.length - 1; i >= 0; i--) {
      let j; try { j = JSON.parse(lines[i]); } catch { continue; }
      const p = j?.payload;
      if (j?.type === 'response_item') {
        if (p?.type === 'function_call_output') answered.add(p.call_id);
        else if (p?.type === 'function_call' || p?.type === 'custom_tool_call') {
          step ||= String(p.name || '');
          if (p.name === QUESTION && !answered.has(p.call_id)) asked = true;
        }
      } else if (j?.type === 'event_msg') {
        if (['task_started', 'turn_started'].includes(p?.type)) return { turn: 'open', step, asked };
        if (p?.type === 'turn_aborted') return { turn: 'stopped' };
        if (['task_complete', 'turn_complete'].includes(p?.type)) return { turn: !p.error && typeof p.last_agent_message === 'string' && p.last_agent_message ? 'answered' : 'ended' };
      }
    }
    // a long turn: its start lies further back
    if (n < size && max < HEAD) return tail(file, HEAD);
    return { turn: 'open', step, asked };
  } catch (e) { miss(e); return null; } finally { if (fd !== undefined) fs.closeSync(fd); }
}
// a breath after each file, since a first look reads the head of every one
function* scan(c, within = MONTH) {
  const newest = new Map(); // one file per session id, the last written
  const folders = new Map();
  for (const file of files(root(c))) {
    yield;
    const dir = path.dirname(file);
    if (!folders.has(dir)) folders.set(dir, stamps(dir, c.now, c.folders));
    const s = folders.get(dir)(file);
    if (!s) continue;
    if (c.now - s.mtimeMs > within) continue;
    const h = head(file);
    if (!h || h.cwd !== c.project || h.kind === 'other') continue;
    if (!(newest.get(h.id)?.at > s.mtimeMs)) newest.set(h.id, { ...h, file, size: s.size, at: s.mtimeMs, born: s.birthtimeMs || s.mtimeMs });
  }
  return [...newest.values()];
}
function records(c) {
  const g = scan(c, c.reading ? DAY : MONTH); // while past jobs are still being read, only today's are opened here
  let r; do r = g.next(); while (!r.done);
  return r.value;
}
const isEnd = (j) => {
  const k = j?.type === 'event_msg' ? j.payload?.type : '';
  return ['task_complete', 'turn_complete'].includes(k) ? true : ['task_started', 'turn_started', 'turn_aborted'].includes(k) ? false : undefined;
};
export const codex = {
  id: 'codex', label: 'Codex',
  available: (c) => records(c).length > 0,
  changed: (c) => { const d = new Date(c.now); return [root(c), path.join(root(c), String(d.getFullYear()), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0'))].map((f) => stat(f)?.mtimeMs || 0).join(); },
  *past(c) {
    for (const r of yield* scan(c)) {
      if (r.kind !== 'helper') continue;
      const agent = r.role ? `codex ${r.role}` : 'codex helper';
      yield { file: r.file, size: r.size, at: r.at, isEnd, job: (t) => ({ agent, pause: t.pause, spans: t.spans, ended: t.ended }) };
    }
  },
  read(c) {
    const runs = [], seen = new Map(), asks = [];
    let working = false, step = '', last = null;
    for (const r of records(c)) {
      const since = c.now - r.at, agent = r.role ? `codex ${r.role}` : 'codex helper';
      if (r.kind === 'helper' && r.at > (seen.get(agent) || 0)) seen.set(agent, r.at);
      if (since > DAY) continue;
      const t = tail(r.file);
      // Codex keeps no list of open sessions, so a turn with no end that has stopped writing cannot be told from a closed one
      const busy = t?.turn === 'open' && since < FRESH;
      if (r.kind === 'main') {
        if (t?.asked && since < ASKED) asks.push('codex-question');
        if (busy) { working = true; step ||= STEPS[t.step] || ''; }
        if (!(last?.at > r.at)) last = { at: r.at, turn: t?.turn };
        continue;
      }
      const ended = t?.turn === 'answered';
      const state = ended ? (since < RECENT ? 'finished' : 'idle') : busy ? 'working' : t?.turn === 'stopped' ? 'idle' : 'unknown';
      runs.push({ id: r.id, agent, state, title: '', at: r.at, born: r.born, ended, refused: 0, quietMin: 0, file: r.file });
    }
    const over = last?.turn && last.turn !== 'open';
    return { main: { state: working ? 'working' : over ? 'idle' : 'unknown', asks, step }, runs, seen };
  },
};
// helpers that last wrote between a day and `from` ago
const ends = new Map();
export function older(c) {
  return records(c).filter((r) => r.kind === 'helper' && c.now - r.at > DAY && r.at >= c.from).map((r) => {
    const key = `${r.size}:${r.at}`;
    let e = ends.get(r.file);
    if (e?.key !== key) { const [t, read] = whole(() => tail(r.file)); e = { key, t }; if (read) ends.set(r.file, e); }
    const { turn } = e.t || {}, ended = turn === 'answered';
    return { id: r.id, agent: r.role ? `codex ${r.role}` : 'codex helper', state: ended ? 'idle' : 'unknown', title: '', at: r.at, born: r.born, ended, stop: turn === 'stopped' ? 'stopped' : '', refused: 0, quietMin: 0, file: r.file };
  });
}
// this project's own records, for whoever counts what they hold
export const ownRecords = (c) => records(c);
