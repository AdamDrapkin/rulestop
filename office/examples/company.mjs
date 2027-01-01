#!/usr/bin/env node
// node examples/company.mjs --agents 1..150 [--kinds 1..150] --kind <plumber|software|clinic|shipping> [--seed N] --out <new empty folder> [--day YYYY-MM-DD]
// Writes a made-up company: a project folder and a home folder with the same record files real agents write, so that the
// office can be tried at any size. No model is asked and nothing is sent. Every name is made up; the towns are real.
// The same words give the same files, byte for byte. Two things lie outside the files: the times on them, which are set
// from now, and the name of the records folder, which Claude Code makes from the project's path.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { slug, claudeHome, codexSessions } from '../src/reads.mjs';
import { dayOf, dayIn } from '../src/work/text.mjs';
import { KINDS, NAMES, OFFICE, TOWNS } from './company-words.mjs';

export const MOST = 150, FOLDER = 'Simulated company', MARK = 'company.json', TODAY = 'simulated-today', PAST = 'simulated-past';
const MIN = 60e3, DAY = 864e5, MODEL = 'simulated-model';
export class No extends Error {} // a refusal in words for the person

// the same number always gives the same row of numbers
export function dice(text) {
  let a = 2166136261;
  for (const c of text) a = Math.imul(a ^ c.codePointAt(0), 16777619);
  const next = () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const upTo = (n) => Math.floor(next() * n), pick = (l) => l[upTo(l.length)];
  const mixed = (l) => { const x = [...l]; for (let i = x.length - 1; i > 0; i--) { const j = upTo(i + 1); [x[i], x[j]] = [x[j], x[i]]; } return x; };
  return { upTo, pick, mixed };
}

// How many of each. Under five there is no lead: the person leads the few there are. From five on, one lead for each three
// builders, and two head leads once there are more than six leads. Whoever is left over helps at the front desk.
export function staff(n) {
  const few = [['builder'], ['builder', 'desk'], ['builder', 'desk', 'money'], ['builder', 'desk', 'money', 'auditor']][n - 1];
  const count = (role) => (few ? Number(few.includes(role)) : 1);
  const leads = (b) => Math.ceil(b / 3), heads = (b) => (leads(b) > 6 ? 2 : 0);
  let builders = 1;
  if (!few) while (3 + builders + 1 + leads(builders + 1) + heads(builders + 1) <= n) builders++;
  const out = { head: few ? 0 : heads(builders), lead: few ? 0 : leads(builders), desk: count('desk'), money: count('money'), auditor: count('auditor'), builder: builders };
  out.helper = n - Object.values(out).reduce((a, b) => a + b, 0);
  return out;
}
function people(n, kind, d) {
  const K = KINDS[kind], many = staff(n), names = d.mixed(NAMES), of = (role) => Array.from({ length: many[role] }, () => ({ role, name: `${role}-${names.pop()}` }));
  const heads = of('head'), leads = of('lead'), builders = of('builder'), desk = of('desk'), money = of('money'), auditor = of('auditor'), helpers = of('helper');
  leads.forEach((l, i) => { l.crew = i % K.crews.length; l.boss = heads.length ? heads[i % 2].name : ''; });
  builders.forEach((b, i) => { const l = leads[Math.floor(i / 3)]; b.crew = l ? l.crew : 0; b.boss = l?.name || ''; });
  helpers.forEach((h) => { h.boss = desk[0].name; });
  const does = { head: () => 'head lead who coordinates the leads', lead: (p) => `lead of a crew of builders in ${K.crews[p.crew]}`, builder: (p) => `builder in ${K.crews[p.crew]}`, desk: () => 'front desk that takes in every request', money: () => 'bookkeeper who keeps the money', auditor: () => 'auditor who checks the work of the others', helper: () => 'helper at the front desk' };
  const room = { head: () => 'Leads', lead: () => 'Leads', builder: (p) => K.crews[p.crew], desk: () => 'Front desk', helper: () => 'Front desk', money: () => 'Money', auditor: () => 'Audit' };
  return [...heads, ...leads, ...builders, ...desk, ...money, ...auditor, ...helpers].map((p) => ({ ...p, does: `Simulated ${does[p.role](p)}.`, room: room[p.role](p) }));
}

