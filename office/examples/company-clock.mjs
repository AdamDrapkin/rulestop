#!/usr/bin/env node
// node examples/company-clock.mjs [--agents 10] [--kind plumber] [--seed 1] [--seconds 60] [--port N] [--once]
// Opens the office on a simulated company and replays its day, eight to six, in a minute: jobs start and end, one agent
// falls silent and comes back, a rule stops an action, a question waits for you. Then the day begins again, or with --once
// the evening stays. It reads nothing of yours: the company is made in a temporary folder, which is removed on Ctrl+C.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, computerKey } from '../src/server.mjs';
import { write } from '../src/store.mjs';
import { dayOf } from '../src/work/text.mjs';
import { make, wake, options, dice, ticketFile, ticketText, metaText, line, says, errorLine, stopLine, No, TODAY } from './company.mjs';

export const OPEN = 8, CLOSE = 18;
const MIN = 60e3, DAY = 864e5;
export const clock = (h) => `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.round((h % 1) * 60)).padStart(2, '0')}`;

// The day of a made company as a list of moments, each { h: the hour, say, run }. The same company has the same day.
export function dayFor(p) {
  const c = p.company, d = dice(`day ${c.kind} ${c.agents} ${c.seed}`), quarter = (a, b) => a + d.upTo((b - a) * 4 + 1) / 4;
  const file = (n) => path.join(p.project, n), main = path.join(p.records, TODAY + '.jsonl'), biz = JSON.parse(fs.readFileSync(file('.office/business.json'), 'utf8'));
  const today = c.jobs.filter((j) => !j.days), ticketOf = new Map(c.tickets.map((t) => [t.title, t])), atWork = new Set();
  const stalls = today.find((j) => j.end === 'silent') || today.find((j) => j.end === 'working');
  const earlier = fs.readFileSync(file('PROGRESS.md'), 'utf8').split('\n').filter((l) => !l.startsWith(`- ${c.day}`)).join('\n');
  let n = 0;
  const log = (j) => p.jobFile(j) + '.jsonl', date = (k) => new Date(Date.parse(dayOf(Date.now()) + 'T12:00:00Z') + k * DAY).toISOString().slice(0, 10);
  // files are moved into place whole, so that the office never reads half of one
  const ticket = (j, state, more) => { const t = ticketOf.get(j.title); if (t) write(file(ticketFile(t)), ticketText({ ...t, days: 0, ...more }, date, state)); };
  const talk = (...a) => fs.appendFileSync(main, line(TODAY, `main-day-${++n}`, Date.now(), says(`main-day-${n}`, ...a)));
  const time = (h) => { write(file('.office/business.json'), JSON.stringify({ ...biz, name: `Simulated ${clock(h)}: ${c.name.replace(/^Simulated: /, '')}`.slice(0, 60) })); write(file('NEXT.md'), `# Next\n\n## The next step\nThe simulated day is at ${clock(h)}. Its ten hours pass in moments; the times beside the jobs are real ones.\n`); };
  const start = (j) => { fs.mkdirSync(path.dirname(log(j)), { recursive: true }); write(log(j), line(TODAY, j.id + '-0', Date.now(), says(j.id + '-0', 'tool_use', j.tokens, [{ type: 'tool_use', name: 'Edit', input: {} }]))); write(p.jobFile(j) + '.meta.json', metaText(j)); ticket(j, 'running'); atWork.add(j); };
  const finish = (j) => { fs.appendFileSync(log(j), line(TODAY, j.id + '-end', Date.now(), says(j.id + '-end', 'end_turn', j.tokens))); ticket(j, 'finished'); if (ticketOf.has(j.title)) fs.appendFileSync(file('PROGRESS.md'), `- ${date(0)}: ${j.title}\n`); atWork.delete(j); };
  const quiet = (j) => { atWork.delete(j); const t = new Date(Date.now() - 25 * MIN); fs.utimesSync(log(j), t, t); };
  const back = (j) => { fs.appendFileSync(log(j), line(TODAY, j.id + '-back', Date.now(), says(j.id + '-back', 'tool_use', j.tokens, [{ type: 'tool_use', name: 'Read', input: {} }]))); atWork.add(j); };
  const failed = (j) => { fs.appendFileSync(log(j), errorLine(TODAY, j.id + '-end', Date.now())); ticket(j, 'failed'); atWork.delete(j); };

  const list = [{ h: OPEN, say: 'The simulated company opens.', run() {
    fs.rmSync(path.join(p.records, TODAY), { recursive: true, force: true }); atWork.clear();
    for (const j of today) ticket(j, 'planned', { due: '' });
    for (const f of fs.readdirSync(file('.rulestop/log'))) fs.rmSync(path.join(file('.rulestop/log'), f));
    write(file('PROGRESS.md'), earlier); write(main, ''); talk('tool_use', 900, [{ type: 'tool_use', name: 'Agent', input: {} }]); wake({ ...p, company: null });
  } }];
  const add = (h, say, run) => list.push({ h, say, run });
  for (const j of today) {
    const begin = j === stalls ? 9 : quarter(8.25, j.end === 'finished' ? 12 : 11), what = `${j.agent}: ${j.title}`;
    add(begin, `${what}, started`, () => start(j));
    if (j === stalls) { add(12, `${j.agent} fell silent`, () => quiet(j)); add(14.5, `${j.agent} is back`, () => back(j)); }
    if (j.end === 'error') add(13.5, `${what}, ended by an error`, () => failed(j));
    else add(j === stalls ? 16.5 : j.end === 'finished' ? quarter(begin + 1, begin + 4) : quarter(15, 17.5), `${what}, finished`, () => finish(j));
  }
  add(11.5, `Alert: a rule stopped an action, ${c.alert}`, () => { const now = Date.now(); fs.appendFileSync(path.join(file('.rulestop/log'), dayOf(now) + '.jsonl'), stopLine(c.alert, now, ++n)); });
  add(13, 'A question waits for you.', () => talk('tool_use', 700, [{ type: 'tool_use', name: 'AskUserQuestion', input: {} }]));
  add(14.5, 'The question was answered.', () => talk('tool_use', 700, [{ type: 'tool_use', name: 'Agent', input: {} }]));
  add(CLOSE, 'The simulated company closes.', () => { talk('end_turn', 300); wake({ ...p, company: null }, { status: 'idle' }); });
  list.forEach((e, i) => { e.i = i; }); list.sort((a, b) => a.h - b.h || a.i - b.i);
  // a long day: whoever is at work keeps writing, so that nobody falls silent who should not
  const breathe = () => { const t = new Date(); for (const j of atWork) fs.utimesSync(log(j), t, t); };
  return { list, time, breathe };
}

