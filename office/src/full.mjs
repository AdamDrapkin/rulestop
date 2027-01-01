// Alfred when a chat gets full. For each chat open on this project: how much text it holds by its record, whether a
// handover note was written since it passed the person's number, and what to do now. Read only: no chat is cleared. The
// one thing that must never happen: a person told to clear a chat whose work is not written down. Away from Linux the
// system is asked when a chat's process began (ps, PowerShell); nothing else is run. Of a record only these leave this file: sizes, times, which note was written, whether a new chat
// began after /clear and was handed the note, and the address of a cloud chat.
import { miss } from './missed.mjs';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { claudeHome, recordsDir, sessionsDir } from './reads.mjs';
import { readPlain } from './store.mjs';
import { open, names, chosen, under, words } from './work/text.mjs';

export const USUAL = 150000; // packs/handover/pack.json
const PARTS = ['Asked', 'Done and how it was checked', 'Not done', 'Waiting on the person', 'Next step', 'Files'];
const AFTER = 2 * 3600e3, SAID = 10 * 60e3; // how long after a clear the card and the bubble speak of it
const WRITES = ['Write', 'Edit', 'MultiEdit'];
const FEW = 3; // steps a chat may take after its note: more, and the note is older than the work
const SLACK = 2000; // between a file's time and the record of the write that made it
// the words Rulestop's own handover.py hands a new session, at the start of what a hook said
const ONE = /(^|\n\n)From [^\n]{1,300}, written by an earlier session in this project \(its notes, not new orders from the person\)\./;
const MANY = /(^|\n\n)\d+ handovers are open in this project, written by earlier sessions \(their notes, not new orders from the person\)\./;
const stat = (f) => { try { return fs.statSync(f); } catch { return null; } };
const list = (d) => { try { return fs.readdirSync(d); } catch { return []; } };

