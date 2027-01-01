// Past jobs, for the limits. Read newest first, a few at a time, so that the office is shown at once. What was learned
// of a job that is over is kept in .office/past.json as times only, under a fingerprint of its record's path, so that the
// next start does not read it again. A changed record is read again.
import { whole } from './missed.mjs';
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
import { learn } from './limits.mjs';
import { READERS } from './readers/index.mjs';
import { officeDir, write, readPlain } from './store.mjs';

const BUDGET = 15, GAP = 5, AGAIN = 60e3, KEEP = 5000, DAY = 24 * 3600e3; // ms; assumed
const finite = Number.isFinite;
const fine = (e) => Array.isArray(e) && e.length === 5 && [e[0], e[1], e[2]].every(finite) && typeof e[3] === 'boolean'
  && Array.isArray(e[4]) && e[4].every((s) => Array.isArray(s) && s.length === 2 && s.every(finite));
function load(file) {
  try {
    const j = JSON.parse(readPlain(file, 32 << 20).toString('utf8'));
    return new Map(j.v === 1 ? Object.entries(j.jobs).filter(([, e]) => fine(e)) : []);
  } catch { return new Map(); } // none yet, or damaged: read the records
}
// wait: read everything before answering. Otherwise `look` answers with what is ready and reads on between requests.
export function pastOf({ project, home, wait = false, budget = BUDGET, readers = READERS }) {
  const file = path.join(project, '.office', 'past.json'), folders = new Map(); // what was last seen of each folder
  let lost = false, losing = false, kept = null, history = [], done = false, job = null, timer = null, started = 0, was = '', saved = 0, dirty = false;
  const of = (r, hidden) => !hidden.includes(r.id === 'codex' ? 'codex' : 'claude');
  function save() {
    if (!dirty) return;
    dirty = false; saved = Date.now();
    try { officeDir(project); write(file, JSON.stringify({ v: 1, jobs: Object.fromEntries(kept) })); } catch {} // the office works without it
  }
  function* pass(c, hidden) {
    losing = false;
    const found = [], got = [], seen = new Set();
    for (const r of readers) {
      if (!of(r, hidden)) continue;
      // a reader that fails says nothing
      try { if (r.past && r.available(c)) for (const x of r.past(c)) { if (x) found.push({ ...x, reader: r.id }); yield; } } catch {}
    }
    found.sort((a, b) => b.at - a.at);
    for (const x of found) {
      const key = createHash('sha1').update(x.file).digest('base64url');
      seen.add(key);
      let e = kept.get(key);
      if (!e || e[0] !== x.size || e[1] !== x.at) {
        const t = yield* learn(x.file, x.isEnd);
        e = t && [x.size, x.at, t.pause, t.ended, t.spans];
        // a job still under way is read again when it has changed, so only one that is over is worth keeping
        if (e && (t.ended || c.now - x.at > DAY)) { kept.set(key, e); dirty = true; }
      }
      try { const j = e && x.job({ pause: e[2], ended: e[3], spans: e[4] }); if (j) got.push({ ...j, reader: x.reader }); } catch {}
      if (dirty && Date.now() - saved > 5000) save();
      yield;
    }
    for (const key of kept.keys()) if (!seen.has(key) && kept.size > KEEP) { kept.delete(key); dirty = true; }
    history = got; done = true; lost = losing;
    save();
  }
  function step() {
    const end = performance.now() + budget;
    do { const [r, read] = whole(() => job.next()); losing ||= !read; if (r.done) { lost = losing; job = null; return; } } while (performance.now() < end);
  }
  function later() {
    timer = setTimeout(() => { timer = null; step(); if (job) later(); }, GAP);
    timer.unref?.();
  }
  return {
    look(hidden = [], now = Date.now()) {
      hidden = [hidden].flat().filter(Boolean);
      const c = { project, home, now, folders };
      if (!job) {
        kept ||= load(file);
        const sig = wait ? '' : `${hidden}|${readers.map((r) => { try { return of(r, hidden) && r.changed ? r.changed(c) : ''; } catch { return ''; } }).join('|')}`;
        if (wait || !done || sig !== was || now - started >= AGAIN || now < started) {
          was = sig; started = now; saved = Date.now(); job = pass(c, hidden);
          if (wait) while (job) step();
          else { step(); if (job) later(); } // a small history is ready in the first answer
        }
      }
      return { history: history.filter((j) => of({ id: j.reader }, hidden)), reading: !done, folders, unread: lost };
    },
    stop() { clearTimeout(timer); timer = null; job = null; },
  };
}