// Everything the company is, worked out before a file is written
export function plan({ agents, kinds = agents, kind, seed = 1, day }) {
  if (!Number.isInteger(agents) || agents < 1 || agents > MOST) throw new No(`--agents has to be a whole number from 1 to ${MOST}.`);
  if (!Number.isInteger(kinds) || kinds < 1 || kinds > agents) throw new No(`--kinds has to be a whole number from 1 to ${MOST}, and no more than --agents.`);
  if (!Object.hasOwn(KINDS, kind)) throw new No(`--kind has to be one of ${Object.keys(KINDS).join(', ')}.`);
  if (!Number.isInteger(seed) || seed < 0 || seed > 4294967295) throw new No('--seed has to be a whole number from 0 to 4294967295.');
  if (dayIn(day) !== day) throw new No('--day has to be a day such as 2027-01-31.');
  const K = KINDS[kind], d = dice(`${kind} ${agents} ${seed}`), team = people(agents, kind, d);
  const name = `Simulated: ${d.pick(K.names)} ${K.noun}, ${d.pick(TOWNS)}`;
  const builders = team.filter((p) => p.role === 'builder'), B = builders.length;
  const titles = d.mixed(K.verbs.flatMap((v) => K.things.flatMap((t) => K.places.map((p) => `${v} ${t} ${p}`))));
  const part = (x) => Math.max(1, Math.round(x)), tickets = [], jobs = [];
  const date = (n) => new Date(Date.parse(day + 'T12:00:00Z') + n * DAY).toISOString().slice(0, 10);
  const ticket = (state, owner, more = {}) => { const t = { n: tickets.length + 1, title: titles[tickets.length], state, owner: owner?.name || '', ...more }; tickets.push(t); return t; };
  const job = (agent, title, end, more = {}) => jobs.push({ id: `sim${String(jobs.length + 1).padStart(4, '0')}`, agent: agent.name, title, end, days: 0, steps: 2 + d.upTo(4), pause: 1 + d.upTo(4), tokens: 400 + d.upTo(9000), ...more });

  // what was done: on the days before, and today
  for (let i = 0; i < Math.max(2, B); i++) { const who = builders[i % B], days = 1 + d.upTo(i ? 8 : 5); job(who, ticket('finished', who, { days }).title, 'finished', { days }); }
  for (let i = 0; i < part(B / 2); i++) job(builders[i], ticket('finished', builders[i], { days: 0 }).title, 'finished', { ago: 12 + d.upTo(200) });
  // what is under way: six builders in ten are at work, one of them silent, and one more was ended by an error
  const working = d.mixed(builders).slice(0, part(B * 0.6)), silent = B > 2 ? working.at(-1) : null;
  for (const who of working) job(who, ticket('running', who).title, who === silent ? 'silent' : 'working');
  const errored = builders.find((b) => !working.includes(b));
  if (errored) job(errored, ticket('failed', errored, { reason: d.pick(K.fails) }).title, 'error', { ago: 40 });
  // what does not go on, what waits for the person, and what is planned
  for (let i = 0; i < part(B / 8); i++) ticket('stuck', d.pick(builders), { reason: d.pick(K.stuck) });
  const blocked = Array.from({ length: part(B / 10) }, () => ticket('blocked', d.pick(builders)));
  for (let i = 0; i < part(agents / 25); i++) ticket('person', null, { due: date(d.upTo(3)) });
  const planned = Array.from({ length: Math.max(2, B) }, () => ticket('planned', null, { due: d.upTo(3) ? '' : date(1 + d.upTo(9)) }));
  for (const t of blocked) t.by = d.pick(planned).n;
  // the others have work without a ticket
  for (const who of team.filter((p) => p.role !== 'builder')) {
    const own = d.mixed(OFFICE[who.role === 'head' ? 'lead' : who.role === 'helper' ? 'desk' : who.role]);
    job(who, own[0], 'finished', { days: 1 + d.upTo(8) });
    if (d.upTo(2)) job(who, own[1], 'working');
  }
  // fewer kinds than agents: one agent file for each kind, and the work of the others is done under those names
  let files = team;
  if (kinds < agents) {
    const order = [...builders, ...team.filter((p) => p.role !== 'builder')], kept = order.slice(0, kinds);
    const as = new Map(order.map((p, i) => [p.name, kept[i % kinds].name])), names = new Set(kept.map((p) => p.name));
    for (const j of jobs) j.agent = as.get(j.agent);
    for (const t of tickets) if (t.owner) t.owner = as.get(t.owner);
    files = team.filter((p) => names.has(p.name)).map((p) => ({ ...p, boss: names.has(p.boss) ? p.boss : '' }));
  }
  const decisions = d.mixed(K.decisions).slice(0, 2 + d.upTo(2)).map((text, i, all) => ({ day: date(i - all.length), text }));
  return { simulated: true, name, kind, seed, agents, day, team: files, tickets, jobs, decisions, rules: K.rules, stops: d.mixed(K.stops).slice(0, 1 + d.upTo(2)), question: d.pick(K.questions), alert: d.pick(K.stops) };
}