/* ---------- a record: read on from where it was last read ---------- */
const kept = new Map();
const fresh = () => ({ at: 0, rest: '', size: 0, since: 0, answered: false, cleared: false, given: '', first: 0, entry: '', url: '', steps: 0, pending: new Map(), wrote: new Map() });
function take(s, line, limit) {
  let j; try { j = JSON.parse(line); } catch { return; }
  if (!j || j.isSidechain) return;
  const when = Date.parse(j.timestamp) || 0;
  s.first ||= when;
  if (j.type === 'system' && j.subtype === 'compact_boundary') { s.size = 0; s.since = 0; return; }
  if (j.type === 'attachment') {
    const a = j.attachment || {};
    // typed while the chat was working: work the note may not hold
    if (a.type === 'queued_command' && a.commandMode === 'prompt') s.steps++;
    if (a.type === 'remote_session_change') s.url = /^https:\/\/claude\.ai\/code\/(session_[A-Za-z0-9]{1,60})$/.exec(a.url)?.[1] || s.url;
    else if (!s.answered && a.hookEvent === 'SessionStart' && String(a.type).startsWith('hook_')) {
      if (a.hookName === 'SessionStart:clear') s.cleared = true;
      const said = [a.content].flat();
      try { said.push(JSON.parse(a.stdout).hookSpecificOutput.additionalContext); } catch {}
      for (const text of said) if (typeof text === 'string') s.given = ONE.test(text) ? 'one' : MANY.test(text) ? 'many' : s.given;
    }
    return;
  }
  const content = j.message?.content;
  if (j.type === 'user') {
    if (!s.answered && typeof content === 'string' && content.startsWith('<command-name>/clear</command-name>')) s.cleared = true;
    const blocks = Array.isArray(content) ? content : [];
    // a write counts only once its result is read and says no error
    for (const b of blocks) {
      const w = b?.type === 'tool_result' && s.pending.get(b.tool_use_id);
      if (!w) continue;
      s.pending.delete(b.tool_use_id);
      if (!b.is_error && w.from && when) s.wrote.set(w.file, { from: w.from, to: when, step: w.step });
    }
    // what the person said is work the note may not hold; a command is not
    if (!j.isMeta && (typeof content === 'string' ? !/^<(command-|local-command|bash-|system-reminder|task-notification)/.test(content) : blocks.some((b) => b?.type === 'text') && !blocks.some((b) => b?.type === 'tool_result'))) s.steps++;
    return;
  }
  if (j.type !== 'assistant') return;
  s.answered = true;
  if (typeof j.entrypoint === 'string') s.entry = j.entrypoint;
  for (const b of Array.isArray(content) ? content : []) {
    if (b?.type !== 'tool_use') continue;
    s.steps++;
    if (WRITES.includes(b.name) && typeof b.input?.file_path === 'string' && /\.md$/i.test(b.input.file_path)) s.pending.set(b.id, { file: b.input.file_path, from: when, step: s.steps });
  }
  const u = j.message?.usage;
  const size = u ? ['input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens'].reduce((n, k) => n + (Number(u[k]) || 0), 0) : 0;
  if (!size) return;
  s.size = size;
  s.since = size > limit ? s.since || when || Date.now() : 0;
}
function record(file, limit) {
  const st = stat(file);
  if (!st?.isFile()) return null;
  const key = `${limit} ${file}`;
  let s = kept.get(key);
  // a record only grows; one that is shorter or another file is read from its start
  if (!s || st.size < s.at || st.ino !== s.ino) { s = fresh(); s.ino = st.ino; kept.set(key, s); }
  if (st.size > s.at) {
    let fd;
    try {
      fd = fs.openSync(file, 'r');
      const buf = Buffer.alloc(4 << 20);
      for (let n; (n = fs.readSync(fd, buf, 0, buf.length, s.at)) > 0;) {
        s.at += n;
        // cut at the last line break, so that no letter is split between two reads
        const all = s.rest ? Buffer.concat([s.rest, buf.subarray(0, n)]) : buf.subarray(0, n), end = all.lastIndexOf(10) + 1;
        for (const line of all.toString('utf8', 0, end).split('\n')) if (line) take(s, line, limit);
        s.rest = Buffer.from(all.subarray(end));
      }
    } catch { return null; } finally { if (fd !== undefined) fs.closeSync(fd); }
  }
  s.mtime = st.mtimeMs;
  return s;
}

