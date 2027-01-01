// The line each team keeps in STATE at the root of its branch, on this machine or as last fetched. Git is only asked to
// list and to read: nothing is fetched or changed, and what a file says is kept as plain words, never followed.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path';
import { miss } from '../missed.mjs';
import { dayIn } from './text.mjs';
import { mask } from '../mask.mjs';

const REFS = 100, BYTES = 1000, WAIT = 3000, AHEAD = 60000, DAY = 86400000, KEEP = 100, SLOW = 60000;
const LINE = /^(WORKING|TESTING|BLOCKED|READY TO CLEAR|NO JOB) \| ?([^|]*?) ?\| ([^|]+?) \| ?(.*)$/;
const ISO = /^\d{4}-\d\d-\d\dT([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?(Z|[+-]([01]\d|2[0-3]):?[0-5]\d)$/, CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;
const kept = new Map();

function git(project, args, input) {
  // nothing the repository's settings name may run: no file watcher, and no fetch of a missing object by any protocol
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')));
  Object.assign(env, { GIT_ALLOW_PROTOCOL: '', GIT_NO_LAZY_FETCH: '1', GIT_NO_REPLACE_OBJECTS: '1', GIT_OPTIONAL_LOCKS: '0' });
  return execFileSync('git', ['-C', project, '-c', 'core.fsmonitor=false', ...args], { input, env, timeout: 5000, killSignal: 'SIGKILL', maxBuffer: 1 << 22, stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true });
}
// puts the first line of each commit's STATE into `texts`, '' when there is none to use; sizes are asked before anything is read
function read(project, ids, texts) {
  if (!ids.length) return;
  const sizes = git(project, ['cat-file', '--batch-check'], ids.map((id) => `${id}:STATE\n`).join('')).toString().split('\n');
  const want = [];
  ids.forEach((id, i) => {
    const [blob, type, size] = sizes[i].split(' ');
    if (type === 'blob' && Number(size) <= BYTES) want.push([id, blob]); else texts.set(id, '');
  });
  if (!want.length) return;
  const all = git(project, ['cat-file', '--batch'], want.map(([, blob]) => `${blob}\n`).join(''));
  let at = 0;
  for (const [id] of want) {
    const start = all.indexOf(10, at) + 1, end = start + Number(all.toString('utf8', at, start - 1).split(' ')[2]);
    texts.set(id, all.toString('utf8', start, end).split('\n')[0].replace(/^\uFEFF/, '').trimEnd());
    at = end + 1;
  }
}
function hasGit(dir) {
  for (let d = path.resolve(dir); ; d = path.dirname(d)) {
    try { fs.lstatSync(path.join(d, '.git')); return true; } catch (e) { if (e.code !== 'ENOENT' && e.code !== 'ENOTDIR') return true; }
    if (d === path.dirname(d)) return false;
  }
}
function look(project, now) {
  const was = kept.get(project);
  if (was && now >= was.at && now - was.at < (was.slow ? SLOW : WAIT)) { if (was.failed) miss(); return was.refs; }
  let refs = [], texts = new Map(), slow = false, failed = false;
  try {
    const list = git(project, ['for-each-ref', '--sort=-committerdate', `--count=${REFS + 20}`, '--format=%(objectname)%09%(refname)%09%(symref)', 'refs/heads', 'refs/remotes']).toString();
    const found = list.split('\n').map((l) => l.split('\t')).filter(([id, ref, sym]) => id && ref && !sym).slice(0, REFS);
    for (const [id] of found) if (was?.texts.has(id)) texts.set(id, was.texts.get(id));
    read(project, [...new Set(found.map(([id]) => id))].filter((id) => !texts.has(id)), texts);
    // the remote's name is taken to have no slash in it
    refs = found.map(([id, ref]) => ({ branch: ref.replace(/^refs\/(heads\/|remotes\/[^/]+\/)/, ''), text: texts.get(id) }));
  } catch (e) {
    // the server waits while git runs, so a git that had to be stopped is left alone for a while
    refs = []; texts = new Map(); slow = e?.code === 'ETIMEDOUT';
    // where there is no .git there is nothing to read; where there is one, what it holds was not read
    failed = hasGit(project);
    if (failed) miss();
  }
  if (kept.size >= KEEP) kept.clear();
  // nothing is kept of a failed read, but that one had to be stopped, and that is still counted while git is left alone
  if (failed && !slow) kept.delete(project);
  else kept.set(project, { at: now, refs, texts, slow, failed });
  return refs;
}
function when(v, now) {
  if (CLOCK.test(v)) { const t = Date.parse(`${new Date(now).toISOString().slice(0, 10)}T${v}Z`); return t > now + AHEAD ? t - DAY : t; }
  const t = ISO.test(v) && dayIn(v.slice(0, 10)) ? Date.parse(v) : NaN;
  return t > now + AHEAD ? NaN : t;
}
// masked before it is cut: half a key is no longer known as one
const short = (v, most) => [...mask(v.replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu, ''))].slice(0, most).join('').trim();

export function states({ project, now = Date.now() }) {
  const lines = new Map();
  for (const { branch, text } of look(project, now)) {
    const m = text.match(LINE), at = m ? when(m[3], now) : NaN;
    if (!Number.isFinite(at) || lines.get(branch)?.at >= at) continue;
    lines.set(branch, { branch: short(branch, 60), word: m[1], job: short(m[2], 40), at, note: short(m[4], 80) });
  }
  return { lines: [...lines.values()], wrong: [] };
}