const HEAD = { finished: 'resolved', running: 'claimed', blocked: 'claimed', stuck: 'stuck', failed: 'failed', person: 'open', planned: 'open' };
export function ticketText(t, date, state = t.state) {
  const head = { Status: HEAD[state], Owner: t.owner, Due: t.due || '', 'Blocked by': state === 'blocked' ? String(t.by) : 'none', 'Waiting for': state === 'person' ? 'person' : '', Finished: state === 'finished' ? date(-(t.days || 0)) : '', Reason: ['stuck', 'failed'].includes(state) ? t.reason : '' };
  return `${Object.entries(head).map(([k, v]) => `${k}: ${v}`.trimEnd()).join('\n')}\n\n## Goal\n${t.title}\n\n## Done looks like\nThe owner has seen it. This is a simulated ticket.\n\n## Proof\n${state === 'finished' ? 'Simulated: looked at and found right.' : '<!-- what showed it works -->'}\n`;
}
export const ticketFile = (t) => `tickets/${String(t.n).padStart(3, '0')}-${t.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 50).replace(/-$/, '')}.md`;

// one line of a record, in the form Claude Code writes
export const line = (session, id, at, message, more = {}) => JSON.stringify({ type: message.role, sessionId: session, uuid: id, timestamp: new Date(at).toISOString(), message, ...more }) + '\n';
export const says = (id, stop, tokens, content = [{ type: 'text', text: 'Simulated.' }]) => ({ id: 'msg_' + id, role: 'assistant', model: MODEL, stop_reason: stop, content, usage: { input_tokens: tokens, output_tokens: Math.round(tokens / 8) } });
export const errorLine = (session, id, at) => line(session, id, at, { role: 'assistant', content: [{ type: 'text', text: 'Simulated error.' }] }, { isApiErrorMessage: true });
function jobText(j, session, from) {
  let at = from, out = line(session, j.id + '-0', at, { role: 'user', content: [{ type: 'text', text: 'Simulated job.' }] });
  for (let i = 1; i <= j.steps; i++) out += line(session, `${j.id}-${i}`, (at += j.pause * MIN), says(`${j.id}-${i}`, 'tool_use', j.tokens, [{ type: 'tool_use', name: ['Read', 'Edit', 'Bash'][i % 3], input: {} }]));
  if (j.end === 'finished') out += line(session, j.id + '-end', (at += MIN), says(j.id + '-end', 'end_turn', j.tokens));
  if (j.end === 'error') out += errorLine(session, j.id + '-end', (at += MIN));
  return { text: out, at };
}
export const metaText = (j) => JSON.stringify({ agentType: j.agent, description: j.title, toolUseId: 'toolu_' + j.id }) + '\n';

