// The owner reads the counts and holds each against the records on disk: who is on the floor, the panel, the room signs,
// the figures at the bottom and the dashboard; then changes a file and waits for the screen to follow.
import fs from 'node:fs'; import path from 'node:path';
import { browser, open, wrong, OUT } from './company.mjs';

const HALF_MINUTE = 30e3, SILENT = 20 * 60e3, DAY = 864e5;
const names = (dir, end) => (fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => f.endsWith(end)).sort() : []);
const read = (f) => fs.readFileSync(f, 'utf8');
const day = (ms) => new Date(ms).toLocaleDateString('en-CA');
const count = (l, of) => l.reduce((a, x) => a.set(of(x), (a.get(of(x)) || 0) + 1), new Map());

// what the made company has on disk, read here by itself and never through the office's own readers
function records(made) {
  const at = (...p) => path.join(made.project, ...p);
  const agents = names(at('.claude/agents'), '.md').map((f) => f.slice(0, -3));
  const rooms = JSON.parse(read(at('.office/business.json'))).agents;
  const tickets = names(at('tickets'), '.md').map((f) => {
    const text = read(at('tickets', f)), says = (k) => text.match(new RegExp(`^${k}:[ \\t]*(.*)$`, 'm'))?.[1].trim() || '';
    return { file: f, title: text.match(/## Goal\n(.*)/)?.[1] || '', status: says('Status'), owner: says('Owner'), blocked: !['', 'none'].includes(says('Blocked by')), person: says('Waiting for') === 'person', finished: says('Finished') };
  });
  const jobs = [];
  for (const session of fs.readdirSync(made.records, { withFileTypes: true }).filter((d) => d.isDirectory())) {
    const dir = path.join(made.records, session.name, 'subagents');
    for (const f of names(dir, '.meta.json')) {
      const meta = JSON.parse(read(path.join(dir, f))), file = path.join(dir, f.replace('.meta.json', '.jsonl'));
      const last = JSON.parse(read(file).trim().split('\n').at(-1)), mtime = fs.statSync(file).mtimeMs;
      const end = last.isApiErrorMessage ? 'error' : last.message.stop_reason === 'end_turn' ? 'finished' : Date.now() - mtime > SILENT ? 'silent' : 'working';
      jobs.push({ agent: meta.agentType, title: meta.description, end, at: mtime });
    }
  }
  const of = (t) => jobs.filter((j) => j.agent === t.owner && j.title === t.title);
  const claimed = tickets.filter((t) => t.status === 'claimed');
  const doing = claimed.filter((t) => !t.blocked && !of(t).some((j) => j.end === 'silent'));
  const stuck = tickets.filter((t) => ['stuck', 'failed'].includes(t.status) || (t.status === 'claimed' && !doing.includes(t)));
  const week = day(Date.now() - 6 * DAY), finished = tickets.filter((t) => t.status === 'resolved' && t.finished >= week);
  const budget = JSON.parse(read(at('.rulestop/budget.json'))).filter((b) => !b.approved_by).length;
  const questions = (read(at('QUESTIONS.md')).split('## Open')[1] || '').split('\n').filter((l) => l.startsWith('- ')).length;
  const atWork = jobs.filter((j) => j.end === 'working').map((j) => j.agent);
  // In progress on the dashboard: the tickets under way, the main session, and whoever works without a ticket
  const loose = jobs.filter((j) => j.end === 'working' && !tickets.some((t) => t.owner === j.agent && t.title === j.title)).length;
  return { agents, rooms, tickets, doing, stuck, finished, underway: doing.length + 1 + loose, today: finished.filter((t) => t.finished === day(Date.now())),
    planned: tickets.filter((t) => t.status === 'open'), needs: tickets.filter((t) => t.person).length + budget + questions,
    working: [':main', ...atWork], jobsToday: jobs.filter((j) => j.end === 'finished' && day(j.at) === day(Date.now())).length };
}

const seen = (page) => page.evaluate(() => {
  const text = (s) => (document.querySelector(s)?.textContent || '').replace(/\s+/g, ' ').trim();
  const big = (p) => text(`#slab [data-p="${p}"] .big`);
  return {
    people: [...document.querySelectorAll('#scene .agent[data-agent-id]')].map((e) => [e.dataset.agentId, e.dataset.state]),
    signs: [...document.querySelectorAll('#tags .rt[data-room]')].map((e) => [e.dataset.room, e.textContent.replace(/\s+/g, ' ').trim()]),
    plates: [...document.querySelectorAll('#scene .plate[data-plate]')].map((e) => [e.dataset.plate, +e.dataset.agents, +e.dataset.working]),
    needs: text('#needs .count b'), doing: big('w-doing'), planned: big('w-planned'), stuck: big('w-stuck'), finished: big('w-finished'), running: big('2'),
    rows: [...document.querySelectorAll('#slab [data-p="w-doing"] li .job')].map((e) => e.textContent),
    strip: { done: text('#strip [data-p="6"] .big'), fin: text('#strip [data-p="fin"] .meta') },
    words: [text('.said'), text('#slab'), text('#noneeds:not([hidden])')].join(' | '),
  };
});

function compare(d, s, say) {
  const eq = (what, on, disk) => { if (String(on) !== String(disk)) say(`${what}: the screen says "${on}", the records say ${disk}`); };
  const shown = count(s.people, (p) => p[0]);
  for (const a of [':main', ...d.agents]) if (shown.get(a) !== 1) say(`${a} is on the floor ${shown.get(a) || 0} times, not once`);
  for (const a of d.working) if (!s.people.some(([id, state]) => id === a && state === 'working')) say(`${a} works and no room shows it`);
  const num = (n) => n || 'None';
  eq('Needs you', s.needs || 'nothing', d.needs || 'nothing');
  eq('Tickets in progress', s.doing, num(d.doing.length));
  eq('Planned', s.planned, num(d.planned.length));
  eq('Stuck or failed', s.stuck, num(d.stuck.length));
  eq('Tickets finished', s.finished, `${d.today.length} today, ${d.finished.length} in 7 days`);
  eq('Running now', s.running, `${d.working.length} working`);
  eq('helper jobs finished today (bottom)', s.strip.done, num(d.jobsToday));
  eq('tickets finished today (bottom)', s.strip.fin, `Tickets finished today: ${d.today.length || 'none'}`);
  for (const t of d.tickets) if (t.status === 'resolved' && s.rows.some((r) => r.startsWith(t.title + '.'))) say(`the finished job "${t.title}" still stands under Tickets in progress`);
  if (d.needs && /nothing (needs|waits for) you|no questions? wait/i.test(s.words)) say(`the screen says nothing needs you while ${d.needs} things do`);
  // the signs: the main session sits in the room of the leads
  const room = (a) => (a === ':main' ? 'Leads' : d.rooms[a]), everyone = [':main', ...d.agents];
  const plates = new Map(s.plates.map(([id, n, w]) => [id, { n, w }]));
  for (const [id, words] of s.signs) {
    const [, name, n] = words.match(/^(.*?) (\d+)\b/) || [];
    if (!name) { say(`a room sign has no number: "${words}"`); continue; }
    eq(`sign of ${name}`, n, everyone.filter((a) => room(a) === name).length);
    eq(`at work in ${name}`, plates.get(id)?.w, d.working.filter((a) => room(a) === name).length);
  }
  for (const r of new Set(everyone.map(room))) if (!s.signs.some(([, w]) => w.startsWith(r + ' '))) say(`no sign for the room ${r}`);
}

async function dashboard(page, d, say) {
  await page.locator('[data-records]:visible', { hasText: /^Dashboard$/ }).first().click();
  await page.waitForSelector('.rec-nav [data-view="running"]');
  const tab = async (id) => ((await page.locator(`.rec-nav [data-view="${id}"]`).textContent()).match(/\d+/) || ['0'])[0];
  for (const [id, n] of [['needs', d.needs], ['running', d.underway], ['planned', d.planned.length], ['stuck', d.stuck.length], ['finished', d.today.length]]) {
    const on = await tab(id);
    // Finished also lists helper jobs that had no ticket, so it may say more than the tickets alone
    if (id === 'finished' ? +on < n : +on !== n) say(`dashboard tab ${id}: the screen says ${on}, the records say ${n}`);
  }
}

// one change to the records, as an agent would write it
function change(made) {
  const dir = path.join(made.project, 'tickets'), d = records(made);
  const t = d.doing[0], file = path.join(dir, t.file);
  fs.writeFileSync(file, read(file).replace(/^Status: .*$/m, 'Status: resolved').replace(/^Finished:.*$/m, `Finished: ${day(Date.now())}`));
  fs.writeFileSync(path.join(dir, '900-ask-the-owner.md'), 'Status: open\nOwner:\nWaiting for: person\n\n## Goal\nSay yes to the new door sign\n');
}

const chrome = await browser();
let shots = 0;
for (const width of [1440, 390]) {
  const o = await open(chrome, { width });
  try {
    const found = [];
    const say = (what) => found.push(what);
    const tell = async (when) => {
      if (!found.length) return;
      const picture = path.join(OUT, `counts-${width}-${++shots}.png`);
      await o.page.screenshot({ path: picture });
      for (const what of found.splice(0)) wrong(`${width} ${when}: ${what}`, picture);
    };
    let d = records(o.made);
    compare(d, await seen(o.page), say); await tell('as opened');
    change(o.made); d = records(o.made);
    // the screen has half a minute to follow
    const till = Date.now() + HALF_MINUTE;
    for (;;) {
      compare(d, await seen(o.page), say);
      if (!found.length || Date.now() > till) break;
      found.length = 0; await o.page.waitForTimeout(1000);
    }
    await tell('half a minute after the records changed');
    await dashboard(o.page, d, say); await tell('on the dashboard');
    for (const e of o.errors) wrong(`${width}: the page threw: ${e}`);
  } finally { await o.close(); }
}
await chrome.close();
