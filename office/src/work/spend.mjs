// What a tool's own records say was used: tokens, today and in the last 7 days, for Claude Code and Codex. Each record is
// read once and then only from where it ended, a little at a time, so that nothing waits for it. Taken from a line: its
// time, its id and its counts. A tool that records nothing of this is said to say nothing; no figure is worked out for it.
import fs from 'node:fs'; import path from 'node:path';
import { recordsDir, sessionRecord } from '../reads.mjs';
import { ownRecords } from '../readers/codex.mjs';
import { lastLines, nameOf } from '../readers/record.mjs';
import { weekFrom } from './helpers.mjs';

export const SILENT = 'This tool does not say';
const CHUNK = 256 << 10, LINE = 8 << 20, BUDGET = 12, GAP = 5; // bytes, ms; assumed
const list = (d) => { try { return fs.readdirSync(d, { withFileTypes: true }); } catch { return []; } };
const count = (v) => (Number.isInteger(v) && v > 0 ? v : 0);
// one line of Claude Code's record: a message is written several times as it grows, so the largest of an id counts
function claudeLine(text, f) {
  if (!text.includes('"usage"')) return;
  const o = JSON.parse(text), u = o.message?.usage, t = Date.parse(o.timestamp), id = String(o.message?.id || o.uuid || '');
  if (o.type !== 'assistant' || !u || !t || !id || o.message.model === '<synthetic>') return;
  const c = u.cache_creation || {}, n = count(u.input_tokens) + Math.max(count(u.cache_creation_input_tokens), count(c.ephemeral_1h_input_tokens)) + count(u.cache_read_input_tokens) + count(u.output_tokens);
  if (n > (f.rows.get(id)?.n || 0)) f.rows.set(id, { t, n });
}
// one of Codex's: a line that names its answer, or in older records the count that repeats when nothing new was used
function codexLine(text, f) {
  if (!text.includes('token')) return;
  const o = JSON.parse(text), p = o.payload, t = Date.parse(o.timestamp), sum = (u) => count(u.input_tokens) + count(u.output_tokens);
  if (!t || !p) return;
  if (o.type === 'token_usage_record' && p.usage) { if (!f.named) { f.named = true; f.rows.clear(); } f.rows.set('n:' + p.response_id, { t, n: sum(p.usage) }); }
  else if (p.type === 'token_count') {
    const was = p.rate_limits?.primary, total = JSON.stringify(p.info?.total_token_usage || null);
    if (Number.isFinite(was?.used_percent)) f.limit = { t, percent: was.used_percent, minutes: count(was.window_minutes) };
    if (!f.named && total !== 'null' && total !== f.total && p.info.last_token_usage) { f.total = total; f.rows.set(`${o.timestamp} ${total}`, { t, n: sum(p.info.last_token_usage) }); }
  }
}
// wait: read everything before answering
export function spendOf({ project, home, wait = false }) {
  const files = new Map(), codexFolders = new Map();
  let job = null, timer = null, version = 0, sums = null;
  function wanted(now, hidden) {
    const from = weekFrom(now), out = [], dir = recordsDir(project, home);
    const add = (file, tool) => { try { const s = fs.statSync(file); if (s.isFile() && s.mtimeMs >= from) out.push({ file, tool, size: s.size, ino: s.ino }); } catch {} };
    if (!hidden.includes('claude')) for (const e of list(dir)) {
      if (e.isFile() && e.name.endsWith('.jsonl')) add(path.join(dir, e.name), 'claude');
      else if (e.isDirectory()) for (const s of list(path.join(dir, e.name, 'subagents'))) if (s.name.endsWith('.jsonl')) add(path.join(dir, e.name, 'subagents', s.name), 'claude');
    }
    if (!hidden.includes('codex')) try { for (const r of ownRecords({ project, home, now, folders: codexFolders })) add(r.file, 'codex'); } catch {}
    return out;
  }
  function* pass(found) {
    for (const x of found) {
      let f = files.get(x.file);
      if (!f || f.at > x.size || f.ino !== x.ino) files.set(x.file, (f = { tool: x.tool, ino: x.ino, at: 0, rest: Buffer.alloc(0), rows: new Map() }));
      if (f.at >= x.size) continue;
      let fd;
      try {
        fd = fs.openSync(x.file, 'r');
        const buf = Buffer.alloc(CHUNK);
        for (let n; f.at < x.size && (n = fs.readSync(fd, buf, 0, CHUNK, f.at)) > 0;) {
          f.at += n;
          let part = buf.subarray(0, n);
          if (f.skip) { const nl = part.indexOf(10); if (nl < 0) { yield; continue; } part = part.subarray(nl + 1); f.skip = false; }
          const all = Buffer.concat([f.rest, part]), end = all.lastIndexOf(10);
          f.rest = Buffer.from(all.subarray(end + 1)); // a line not yet whole waits for its end
          // a line longer than any answer's is passed over: joining it again for every piece would hold the office up
          if (f.rest.length > LINE) { f.rest = Buffer.alloc(0); f.skip = true; }
          if (end >= 0) for (const l of all.toString('utf8', 0, end).split('\n')) try { (f.tool === 'claude' ? claudeLine : codexLine)(l, f); } catch { /* a broken line is passed over */ }
          version++;
          yield;
        }
      } catch {} finally { if (fd !== undefined) try { fs.closeSync(fd); } catch {} }
    }
  }
  const step = () => { const end = performance.now() + BUDGET; do { if (job.next().done) { job = null; return; } } while (wait || performance.now() < end); };
  const later = () => { timer = setTimeout(() => { timer = null; step(); if (job) later(); }, GAP); timer.unref?.(); };
  return {
    look(now = Date.now(), hidden = []) {
      const found = wanted(now, hidden);
      if (!job) { job = pass(found); step(); if (job) later(); }
      const from = weekFrom(now), midnight = new Date(now).setHours(0, 0, 0, 0), key = `${version}|${midnight}|${found.map((x) => x.file).join()}`;
      if (sums?.key !== key) {
        const by = { claude: { today: 0, week: 0, ids: new Map() }, codex: { today: 0, week: 0, ids: new Map() } };
        // a session taken up again can hold a copy of what an older record says, so an id counts once
        for (const x of found) { const f = files.get(x.file), b = by[x.tool]; if (!f) continue; for (const [id, r] of f.rows) if (r.n > (b.ids.get(id)?.n || 0)) b.ids.set(id, r); if (f.limit && !(b.limit?.t > f.limit.t)) b.limit = f.limit; }
        for (const b of Object.values(by)) for (const r of b.ids.values()) { if (r.t >= from) b.week += r.n; if (r.t >= midnight) b.today += r.n; }
        sums = { key, by };
      }
      const tools = [], reading = !!job, dir = recordsDir(project, home);
      for (const [id, tool] of [['claude', 'Claude Code'], ['codex', 'Codex']]) {
        if (!found.some((x) => x.tool === id)) continue;
        const b = sums.by[id], says = b.ids.size > 0;
        tools.push({ tool, says, today: says ? b.today : null, week: says ? b.week : null, limit: b.limit ? { percent: b.limit.percent, minutes: b.limit.minutes, t: b.limit.t } : null, file: id === 'claude' ? dir : path.dirname(found.find((x) => x.tool === id).file) });
      }
      for (const tool of recorded(project, from, now)) if (!tools.some((t) => t.tool === tool) && !(tool === 'Claude Code' && hidden.includes('claude')) && !(tool === 'Codex' && hidden.includes('codex'))) tools.push({ tool, says: false, today: null, week: null, limit: null, file: sessionRecord(project) });
      return { tools, reading };
    },
    stop() { clearTimeout(timer); timer = null; job = null; },
  };
}
// the tools whose actions stand in the session record, those of the last 7 days
function recorded(project, from, now) {
  const out = new Set();
  for (const text of lastLines(sessionRecord(project))) try { const e = JSON.parse(text); if (typeof e.tool === 'string' && e.t * 1000 >= from && e.t * 1000 <= now + 60e3) { const n = nameOf(e.tool); if (n) out.add(n); } } catch {}
  return [...out];
}