// where the parts of a made company lie
export function places(out) {
  const project = path.join(out, FOLDER), home = path.join(out, 'home'), records = path.join(home, '.claude/projects', slug(project));
  return { out, project, home, records, jobFile: (j) => path.join(records, j.days ? PAST : TODAY, 'subagents', `agent-${j.id}`) };
}
// A new or an empty folder, and never one inside the person's own records, by whatever name it is reached
function emptyFolder(out) {
  if (typeof out !== 'string' || !out.trim()) throw new No('--out has to name a new empty folder.');
  const to = path.resolve(out), stat = (f) => fs.statSync(f, { throwIfNoEntry: false }), home = os.homedir();
  const theirs = [claudeHome(home), path.join(home, '.claude'), path.dirname(codexSessions(home)), path.join(home, '.codex')];
  const own = new Set(theirs.map(stat).filter(Boolean).map((s) => `${s.dev}:${s.ino}`));
  if (theirs.some((d) => to === d || to.startsWith(d + path.sep))) throw new No('That folder is where your own records are. Nothing was written.');
  // links are followed first, so that a link into the records is seen for what it is
  let there = to; while (!fs.existsSync(there)) { if (fs.lstatSync(there, { throwIfNoEntry: false })) throw new No(`${there} is a link that leads nowhere. Nothing was written.`); there = path.dirname(there); }
  for (let d = fs.realpathSync(there); ; d = path.dirname(d)) { const s = stat(d); if (s && own.has(`${s.dev}:${s.ino}`)) throw new No('That folder is where your own records are. Nothing was written.'); if (d === path.dirname(d)) break; }
  if (there === to && (!stat(to).isDirectory() || fs.readdirSync(to).length)) throw new No(`${to} is not an empty folder. Nothing was written.`);
  fs.mkdirSync(to, { recursive: true });
  return fs.realpathSync(to);
}

// Writes the company and says where it is. now: what the times on the files are set from.
export function make({ agents, kinds, kind, seed = 1, out, day, now = Date.now() }) {
  const today = dayOf(now), c = plan({ agents, kinds, kind, seed, day: day ?? today });
  if (c.day !== today) now = new Date(c.day + 'T17:00:00').getTime();
  const p = places(emptyFolder(out)), noon = Date.parse(c.day + 'T12:00:00Z'), midnight = new Date(now).setHours(0, 0, 0, 0);
  const date = (n) => new Date(noon + n * DAY).toISOString().slice(0, 10);
  const put = (file, text, at = now) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text, { flag: 'wx' }); fs.utimesSync(file, new Date(at), new Date(at)); };
  const note = (file, text, at) => put(path.join(p.project, file), text, at), K = KINDS[kind];
  put(path.join(p.out, MARK), JSON.stringify(c, null, 1) + '\n');

  // the agents, and the rooms they sit in: the first room is where the main session sits, the last two hold the safe and the signal
  for (const a of c.team) note(`.claude/agents/${a.name}.md`, `---\nname: ${a.name}\ndescription: ${a.does}${a.boss ? ` Reports to ${a.boss}.` : ''}\ntools: Read\n---\nThis agent is simulated. It belongs to a made-up company and does no work.\n`);
  note('.office/business.json', JSON.stringify({ name: c.name, rooms: ['Leads', 'Front desk', ...K.crews, 'Money', 'Audit'].map((name) => ({ name })), agents: Object.fromEntries(c.team.map((a) => [a.name, a.room])) }, null, 1) + '\n');
  note('.office/records/simulated.json', JSON.stringify({ name: 'Simulated company', kind: 'list', at: 1, entries: [{ id: 'sim1', text: 'Everything here is simulated. No real company, person or work is shown.' }] }, null, 1) + '\n');

  // the notes
  
  for (const t of c.tickets) note(ticketFile(t), ticketText(t, date), t.days ? now - t.days * DAY : Math.max(midnight, now - 90 * MIN - t.n * 1000));
  note('DECISIONS.md', `# Decisions\n\nThis company is simulated. One line each, newest last: date, what, who said it, why.\n\n${c.decisions.map((x) => `- ${x.day}: ${x.text} Said by: the owner.`).join('\n')}\n`);
  note('RULES.md', `# Rules\n\nThis company is simulated.\n\n| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n${c.rules.map((r, i) => `| D-${String(i + 1).padStart(3, '0')} | ${r} | all | yours | simulated | not recorded | ${i ? 'none yet' : 'start-never-1'} |`).join('\n')}\n`);
  const done = c.tickets.filter((t) => t.state === 'finished').sort((a, b) => b.days - a.days || a.n - b.n);
  note('PROGRESS.md', `# Progress\n\nThis company is simulated.\n\n${done.map((t) => `- ${date(-t.days)}: ${t.title}`).join('\n')}\n`);
  note('NEXT.md', `# Next\n\n## The next step\nSimulated: ${c.tickets.find((t) => t.state === 'planned').title}\n`);
  note('QUESTIONS.md', `# Questions\n\n## Open\n- Simulated question: ${c.question}\n`);
  note('HANDOVER.md', `<!-- rulestop handover -->\n# Handover\n\n## Asked\nThis is a simulated handover.\n\n## Not done\n${c.tickets.find((t) => t.state === 'running').title}\n\n## Next step\nGo on where the simulated day stopped.\n`);
  note('.rulestop/budget.json', JSON.stringify([{ id: 'J-1', for: 'the simulated work of this week', tokens: 20000 * agents, until: date(5), asked: 'simulated', approved_by: 'the owner' }, { id: 'J-2', for: 'simulated extra work', dollars: 20, until: date(9), asked: 'simulated' }], null, 2) + '\n');
  note(`.rulestop/log/${c.day}.jsonl`, c.stops.map((s, i) => stopLine(s, noon - (90 - i * 20) * MIN, i)).join(''));

  // the tools' own records
  put(path.join(p.records, TODAY + '.jsonl'), line(TODAY, 'main-1', noon - 60 * MIN, says('main-1', 'end_turn', 1200)));
  for (const j of c.jobs) {
    const file = p.jobFile(j), got = jobText(j, j.days ? PAST : TODAY, noon - j.days * DAY - 3 * 60 * MIN);
    const at = j.days ? got.at : j.end === 'working' ? now : j.end === 'silent' ? now - 25 * MIN : Math.max(midnight + 1000, now - j.ago * MIN);
    put(file + '.meta.json', metaText(j), at); put(file + '.jsonl', got.text, at);
  }
  return { ...p, company: c };
}
export const stopLine = (why, at, n) => JSON.stringify({ time: new Date(at).toISOString(), group: 'gate', result: 'block', why: `Action stopped: simulated, ${why}`, tried: `simulated-${n}` }) + '\n';