// Plays the day in so many seconds. again: begin anew after a short evening.
export function play(p, { seconds = 60, again = true, say = () => {} } = {}) {
  const day = dayFor(p), per = (seconds * 1000) / (CLOSE - OPEN);
  let from = Date.now(), next = 0, shown = 0, breath = from;
  const tick = () => {
    const h = Math.min(CLOSE, OPEN + (Date.now() - from) / per);
    while (next < day.list.length && day.list[next].h <= h) { const e = day.list[next++]; e.run(); say(`${clock(e.h)}  ${e.say}`); }
    const half = Math.floor(h * 2) / 2; if (half !== shown) day.time((shown = half));
    if (Date.now() - breath > MIN) { breath = Date.now(); day.breathe(); }
    if (next < day.list.length) return;
    if (!again) return stop();
    if (Date.now() - from > (seconds + Math.min(5, seconds / 10)) * 1000) { from = Date.now(); next = 0; }
  };
  const timer = setInterval(tick, Math.min(250, per / 4)), stop = () => clearInterval(timer);
  tick();
  return stop;
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  let root = '';
  try {
    const { agents = 10, kind = 'plumber', seed = 1, seconds = 60, port = 0, once = false } = options(process.argv.slice(2), { agents: 'number', kind: 'text', seed: 'number', seconds: 'number', port: 'number', once: 'flag' });
    if (seconds < 2 || seconds > 3600) throw new No('--seconds has to be a whole number from 2 to 3600.');
    delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
    root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'office-company-')));
    let stop = () => {}, srv = null;
    const close = () => { stop(); srv?.close(); srv?.closeAllConnections(); fs.rmSync(root, { recursive: true, force: true }); process.exit(0); };
    process.on('SIGINT', close); process.on('SIGTERM', close);
    const p = make({ agents, kind, seed, out: path.join(root, 'company') });
    srv = await serve({ project: p.project, home: p.home, port });
    console.log(`${p.company.name}. Every agent, job and ticket is simulated.\nIts office: http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}\nNothing of yours is read. Ctrl+C closes it.`);
    stop = play(p, { seconds, again: !once, say: (t) => console.log(t) });
  } catch (e) {
    if (root) fs.rmSync(root, { recursive: true, force: true });
    console.error(e instanceof No ? `${e.message}\nUse: node examples/company-clock.mjs [--agents 1..150] [--kind plumber|software|clinic|shipping] [--seed N] [--seconds 60] [--port N] [--once]` : `The day could not be played: ${e.message}`); process.exit(1);
  }
}
