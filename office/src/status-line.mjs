// Copied into the person's own folder by bin/week.mjs, and run by Claude Code as their status line. It writes the two
// limit figures, each with its time, beside itself, and prints nothing. A figure that was not given is not written.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';

const out = path.join(path.dirname(fileURLToPath(import.meta.url)), 'week.json');
const sound = (w, now) => Number.isFinite(w?.used_percentage) && w.used_percentage >= 0 && w.used_percentage <= 100 && Number.isFinite(w.resets_at) && w.resets_at * 1000 < now + 8 * 864e5;
try {
  const input = JSON.parse(fs.readFileSync(0)), given = input.rate_limits, next = {}, now = Date.now();
  let had = {};
  try { had = JSON.parse(fs.readFileSync(out)); } catch {}
  // what each session said last: the same words again are no news, and only new words from a session heard before are
  // known to be newer than a higher figure (another account was signed in, or the limit was reset early)
  const id = typeof input.session_id === 'string' ? input.session_id.slice(0, 64) : '';
  const seen = new Map(Array.isArray(had?.seen) ? had.seen : []), last = seen.get(id), said = { ...last };
  let changed = false;
  for (const key of ['seven_day', 'five_hour']) {
    const g = given?.[key], old = sound(had?.[key], now) && had[key].at <= now ? had[key] : null;
    if (old) next[key] = old;
    if (!sound(g, now)) continue;
    const words = `${g.used_percentage} ${g.resets_at}`, again = id && said[key] === words;
    if (again) continue;
    if (id) { said[key] = words; changed = true; }
    if (old && g.used_percentage === old.used_percentage && g.resets_at === old.resets_at) continue;
    // a session not heard before may be an old one: within one window the use only grows, so lower is older
    const older = old && !last?.[key] && (g.resets_at < old.resets_at || g.resets_at === old.resets_at && g.used_percentage < old.used_percentage);
    if (older) continue;
    next[key] = { used_percentage: g.used_percentage, resets_at: g.resets_at, at: now };
    changed = true;
  }
  if (changed) {
    seen.delete(id);
    if (id) seen.set(id, said);
    if (seen.size) next.seen = [...seen].slice(-12);    // the reader takes a small file only
    const tmp = `${out}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(next), { flag: 'wx', mode: 0o600 });
    fs.renameSync(tmp, out);
  }
} catch {}