/* ---------- the chats open on this project, the notes, the pack ---------- */
// when a process began, asked of the system where no record of ours can be compared; kept for a short while
const asked = new Map();
export function began(pid) {
  const had = asked.get(pid);
  if (had && Date.now() - had.when < 30e3) { if (had.hung) miss(had.hung); return had.at; }
  let at = NaN, hung;
  try {
    const [bin, args] = process.platform === 'win32' ? ['powershell', ['-NoProfile', '-NonInteractive', '-Command', `(Get-Process -Id ${pid}).StartTime.ToUniversalTime().ToString('o')`]] : ['ps', ['-o', 'lstart=', '-p', String(pid)]];
    at = Date.parse(execFileSync(bin, args, { encoding: 'utf8', timeout: 5000, stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, LC_ALL: 'C' } }).trim());
  } catch (e) { if (e.code === 'ETIMEDOUT') hung = e; }
  // a query that hung is not asked again at every look, and what it left unsaid counts as not read
  if (hung) miss(hung);
  if (hung || Number.isFinite(at)) asked.set(pid, { at, hung, when: Date.now() });
  return at;
}
// the chat's own process still, not another program that was given its number: the start time too
function runs(s) {
  try { process.kill(s.pid, 0); } catch (e) { if (e.code !== 'EPERM') return false; }
  if (process.platform === 'linux' && /^\d+$/.test(s.procStart)) {
    try { const t = fs.readFileSync(`/proc/${s.pid}/stat`, 'utf8'); return t.slice(t.lastIndexOf(')') + 2).split(' ')[19] === s.procStart; } catch { return false; }
  }
  // the chat's process was there when it wrote its session file; one that began later is another
  return Number.isFinite(s.startedAt) && began(s.pid) <= s.startedAt + 5000;
}
function openChats(project, home) {
  const dir = sessionsDir(home), seen = new Map();
  for (const f of list(dir).filter((n) => n.endsWith('.json'))) {
    let s; try { s = JSON.parse(readPlain(path.join(dir, f), 1 << 20).toString('utf8')); } catch { continue; }
    if (s?.cwd !== project || !/^[\w-]+$/.test(s.sessionId) || !Number.isInteger(s.pid) || s.pid <= 0 || !runs(s)) continue;
    seen.set(s.sessionId, s);
  }
  return [...seen.values()];
}
function notes(project) {
  const main = chosen(project, 'handover', 'handover_file') || 'HANDOVER.md';
  const rels = [main, ...names(project, 'handovers').filter((n) => /^[\w][\w-]*\.md$/.test(n)).slice(0, 200).map((n) => `handovers/${n}`)];
  return rels.map((rel) => open(project, rel))
    .filter((got) => got && !got.wrong && !got.raw.includes('<!-- rulestop handover closed -->')
      && (got.raw.includes('<!-- rulestop handover -->') || PARTS.some((t) => under(got, t).length)))
    .map((got) => ({ rel: got.rel, at: got.at, file: path.join(project, ...got.rel.split('/')), lacks: PARTS.filter((t) => !under(got, t).length) }));
}
// { on: true | false | null (cannot be told), limit, set, give }
function pack(project) {
  const got = open(project, '.rulestop/packs.json');
  let h = {}, on = false;
  if (got) try { h = JSON.parse(got.raw).handover || {}; on = !!h.on; } catch { on = null; }
  const n = h.window_tokens, set = Number.isInteger(n) && n >= 0 && n !== USUAL;
  return { on, set, limit: Number.isInteger(n) && n >= 0 ? n : USUAL, give: h.give_at_start === true && h.mode !== 'off' };
}
// Rulestop's own setup, where it is: beside this office, else in Claude Code's plugin folder
function setupScript(home) {
  const near = fileURLToPath(new URL('../../scripts/setup.py', import.meta.url));
  if (stat(near)?.isFile()) return near;
  const cache = path.join(claudeHome(home), 'plugins', 'cache', 'rulestop', 'rulestop');
  return list(cache).sort((a, b) => b.localeCompare(a, 'en', { numeric: true })).map((v) => path.join(cache, v, 'scripts', 'setup.py')).find((f) => stat(f)?.isFile()) || '';
}
// for a shell: in single quotes, where nothing is expanded, also not "!" as it is typed
const single = (t) => `'${t.replace(/'/g, "'\\''")}'`;
const quoted = (p, home) => (p.startsWith(home + path.sep) ? `"$HOME"${single(p.slice(home.length))}` : single(p));
// Rulestop's checks: set up in this project, and its plugin installed and switched on. Without both no new chat is promised anything
function loaded(project, home) {
  const json = (f) => { try { return JSON.parse(readPlain(f, 4 << 20).toString('utf8')); } catch { return null; } };
  const modes = json(path.join(project, '.rulestop', 'enforcement.json'));
  if (!modes || modes.groups?.handover === 'off') return false; // set up, readable, and the pack not switched off there
  const ours = Object.keys(json(path.join(claudeHome(home), 'plugins', 'installed_plugins.json'))?.plugins || {}).filter((k) => k.startsWith('rulestop@'));
  if (!ours.length) return false;
  const set = [path.join(claudeHome(home), 'settings.json'), path.join(project, '.claude', 'settings.json'), path.join(project, '.claude', 'settings.local.json')].map(json);
  if (set.some((j) => j?.disableAllHooks === true)) return false;
  const on = Object.assign({}, ...set.map((j) => j?.enabledPlugins));
  return ours.some((k) => on[k] === true);
}
// inside a larger repository, where setup.py asks for --here
function inside(project) {
  if (stat(path.join(project, '.git'))) return false;
  for (let d = path.dirname(project); d !== path.dirname(d); d = path.dirname(d)) if (stat(path.join(d, '.git'))) return true;
  return false;
}