// The one thing a made folder cannot hold is a running program: a session counts as open only while its program runs.
// Whoever shows the company lends it their own, and puts the times of those at work back to now.
export function wake(p, { now = Date.now(), pid = process.pid, status = 'busy' } = {}) {
  const dir = path.join(p.home, '.claude/sessions'); fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, TODAY + '.json'), JSON.stringify({ cwd: p.project, pid, status, sessionId: TODAY }));
  for (const j of p.company?.jobs || []) if (['working', 'silent'].includes(j.end)) { const t = new Date(now - (j.end === 'silent' ? 25 * MIN : 0)); fs.utimesSync(p.jobFile(j) + '.jsonl', t, t); }
}

export function options(args, known) {
  const out = {};
  for (let i = 0; i < args.length; i++) {
    const k = args[i].replace(/^--/, '');
    if (!args[i].startsWith('--') || !Object.hasOwn(known, k)) throw new No(`"${args[i]}" is not something this program knows.`);
    if (Object.hasOwn(out, k)) throw new No(`--${k} is given twice.`);
    if (known[k] === 'flag') { out[k] = true; continue; }
    const v = args[++i]; if (v === undefined || v.startsWith('--')) throw new No(`--${k} needs a value.`);
    if (known[k] === 'number' && !/^\d{1,10}$/.test(v)) throw new No(`--${k} has to be a whole number.`);
    out[k] = known[k] === 'number' ? Number(v) : v;
  }
  return out;
}
export const USE = `Use: node examples/company.mjs --agents 1..${MOST} [--kinds 1..${MOST}] --kind ${Object.keys(KINDS).join('|')} [--seed N] --out <new empty folder> [--day YYYY-MM-DD]`;
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const o = options(process.argv.slice(2), { agents: 'number', kinds: 'number', kind: 'text', seed: 'number', out: 'text', day: 'text' });
    for (const k of ['agents', 'kind', 'out']) if (o[k] === undefined) throw new No(`--${k} is missing.`);
    const p = make(o), c = p.company;
    console.log(`${c.name}\n${c.agents} simulated ${c.agents === 1 ? 'agent' : 'agents'}, ${c.tickets.length} tickets, ${c.jobs.length} jobs. Seed ${c.seed}, day ${c.day}.\nProject: ${p.project}\nHome: ${p.home}\nTo open it, in the office folder:\n  env -u CLAUDE_CONFIG_DIR -u CODEX_HOME OFFICE_HOME="${p.home}" node bin/office.mjs "${p.project}"`);
  } catch (e) { console.error(e instanceof No ? `${e.message}\n${USE}` : `The company could not be made: ${e.message}`); process.exit(1); }
}
