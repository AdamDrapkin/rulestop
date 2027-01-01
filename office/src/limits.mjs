// The office's fixed numbers, and the ones that follow this project's own records of the last 30 days. No model, no
// network: the same records give the same numbers. Where the records are too few, the standard number stands.
import { miss } from './missed.mjs';
import fs from 'node:fs'; import { StringDecoder } from 'node:string_decoder';

const MIN = 60e3, HOUR = 60 * MIN, DAY = 24 * HOUR;
export const WINDOW = 30 * DAY;
export const STANDARD = { quiet: 5 * MIN, stuck: 20 * MIN, give: 6 * HOUR, seats: 12, seen: 30, lines: 3 }; // assumed
const QUIET_TOP = HOUR, STUCK_TOP = 2 * HOUR; // so that a dead one is still noticed; assumed
export const JOBS = 5; // under five finished jobs, two odd ones decide the middle one; assumed
export const DAYS = 5; // days with work before a "busy day" means anything; assumed
export const FLOOR = 40; // the most the floor holds with its name tags still read; assumed, looked at in pictures
const BIG = 16 << 20; // a record larger than this is not learned from; assumed
const BREAK = STUCK_TOP; // a longer gap is a job taken up again, not a pause

// From one record only its times: the stretches it was at work, its longest pause, and whether it ended.
// Read a piece at a time, with a breath after each, so that a large record never holds the office up.
export function* learn(file, isEnd = () => undefined) {
  const spans = []; let pause = 0, ended = false;
  const take = (line) => {
    let j; try { j = JSON.parse(line); } catch { return; }
    ended = isEnd(j) ?? ended;
    const t = Date.parse(j?.timestamp), now = spans.at(-1);
    if (!Number.isFinite(t)) return;
    if (!now || t - now[1] > BREAK) spans.push([t, t]);
    else if (t > now[1]) { pause = Math.max(pause, t - now[1]); now[1] = t; }
  };
  let fd;
  try {
    if (!fs.statSync(file).isFile()) return null; // opening a pipe would wait for ever
    fd = fs.openSync(file, 'r');
    const { size } = fs.fstatSync(fd);
    if (size > BIG) return null;
    const buf = Buffer.alloc(64 << 10), text = new StringDecoder('utf8');
    let part = [];
    for (let at = 0; at < size;) {
      const n = fs.readSync(fd, buf, 0, buf.length, at);
      if (!n) break;
      at += n;
      const got = text.write(buf.subarray(0, n));
      if (got.includes('\n')) {
        const lines = (part.join('') + got).split('\n');
        part = [lines.pop()];
        lines.forEach(take);
      } else part.push(got);
      if (at < size) yield;
    }
    take(part.join(''));
  } catch (e) { miss(e); return null; } finally { if (fd !== undefined) fs.closeSync(fd); }
  return { spans, pause, ended };
}
export function times(file, isEnd) {
  const g = learn(file, isEnd);
  let r; do r = g.next(); while (!r.done);
  return r.value;
}
const middle = (list) => { const x = [...list].sort((a, b) => a - b), n = x.length; return (x[(n - 1) >> 1] + x[n >> 1]) / 2; };
// the most at work at the same moment, for each day that had any work
function peaks(history) {
  const marks = history.flatMap((j) => j.spans.flatMap(([a, b]) => [[a, 1], [b, -1]])).sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  const days = new Map(); let on = 0;
  for (const [at, step] of marks) { on += step; if (step > 0) { const d = new Date(at).toDateString(); days.set(d, Math.max(days.get(d) || 0, on)); } }
  return [...days.values()].sort((a, b) => a - b);
}
// history: [{ agent, ended, pause, spans }]; set: business.json's "limits"; seatsBefore: the number the office last used
export function workOut({ history = [], set = {}, seatsBefore = STANDARD.seats } = {}) {
  const give = set.givenUpHours ? set.givenUpHours * HOUR : STANDARD.give;
  const pauses = new Map();
  for (const j of history) { if (!pauses.has(j.agent)) pauses.set(j.agent, []); if (j.ended) pauses.get(j.agent).push(j.pause); }
  const own = new Map(), agents = []; let few = 0;
  // usual: the agent's usual longest pause; quiet once it is past that, silent once it is twice that
  const pick = (usual) => {
    const stuck = Math.min(set.silentMinutes ? set.silentMinutes * MIN : usual === null ? STANDARD.stuck : Math.min(Math.max(STANDARD.stuck, 2 * usual), STUCK_TOP), give);
    const quiet = set.quietMinutes ? set.quietMinutes * MIN : usual === null ? STANDARD.quiet : Math.min(Math.max(STANDARD.quiet, usual), QUIET_TOP);
    return { quiet: Math.min(quiet, stuck), stuck, give };
  };
  for (const [agent, list] of [...pauses].sort((a, b) => a[0].localeCompare(b[0], 'en', { numeric: true }))) {
    if (list.length < JOBS) { few++; continue; }
    const got = pick(middle(list));
    own.set(agent, got); agents.push({ agent, jobs: list.length, ...got });
  }
  const plain = pick(null);
  const days = peaks(history), seats = { n: STANDARD.seats, from: 'standard', days: days.length };
  if (set.seats) Object.assign(seats, { n: set.seats, from: 'you' });
  else if (days.length >= DAYS) {
    // a busy day: four days in five are no busier; fewer than twelve would only hide people who are not in the way
    const want = Math.min(FLOOR, Math.max(STANDARD.seats, days[Math.ceil(days.length * 0.8) - 1]));
    Object.assign(seats, { n: Math.abs(want - seatsBefore) >= seatsBefore / 4 ? want : seatsBefore, from: 'records' });
  }
  return { of: (agent) => own.get(agent) || plain, plain, agents, few, seats, seen: set.seenDays || STANDARD.seen, lines: set.panelLines || STANDARD.lines };
}