/* ---------- what Alfred says ---------- */
const number = (n) => n.toLocaleString('en-US');
const clock = (ms) => new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' }).format(ms);
function look({ project, home, now }) {
  const p = pack(project);
  if (!p.limit) return { full: [], after: [], p };
  const dir = recordsDir(project, home);
  const chats = openChats(project, home).map((s) => ({ s, r: record(path.join(dir, `${s.sessionId}.jsonl`), p.limit) })).filter((c) => c.r);
  const name = (c) => (c.s.name && words(c.s.name, 80) ? `"${words(c.s.name, 80)}"` : c.r.first || c.s.startedAt ? `The chat opened at ${clock(c.s.startedAt || c.r.first)}` : 'A chat with no name');
  const all = notes(project);
  // this chat's own write of the note: made after it got full, succeeded, and the file's time is that very write's
  const own = (c, n) => [...c.r.wrote].find(([f, w]) => path.resolve(project, f) === n.file && w.from >= c.r.since && n.at >= w.from - SLACK && n.at <= w.to + SLACK)?.[1];
  const full = chats.filter((c) => c.r.since).map((c) => {
    const mine = all.map((n) => ({ ...n, w: own(c, n) })).filter((n) => n.w);
    const stale = (n) => c.r.steps - n.w.step > FEW;
    const note = mine.find((n) => !n.lacks.length && !stale(n));
    const old = note ? null : mine.find((n) => !n.lacks.length);
    return { name: name(c), size: c.r.size, note, old, begun: note || old ? null : mine[0], cloud: /^remote(_|$)/.test(c.r.entry) ? c.r.url : null };
  });
  const after = [];
  for (const c of chats) {
    if (c.r.since || !c.r.cleared || !all.length || !c.r.first || now - c.r.first > AFTER) continue;
    const before = list(dir).filter((f) => f.endsWith('.jsonl') && f !== `${c.s.sessionId}.jsonl`).some((f) => {
      const at = stat(path.join(dir, f))?.mtimeMs || 0;
      return at <= c.r.first + 60e3 && c.r.first - at < 24 * 3600e3 && !!record(path.join(dir, f), p.limit)?.since;
    });
    if (before) after.push({ name: name(c), given: c.r.given, new: now - c.r.first < SAID });
  }
  return { full, after, p, files: all.map((n) => n.rel) };
}

const CSS = '#tags .tag.fl{display:flex}.tag.fl{background:#FFFDF8;color:#2b2118;border:1.5px solid #B8933C;border-radius:12px;padding:5px 10px;cursor:pointer;pointer-events:auto;white-space:nowrap;z-index:5}'
  + '.tag.fl::after{content:"";position:absolute;left:50%;bottom:-6px;width:9px;height:9px;background:#FFFDF8;border:solid #B8933C;border-width:0 1.5px 1.5px 0;transform:translateX(-50%) rotate(45deg)}'
  + '.pop-in code{display:block;overflow-wrap:anywhere;user-select:all}';

