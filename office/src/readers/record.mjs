// Reader for this project's own session record (.rulestop/state/session-record.jsonl), which the checks write after
// each action, in one form for every tool. Takes only: the time, the tool, the session, the tool's name of the action.
// What the action was made with (commands, paths) is in the file and is never passed on. Only the end is read.
// A waiting question: the checks write "asked" and the tool's name in .rulestop/log when they tell a tool to ask the
// person. No session is named there, so it goes to that tool's newest desk, until the tool does anything else.
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import { sessionRecord, rulesLog } from '../reads.mjs';

const FRESH = 120e3, GONE = 1800e3, ASKED = 600e3, TAIL = 256 << 10, LONG = 24, MOST = 12; // assumed
import { miss } from '../missed.mjs';
export const NAMES = { cursor: 'Cursor', antigravity: 'Antigravity', gemini: 'Gemini', grok: 'Grok', copilot: 'Copilot', openclaw: 'OpenClaw', hermes: 'Hermes' };
// these two have readers of their own: when one of them has something to read, the record's lines of that tool are left alone
const OWN = { 'claude-code': 'Claude Code', codex: 'Codex' };
// a name the office does not know is shown as written, cleaned and cut, so that a new connection needs no change here
const clean = (tool) => tool.replace(/[\p{C}<>#:&"'\\]/gu, '').trim().slice(0, LONG);
export const nameOf = (tool) => (Object.hasOwn(NAMES, tool) ? NAMES[tool] : Object.hasOwn(OWN, tool) ? OWN[tool] : clean(tool));

// the last lines of a plain file; anything else gives nothing
export function lastLines(file, max = TAIL) {
  let fd;
  try {
    if (fs.lstatSync(file, { throwIfNoEntry: false })?.isFile() === false) return []; // a missing one fails at the open
    fd = fs.openSync(file, 'r');
    const { size } = fs.fstatSync(fd), n = Math.min(size, max), buf = Buffer.alloc(n);
    fs.readSync(fd, buf, 0, n, size - n);
    return buf.toString('utf8').split('\n').slice(n < size ? 1 : 0);
  } catch (e) { miss(e); return []; } finally { if (fd !== undefined) fs.closeSync(fd); }
}
function entries(c) {
  const out = [];
  for (const text of lastLines(sessionRecord(c.project))) {
    let e; try { e = JSON.parse(text); } catch { continue; }
    if (!Number.isInteger(e?.t) || typeof e.tool !== 'string' || typeof e.session !== 'string') continue;
    const at = e.t * 1000;
    if (at > c.now + 60e3 || c.now - at > GONE) continue;
    out.push({ at, tool: e.tool, session: e.session, name: typeof e.name === 'string' ? e.name : '', failed: e.failed === true });
  }
  return out;
}
// tool -> when its newest question was asked, if nothing of that tool was checked since
function asked(c) {
  const out = new Map(), days = new Set([c.now - ASKED, c.now].map((ms) => { const d = new Date(ms), p = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; }));
  for (const day of days) {
    for (const text of lastLines(path.join(rulesLog(c.project), day + '.jsonl'))) {
      let e; try { e = JSON.parse(text); } catch { continue; }
      if (e?.group !== 'adapter' || typeof e.text !== 'string') continue;
      const [tool, kind] = e.text.split(' | '), at = Date.parse(e.time);
      // on a file Cursor is not asked: its adapter refuses there
      if (e.result === 'asked' && !(tool === 'cursor' && kind === 'file') && at <= c.now + 60e3 && c.now - at <= ASKED) out.set(tool, at);
      else out.delete(tool);
    }
  }
  return out;
}
function desks(c) {
  const by = new Map();
  const all = entries(c);
  // a session that another tool also wrote is that tool's: some run Claude Code's and Codex's hook files beside their own
  const theirs = new Set(all.filter((e) => !Object.hasOwn(OWN, e.tool)).map((e) => e.session));
  for (const e of all) {
    if (!nameOf(e.tool) || (Object.hasOwn(OWN, e.tool) && (theirs.has(e.session) || c.seenTools?.includes(OWN[e.tool])))) continue;
    const key = e.tool + '\n' + e.session;
    let d = by.get(key);
    if (!d) by.set(key, (d = { key, source: e.tool, born: e.at, at: 0, step: '', failed: 0 }));
    if (e.failed) d.failed++;
    if (e.at >= d.at) { d.at = e.at; d.step = e.name.slice(0, 40); }
  }
  for (const [tool, at] of asked(c)) {
    if (!nameOf(tool) || theirs.has(tool)) continue;
    let d = [...by.values()].filter((x) => x.source === tool).sort((a, b) => b.at - a.at)[0];
    // an action written after the question means it was answered
    if (d && d.at >= at) continue;
    if (!d && Object.hasOwn(OWN, tool) && c.seenTools?.includes(OWN[tool])) { by.set(tool, { key: tool, source: tool, born: at, at, step: '', failed: 0, asks: true }); continue; }
    if (!d) by.set(tool, (d = { key: tool, source: tool, born: at, step: '', failed: 0 }));
    Object.assign(d, { at, step: '', asks: true });
  }
  return [...by.values()].sort((a, b) => b.at - a.at).slice(0, MOST).map(({ key, source, born, at, step, failed, asks }) => ({
    id: crypto.createHash('sha1').update(key).digest('hex').slice(0, 12), agent: '@tool:' + clean(source), desk: nameOf(source), source, step, failed, asks: !!asks,
    state: asks ? 'idle' : c.now - at <= FRESH ? 'working' : 'unknown', title: '', at, born, ended: false, refused: 0, quietMin: 0, file: sessionRecord(c.project),
  }));
}
export const record = {
  id: 'record', label: 'record',
  available: (c) => desks(c).length > 0,
  read(c) {
    const runs = desks(c);
    return { main: { state: 'unknown' }, runs, seen: new Map(), tools: [...new Set(runs.map((r) => r.desk))] };
  },
};