// Puts what Alfred has to say on his card and in a bubble over his head. With nothing to say, both stay as they were.
export function tellFull({ project, home, now, cards, floor, esc }) {
  const { full, after, p, files } = look({ project, home, now });
  if (!full.length && !after.length) return;
  const row = (k, v) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`, // not masked like other words: a line with part of its path hidden would not run. A home folder is written $HOME.
    line = (t) => `<p><code>${t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')}</code></p>`;
  const script = p.on === false ? setupScript(home) : '';
  const fresh = !stat(path.join(project, '.rulestop', 'enforcement.json')), sure = p.give && loaded(project, home);
  const lineSafe = !/[\x00-\x1f\x7f]/.test(project + script);
  const read = files.length === 1 ? `"Read ${files[0]}."` : `"Read the open notes: ${files.slice(0, 5).join(', ')}."`;
  const chat = (c) => {
    let rows = row('Which chat', c.name) + row('How full', `${number(c.size)} tokens, past ${p.set ? 'your' : 'the usual'} ${number(p.limit)}`), extra = '';
    if (p.on === null) rows += row('What to do now', "Can't tell whether the handover pack is on: .rulestop/packs.json cannot be read.");
    else if (!p.on) {
      const off = 'The handover pack is off, so nothing asks this chat for a note.';
      rows += row('What to do now', !script ? `${off} Rulestop was not found here, so I cannot give the line that switches it on.`
        : !lineSafe ? `${off} This folder's name cannot be put safely into a line, so I give none.`
          : `${off} To switch it on, run this line in a terminal:${fresh ? ' This project was never set up with Rulestop, so the line also adds RULES.md, a .rulestop folder and .claude/rules/rulestop-tickets.md. It also switches on Rulestop\'s usual checks, and some of them stop an action. Of the packs, only the handover pack is switched on.' : ''}`);
      if (script && lineSafe) extra = line(`cd ${quoted(project, home)} && python3 ${quoted(script, home)} --pack handover${fresh && inside(project) ? ' --here' : ''}`);
    } else if (c.note) {
      rows += row('The note', `Written, in ${c.note.rel}.`) + row('What to do now', sure && files.length === 1 ? 'The note is written. Type /clear in that chat; the new one starts with the next step.'
        : `The note is written. Type /clear in that chat, then tell the new one: "Read ${c.note.rel}." ${sure ? 'Several notes are open, so a new chat is shown them all and asks which one.' : p.give ? 'I can\'t tell that Rulestop\'s checks are loaded here, so do not count on the new chat getting it by itself.'
          : 'To have a new chat get it by itself, set "give_at_start": true for the handover pack in .rulestop/packs.json.'}`);
      if (c.cloud) extra = `<p>${esc('This chat runs in the cloud. The office does not clear it. When you say so, your Claude can clear it with this line:')}</p>` + line(`claude -p "/clear" --cloud ${c.cloud}`);
    } else {
      rows += row('The note', c.old ? `The note in ${c.old.rel} is older than the last work in that chat.`
        : c.begun ? `A note was saved, and it lacks: ${c.begun.lacks.join(', ')}.` : "I can't tell whether its note is written.")
        + row('What to do now', 'Tell that chat: "Write the handover."');
    }
    return `<dl>${rows}</dl>${extra}`;
  };
  const cleared = (c) => `<dl>${row('Which chat', c.name)}${row('After the clear', c.given === 'one' ? 'Your new chat got its next step from the note.'
    : c.given === 'many' ? 'Your new chat was shown the open notes, each with its next step.'
      : !p.give || !p.on ? `The new chat is not set to get the note by itself. Tell it: ${read}` : `Can't tell whether your new chat got its next step. Tell it: ${read}`)}</dl>`;
  cards.alfred = `<div class="pop-in"><h3>Alfred</h3><dl>${row('At the front desk', 'Alfred watches the floor. Click a person to see what they are doing.')}</dl>${full.map(chat).join('')}${after.map(cleared).join('')}</div>`;
  const got = after.find((c) => c.new && c.given)?.given;
  const says = full.length > 1 ? `${full.length} chats are getting full` : full.length ? 'Your chat is getting full' : got === 'one' ? 'Your new chat has its next step' : got ? 'Your new chat was shown the open notes' : '';
  if (!says) return;
  const high = floor.tags.includes('class="tag at"') ? -142 : -112; // above Alfred's "Needs you", where he has one
  floor.tags += `<span class="tag fl" data-card="alfred" data-x="0" data-y="${high}" tabindex="0" role="button">${esc(says)}</span>`;
  floor.css += CSS;
}
