// Everything the page shows, made from what can be read on this computer: agent files, Claude Code's records and the
// rules log. A panel with no source is left out; nothing is ever filled in with an example.
import { since } from './work/trouble.mjs';
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import crypto from 'node:crypto';
import { findAgents, linkedOut } from './finder.mjs';
import { findOthers } from './others.mjs';
import { SOURCES, sourceList } from './sources.mjs';
import { readState } from './readers/index.mjs';
import { pastOf } from './past.mjs';
import { workOut, STANDARD, FLOOR } from './limits.mjs';
import { limitsList } from './limits-list.mjs';
import { word } from './readers/codex.mjs';
import { ROOMS, suggestRoom, ownRoom, place, plan, UNPLACED } from './rooms.mjs';
import { team, roleId } from './team.mjs';
import { business } from './business.mjs';
import { layoutOf, merge, dress } from './shape-page.mjs';
import './planes.js';
import { recordsDir } from './reads.mjs';
import { stamps } from './stamps.mjs';
import { officeDir, settings, officeName, write, read, readPlain, change } from './store.mjs';
import { saved, same, drop, setRole, roleOf as plateRole } from './looks.mjs';
import { OURS, notOurs } from './ours.mjs';
import { teamFigures } from './figures.mjs';
import { BESIDE } from './people.mjs';
import { sentence, tagWords, titleWords, plain, SIGNS, WHY, STEPS, ASKED, askedWords } from './sentences.mjs';
import { stoppedToday } from './stopped.mjs';
import { drawFloor } from './towers.mjs';
import { gather, spendRows } from './work/index.mjs';
import { panelParts, taskRows } from './panel.mjs';
import { newcomers } from './newcomers.mjs';
import { cloudFolk } from './cloudfile.mjs';
import { mask, maskDeep } from './mask.mjs';
import { setLeads } from './leads.mjs';

// an error in full.mjs, or the file missing, costs only Alfred's word on a full chat, never the office
const { tellFull } = await import('./full.mjs').catch(() => ({}));
export const MANY = STANDARD.seats, MONTH = STANDARD.seen * 24 * 3600e3; // the standard numbers; limits.mjs says when others are used
export const MAIN = ':main';
const LEADS = { lead: [0, -1], planning: [-1, 0] };
// a new office, just left by the welcome: whoever has no work still sits there, so the looks chosen are seen; assumed
export const NEW = 10 * 60e3;
const esc = (s) => mask(String(s ?? '')).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const clock = (ms) => new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' }).format(ms);
const ago = (ms, now) => { const m = Math.max(0, Math.round((now - ms) / 60000)); return m < 1 ? 'just now' : m < 90 ? `${m} min ago` : m < 2880 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`; };
// all the record shows of an ended job: it finished, and whether any step was refused. Not that the work is good.
const ended = (r) => `finished${r.refused ? `, ${r.refused === 1 ? 'one step was' : `${r.refused} steps were`} refused` : ''}`;
// a job that was cut off: stopped by the person, or by an error
const STOPPED = { stopped: 'Stopped', error: 'Stopped by an error' };
const outcome = (r) => `${r.title ? titleWords(r.title) : 'A job with no title'}: ${ended(r)}`;
const byName = (a, b) => a.localeCompare(b, 'en', { numeric: true });

// past: where past jobs come from. Left out, they are all read before the page is made.
// everyoneIn: whoever is not at work is drawn at the desk too, not as an empty chair (the welcome)
// an agent that is not the file we wrote keeps nothing we gave by name. A look or room the person changed since is theirs
function release(project, dir) {
  const set = settings(project), gone = notOurs(project, set.ours);
  if (!gone.length) return;
  const ours = { ...set.ours }, rooms = { ...set.rooms };
  for (const name of gone) {
    const o = OURS[ours[name]];
    if (same(dir, name, o.look)) drop(dir, name); else setRole(dir, name, '');
    if (rooms[name] === o.room) delete rooms[name];
    delete ours[name];
  }
  change(project, { ours, rooms });
}
export function snapshot({ project, home = os.homedir(), now = Date.now(), past, spend, everyoneIn = false }) {
  project = fs.realpathSync(project);
  const dir = officeDir(project);
  release(project, dir);
  const set = settings(project);
  everyoneIn ||= now - (set.officeOpened || 0) < NEW && now >= (set.officeOpened || 0) - 60e3;
  const found = findAgents(project, home);
  const foundFile = path.join(dir, 'found.json'), foundText = JSON.stringify(maskDeep(found), null, 1);
  // a note of what was found; if it cannot be written the office still shows
  // masked, and for its owner only: one that others can read is written again, though it says the same
  try {
    let was = '', open = false;
    try { was = readPlain(foundFile, 16 << 20).toString('utf8'); open = process.platform !== 'win32' && !!(fs.lstatSync(foundFile).mode & 0o077); } catch {}
    if (open || was !== foundText) write(foundFile, foundText, 0o600);
  } catch {}
  const theirs = findOthers(project, home);
  const layout = layoutOf(project); // the person's own layout file
  const biz = merge(business(project, [...found.agents, ...theirs.agents].map((a) => a.name)), layout.shape);
  const name = biz.name || officeName(project);
  const show = (k) => biz.panels[k] !== false;
  // the table of agents says who shares an office; the person's own rooms, where set, win over it
  const table = biz.rooms ? null : team(project);
  const roleRooms = new Map(); // id to { name, kind }
  if (table) for (const [agent, { works }] of table) { const id = roleId(works); if (!roleRooms.has(id)) roleRooms.set(id, { name: id === 'lead' ? ROOMS.lead.name : works.charAt(0).toUpperCase() + works.slice(1), agent }); }
  const nameOf = (id) => biz.rooms?.find((r) => r.id === id)?.name || roleRooms.get(id)?.name || ROOMS[id].name;
  const kindOfRoom = (id) => (ROOMS[id] ? id : biz.rooms?.find((r) => r.id === id)?.kind || roleRooms.get(id)?.kind || UNPLACED);
  const other = biz.rooms ? biz.rooms.at(-1).id : UNPLACED; // where someone goes whom nothing places
  // the business file first, then the room set by command (kept as a room's id or name), then the words
  const saidRoom = (v) => (biz.rooms ? biz.rooms.find((r) => r.name === v || r.id === v)?.id : Object.hasOwn(ROOMS, v) ? v : undefined);
  // the numbers that follow this project's own past jobs, and the seats number last used so that it does not flutter
  const limitsFile = path.join(dir, 'limits.json'), { history, reading, folders, unread: pastUnread } = (past || pastOf({ project, home, wait: true })).look(set.hidden, now);
  const before = history.length ? read(limitsFile).seats : undefined;
  const lim = workOut({ history, set: biz.seats ? { ...biz.limits, seats: biz.seats } : biz.limits, seatsBefore: Number.isInteger(before) && before > 0 ? before : MANY });
  if (lim.seats.from === 'records' && lim.seats.n !== before) try { write(limitsFile, JSON.stringify({ seats: lim.seats.n })); } catch {}
  const state = readState({ project, home, now, limitsOf: lim.of, reading, folders });
  state.unread ||= pastUnread;
  // what the project's own notes say of the work: tickets, questions for the person, handovers
  const work = gather({ project, home, now, state, hidden: [set.hidden].flat().filter(Boolean), folders, old: false, idle: lim.plain.stuck });
  const has = state.available;
  // masked here, before a title or a description is cut short or reworded
  for (const r of state.runs) r.title = mask(r.title);
  // what the tools recorded as used; without a reader of it the page says the tool does not say
  const used = spend ? spendRows(project, home, spend.look(now, [set.hidden].flat().filter(Boolean))) : null;
  const claude = state.tools.includes('Claude Code'); // another tool's record says nothing about Claude Code's agents
  const two = state.tools.length > 1; // a tool is named only when there is more than one to tell apart
  const runsOf = new Map();
  const byTool = (r) => !([set.hidden].flat().includes(r.source || (r.tool === 'Codex' ? 'codex' : 'claude')));
  for (const r of state.runs.filter((r) => byTool(r) && !r.desk)) { if (!runsOf.has(r.agent)) runsOf.set(r.agent, []); runsOf.get(r.agent).push(r); }
  // agents from elsewhere: other tools' files, and those the person wrote down. A source the person hid gives nobody.
  const written = new Map();
  const extras = [...theirs.agents, ...biz.others.map((o) => {
    const n = (written.get(o.name) || 0) + 1; written.set(o.name, n);
    return { tool: 'others', name: o.name, id: `@others:${o.name}${n > 1 ? `~${n}` : ''}`, description: o.what, from: 'project', where: o.where, room: o.room };
  })];
  const hidden = new Set([set.hidden].flat().filter((id) => Object.hasOwn(SOURCES, id)));
  const fromElsewhere = !!(extras.length || theirs.broken.length || hidden.size);
  const mine = hidden.has('claude') ? [] : found.agents, added = extras.filter((a) => !hidden.has(a.tool));
  // a Codex agent's records carry its name as the helper's role; with two of a name they belong to the first
  const roles = new Map();
  for (const a of extras) if (a.tool === 'codex' && !roles.has(`codex ${word(a.name)}`)) roles.set(`codex ${word(a.name)}`, a.id);
  const roleOf = new Map([...roles].map(([role, id]) => [id, role]));
  const live = (runs) => runs.filter((r) => r.state === 'working' || r.state === 'stuck').sort((a, b) => a.born - b.born);

  // who sits and who is only listed
  const all = [...mine, ...added];
  const most = lim.seats.n;
  const many = mine.length > most, crowd = all.length > most; // those from elsewhere never change who of Claude Code's sits
  const seenAt = (a) => (a.tool ? state.seen.get(roleOf.get(a.id)) : state.seen.get(a.name)) || 0;
  const recent = (a) => seenAt(a) >= now - lim.seen * 24 * 3600e3;
  const where = (a) => (a.from === 'project' ? 'this project' : 'your home folder');
  const clash = new Set(added.map((a) => a.name));
  const labels = new Map(mine.map((a) => {
    if (a.from === 'plugin') return [a.id, `${a.name.slice(a.plugin.length + 1)} (from ${a.plugin})`];
    const same = mine.filter((b) => b.name === a.name), here = same.filter((b) => b.from === a.from);
    const marks = [clash.has(a.name) ? 'Claude Code' : '', same.length < 2 ? '' : `${where(a)}${here.length > 1 ? ` ${here.indexOf(a) + 1}` : ''}`].filter(Boolean);
    return [a.id, marks.length ? `${a.name} (${marks.join(', ')})` : a.name];
  }));
  for (const a of added) {
    const same = added.filter((b) => b.tool === a.tool && b.name === a.name);
    const marks = [a.tool === 'others' ? (all.filter((b) => b.name === a.name).length > same.length ? 'added by you' : '') : SOURCES[a.tool].label,
      same.length < 2 ? '' : a.tool === 'others' ? String(same.indexOf(a) + 1) : where(a)].filter(Boolean);
    labels.set(a.id, marks.length ? `${a.name} (${marks.join(', ')})` : a.name);
  }
  const usual = [...(many && !set.seatAll ? mine.filter((a) => a.from === 'project' || recent(a)) : mine), ...(crowd && !set.seatAll ? added.filter((a) => a.from === 'project' || recent(a)) : added)];
  // "Seat only the usual ones" is offered only when it would take someone from their desk
  const unusual = [...(many ? mine : []), ...(crowd ? added : [])].some((a) => a.from !== 'project' && !recent(a));
  const runsFor = (a) => (a.tool ? runsOf.get(roleOf.get(a.id)) : runsOf.get(a.id)) || [];
  // with a most: the silent first, then those at work, then the project's own, then whoever worked here last
  const rank = (a) => [live(runsFor(a)).some((r) => r.state === 'stuck') ? 2 : live(runsFor(a)).length ? 1 : 0, a.from === 'project' ? 1 : 0, seenAt(a)];
  // a number the person set always holds; a worked-out one gives way to "Seat everyone"
  const cap = lim.seats.from === 'you' || (lim.seats.from === 'records' && !set.seatAll) ? most : 0;
  let first = null;
  if (cap && usual.length > cap) {
    const sorted = [...usual].sort((a, b) => { const x = rank(a), y = rank(b); return y[0] - x[0] || y[1] - x[1] || y[2] - x[2]; });
    // a worked-out number never lists the project's own while the floor holds them all; others at work still sit
    const own = lim.seats.from === 'records' ? usual.filter((a) => a.from === 'project') : [];
    const keep = new Set(own.length <= FLOOR ? own : []);
    const rest = sorted.filter((a) => !keep.has(a));
    const room = keep.size ? Math.max(cap - keep.size, Math.min(rest.filter((a) => live(runsFor(a)).length).length, FLOOR - keep.size), 0) : cap;
    const got = new Set([...keep, ...rest.slice(0, room)]);
    if (got.size < usual.length) first = got;
  }
  const seatedAgents = first ? usual.filter((a) => first.has(a)) : usual;
  const listed = all.filter((a) => !seatedAgents.includes(a)).map((a) => labels.get(a.id));
  const roomOf = (a) => {
    const role = table?.get(a.name), id = a.room || biz.agents.get(a.name) || saidRoom(set.rooms?.[a.name]) || (role ? roleId(role.works) : biz.rooms ? ownRoom(a.description, biz.rooms) : suggestRoom(a.description));
    if (role && roleRooms.has(id)) roleRooms.get(id).kind ||= suggestRoom(a.description);
    return id;
  };
  // the card names the specialty (the agent) where its office is shared under another name, and its lead
  const roleRows = (agent) => { const name = found.agents.find((a) => a.id === agent)?.name, role = table?.get(name);
    return role ? [['Specialty', role.works.toLowerCase() === name.toLowerCase() ? '' : name], ['Reports to', role.reports]] : []; };

  const main = (typeof set.mainName === 'string' && set.mainName.slice(0, 40)) || 'Your main assistant';
  const persons = [{ key: MAIN, agent: MAIN, who: main, room: 'lead', does: state.tools.includes('Codex') ? 'The session you talk to' : 'The Claude Code session you talk to', tool: state.main.tools.join(' and '), stop: state.main.stop || '', state: has ? (state.main.state === 'finished' ? 'idle' : state.main.state) : 'unknown', title: '' }];
  // a second session open on this project is one more figure beside the first, so that it is seen to be there
  const sessionsOpen = has ? state.main.open || [] : [];
  sessionsOpen.slice(1).forEach((s, i) => persons.push({ key: `${MAIN}#${i + 2}`, agent: ':session', who: `${main} (${i + 2})`, room: 'lead', does: 'Another session of your main assistant, open in this project',
    state: s, title: '', tool: '', ended: false, stop: '', refused: 0, quiet: 0 }));
  const mains = setLeads(state, has, persons, MAIN, dir);
  const add = (agent, room, does, runs, label = agent, readable = has, into = persons) => {
    const on = live(runs);
    const last = runs.length ? runs.reduce((a, b) => (b.at > a.at ? b : a)) : null;
    const list = on.length ? on : [last];
    list.forEach((r, i) => into.push({
      key: list.length > 1 ? `${agent}#${r.id}` : agent, agent, who: list.length > 1 ? `${label} (${i + 1})` : label, room, does: mask(does),
      state: !readable ? 'unknown' : !on.length && state.unread ? 'unknown' : !r ? 'idle' : r.state === 'finished' ? 'idle' : r.state, title: r?.title || '', tool: r?.tool || '', ended: !!r?.ended, stop: r?.stop || '', refused: r?.refused || 0, born: r?.born, at: r?.at, quiet: r?.quietMin || 0, sess: r?.sess,
    }));
  };
  // only Claude Code's and Codex's records say anything; an agent from anywhere else is "Can't tell right now"
  for (const a of seatedAgents) add(a.id, roomOf(a), a.description, runsFor(a), labels.get(a.id), a.tool ? a.tool === 'codex' && state.tools.includes('Codex') : claude);
  // whoever is at work or silent without a seat has no desk on the floor, and is counted and listed all the same
  const unseated = [];
  for (const a of all) if (!seatedAgents.includes(a) && live(runsFor(a)).length) add(a.id, roomOf(a), a.description, live(runsFor(a)), labels.get(a.id), has, unseated);
  const fromRows = new Map(added.map((a) => [a.id, [['From', a.tool === 'others' ? 'What you wrote in business.json' : `${SOURCES[a.tool].label}, ${where(a)}`], ['Runs on', a.where || ''],
    ['Seen working', a.tool === 'codex' ? '' : a.tool === 'others' ? `No. It runs on ${a.where}, and this office cannot see it working.` : `No. This office does not read ${SOURCES[a.tool].label}'s records.`]]]));
  // helpers with no agent file sit down only while they are at work
  const known = new Set([...found.agents.map((a) => a.name), ...roles.keys()]);
  // and stay seated after an error ended their job, for as long as that job stands under Stuck
  const failedBy = new Set(work.stuck.lines.filter((l) => l.failed || /error ended its turn/.test(l.why.join())).map((l) => l.who.toLowerCase()));
  for (const [agent, runs] of [...runsOf].sort((a, b) => byName(a[0], b[0]))) {
    if (known.has(agent)) continue;
    const failed = failedBy.has(mask(agent).toLowerCase()) ? runs.filter((r) => r.stop === 'error').sort((a, b) => b.at - a.at).slice(0, 1) : [];
    const sits = live(runs).length ? live(runs) : failed;
    if (sits.length) add(agent, other, 'A helper with no agent file', sits);
  }

  // a tool seen only in the session record sits down under its own name, a desk for each of its sessions
  const seenIn = state.runs.filter((r) => r.desk && byTool(r)).sort((a, b) => byName(a.desk, b.desk) || a.born - b.born);
  seenIn.forEach((r) => {
    const same = seenIn.filter((b) => b.desk === r.desk);
    persons.push({ key: same.length > 1 ? `${r.agent}#${r.id}` : r.agent, agent: r.agent, who: same.length > 1 ? `${r.desk} (${same.indexOf(r) + 1})` : r.desk, room: other,
      does: 'Seen through the record of its actions', state: r.state, title: '', tool: r.desk, ended: false, stop: '', refused: 0, born: r.born, at: r.at, quiet: 0, step: r.step, failed: r.failed, asks: r.asks });
  });

  const cards = {}, desks = {};
  const card = (id, title, rows, extra = '') => { cards[id] = `<div class="pop-in"><h3>${esc(title)}</h3><dl>${rows.filter(([, v]) => v).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>${extra}</div>`; return id; };
  // the sign over a head; someone calmly at work has none. A finished job keeps its sign for three minutes
  // cloud sessions, as whoever started them wrote them down (cloud.mjs)
  const inCloud = hidden.has('claude') ? [] : cloudFolk(project, now);
  // a builder who names no room sits with the lead who called them in, when that lead is there
  const roomFor = (c) => saidRoom(c.room) || (biz.rooms ? ownRoom(c.job, biz.rooms) : suggestRoom(c.job));
  const calledBy = (c) => c.role === 'builder' && !c.room && inCloud.find((l) => l.name === c.lead && l.role === 'project lead' && !l.ended);
  const cloud = inCloud.map((c) => ({ key: `@cloud:${c.name}`, agent: `@cloud:${c.name}`, who: c.name,
    room: roomFor(calledBy(c) || c), does: 'A cloud session', cloud: c, state: c.state, title: c.job, tool: '', born: c.started, at: c.news, quiet: 0,
    sign: '', job: mask(sentence(c.job)), ended: !!c.ended, stop: '', refused: 0 }));
  persons.push(...cloud);

  const everyone = [...persons, ...unseated];
  for (const p of everyone) p.sign = p.cloud ? (p.state === 'waiting' ? 'need' : '') : p.asks || (p.agent === MAIN ? (p.own || state.main.asks).length : p.own?.length) ? 'need' : p.state === 'stuck' ? 'silent'
    : p.state !== 'idle' ? '' : p.stop || (p.ended && now - p.at < 180e3 ? 'done' : '');
  // whoever stands under Stuck by a ticket or their own word shows it on the floor too
  for (const p of everyone) if (!p.cloud && p.state !== 'working' && !['need', 'silent', 'error'].includes(p.sign)) {
    const x = work.stuck.lines.find((l) => [p.who, p.agent].some((n) => String(n).toLowerCase() === l.who.toLowerCase()));
    if (x) { p.held = x; p.sign = 'silent'; }
  }
  const nowWords = (p) => (p.sign === 'need' ? SIGNS.need : p.held ? 'Stuck' : p.state === 'working' ? (p.quiet ? `Quiet for ${p.quiet} min` : 'Working') : p.state === 'stuck' ? `Silent, no word for ${p.quiet} min` : p.state === 'idle' ? STOPPED[p.stop] || 'Not working' : "Can't tell right now");
  // papers on a desk: each job that ended there today, the newest last, so that it lies on top
  const dayStart = new Date(now).setHours(0, 0, 0, 0);
  const papersOf = (p) => state.runs.filter((r) => byTool(r) && r.agent === p.agent && r.ended && r.at >= dayStart).sort((a, b) => a.at - b.at).slice(-4).map((r) => ({ card: 'd:' + r.id, refused: !!r.refused, says: mask(outcome(r)) }));
  for (const p of everyone) {
    if (p.cloud) {
      const c = p.cloud;
      desks[p.key] = card('p:' + p.key, p.who, [['Role', c.title], ['The job', p.job], ['Now', c.ended ? `Ended ${clock(c.ended)}` : p.state === 'waiting' ? 'Waiting for you' : p.state === 'working' ? 'Working, by the last news' : "Can't tell right now"],
        ['In the cloud', `Started ${clock(c.started)}, last news ${clock(c.news)}`], [c.role === 'builder' ? 'Called in by' : 'Lead', c.lead], ['Plan', 'This is Claude’s cloud only. It draws on the same plan.']]);
      continue;
    }
    const job = !p.title ? '' : p.state === 'working' ? sentence(p.title) : p.state === 'stuck' ? sentence(p.title, 'stuck') : p.ended ? outcome(p) : p.stop ? `${titleWords(p.title)}: ${STOPPED[p.stop].toLowerCase()}` : titleWords(p.title);
    const step = p.agent === MAIN && !p.chat ? state.main.step : p.step;
    p.job = (p.agent === MAIN || step !== undefined) && p.state === 'working' ? (Object.hasOwn(STEPS, step) ? STEPS[step] : 'Working') : job;
    const buttons = p.agent === ':session' ? '' : `<p class="looks"><button type="button" class="answer" data-look="shuffle" data-agent="${esc(p.agent)}">Change look</button>${saved(dir, p.agent) ? `<button type="button" class="see" data-look="undo" data-agent="${esc(p.agent)}">Undo</button>` : ''}<a class="see" href="/welcome#you">Your own look</a></p>`;
    const sheets = unseated.includes(p) ? [] : papersOf(p);
    // on a phone the paper on the desk is too small to press: the card lists them too
    const listed = sheets.length ? `<dl><dt>Papers on this desk</dt></dl><ul>${sheets.map((x) => `<li data-card="${esc(x.card)}" tabindex="0" role="button">${esc(x.says)}</li>`).reverse().join('')}</ul>` : '';
    const made = card('p:' + p.key, p.who, [[p.state === 'working' || p.state === 'stuck' ? 'What is being made' : 'Last piece of work', p.state === 'working' || p.state === 'stuck' ? p.job : job],
      ['Started', (p.state === 'working' || p.state === 'stuck') && p.born ? ago(p.born, now) : ''], ['Now', nowWords(p)],
      ['Why', p.sign === 'need' ? (p.asks ? askedWords(p.tool) : ASKED[(p.own || state.main.asks)[0]] || ASKED.waiting) : p.held ? [...p.held.why, p.held.told].filter(Boolean).join('. ') : p.sign === 'silent' ? `${since(p.at, now).replace('Since', 'No word since')}.` : WHY[p.sign] || ''], ['Works in', two ? p.tool : ''], ['Helper of', mains.names.get(p.sess)], ['Failed steps', p.failed ? `${p.failed} lately` : ''], ['Room', nameOf(p.room)], ['What it does', plain(p.does).split(/(?<=[.?!])\s/)[0]], ...roleRows(p.agent), ...(fromRows.get(p.agent) || [])], listed + buttons);
    if (!unseated.includes(p)) desks[p.key] = made;
  }
  // a room opens as the list of who is in it
  for (const id of new Set(persons.map((p) => p.room))) cards['r:' + id] = `<div class="pop-in"><h3>${esc(nameOf(id))}</h3><ul>${persons.filter((p) => p.room === id).map((p) => `<li data-card="${esc('p:' + p.key)}" tabindex="0" role="button">${esc(p.who)}: ${esc(nowWords(p))}</li>`).join('')}</ul></div>`;
  card('alfred', 'Alfred', [['At the front desk', 'Alfred watches the floor. Click a person to see what they are doing.']]);

  // rooms and floor
  const ids = [...new Set(persons.map((p) => p.room))];
  // the standard rooms stand as ever; any other set is laid out for its number, in the order the rooms were named
  const usualOnly = ids.every((id) => ROOMS[id]);
  const order = [...Object.keys(ROOMS), ...(biz.rooms || []).map((r) => r.id), ...roleRooms.keys()];
  const flat = set.flat === true; // set up with ours: no room raised, both lead rooms beside the desk
  const made = usualOnly && !flat ? { rooms: place(ids) } : plan([...new Set(order.filter((id) => ids.includes(id)))].map((id) => ({
    id, name: nameOf(id), color: ROOMS[kindOfRoom(id)].color, kind: kindOfRoom(id), people: persons.filter((p) => p.room === id).length, raised: kindOfRoom(id) === 'audit' && ids.length >= 6 && !flat, ...(flat && LEADS[kindOfRoom(id)] ? { home: LEADS[kindOfRoom(id)] } : {}) })));
  // a business file numbers its rooms by their place in the list, so there the name is what a team is known by
  const teamId = (id) => (biz.rooms ? `name:${nameOf(id).toLowerCase()}` : id);
  const heads = teamFigures(dir, made.rooms.map((r) => ({ id: teamId(r.id), kind: kindOfRoom(r.id), standard: r.id === kindOfRoom(r.id) })));
  // the main lead's own figure is marked, so that only the lead is drawn with the lead's hair; others in that room dress apart
  const lookFor = (room, p) => {
    const own = saved(dir, p.agent);
    if (room !== 'lead') return own;
    return p.key === MAIN || p.key.startsWith(`${MAIN}#`) ? { ...(own || heads.get(teamId(room))), main: true } : own || BESIDE;
  };
  const rooms = made.rooms.map((r) => {
    const mine = persons.filter((p) => p.room === r.id).sort((a, b) => (a.agent === MAIN ? -1 : b.agent === MAIN ? 1 : byName(a.who, b.who)));
    // a member in state 'done' is drawn as an empty chair
    return { ...r, head: heads.get(teamId(r.id)), name: nameOf(r.id), stuck: mine.some((p) => p.state === 'stuck' || p.held), needs: mine.some((p) => p.sign === 'need'), members: mine.map((p, i) => ({ key: p.key, papers: mine.findIndex((q) => q.agent === p.agent) === i ? papersOf(p) : [], who: p.who, role: !p.cloud && p.key === p.agent && p.agent !== ':session' ? plateRole(dir, p.agent) : '', says: p.cloud ? (p.state === 'working' ? 'Working in the cloud' : p.state === 'unknown' ? "Can't tell right now" : p.state === 'waiting' ? 'Waiting for you' : 'Ended') : nowWords(p), state: p.held || p.sign === 'need' || p.sign === 'error' || p.sign === 'stopped' ? 'idle' : p.state === 'working' ? 'working' : p.state === 'idle' && !everyoneIn ? 'done' : 'idle', sign: p.sign, label: p.held ? 'Stuck' : '', look: lookFor(r.id, p), ...(p.cloud ? { cloud: true, senior: p.cloud.crown, ...(p.cloud.title ? { role: p.cloud.title } : {}) } : {}), ...(p.state === 'unknown' ? { unsure: true } : {}), tag: p.state === 'working' ? tagWords(p.title) : p.state === 'stuck' ? 'Silent' : p.state === 'idle' ? 'Idle' : p.state === 'waiting' ? 'Waiting for you' : "Can't tell" })) };
  });
  const row = (p) => ({ who: p.who, what: p.job || (p.state === 'stuck' ? 'Silent' : 'Working'), tail: p.quiet ? `${p.state === 'stuck' ? 'no word' : 'quiet'} ${p.quiet} min` : p.born ? ago(p.born, now).replace(' ago', '') : '', card: 'p:' + p.key });
  const running = everyone.filter((p) => p.state === 'working' && p.sign !== 'need').map(row);
  const silent = everyone.filter((p) => p.state === 'stuck').map(row);
  const unsure = persons.filter((p) => p.state === 'unknown').map((p) => (p.agent === MAIN && !p.chat ? 'your main assistant' : p.who)), unknown = unsure.length;
  // which ones, so that the person knows where to look
  const which = unsure.slice(0, 2).join(' and ') + (unknown > 2 ? ` and ${unknown - 2} more` : '');
  const midnight = new Date(now).setHours(0, 0, 0, 0);
  const today = state.runs.filter(byTool).filter((r) => r.ended && r.at >= midnight).sort((a, b) => b.at - a.at);
  const stuck = silent;
  const done = today.map((r) => {
    const what = outcome(r);
    return { who: r.agent, what, at: clock(r.at), card: card('d:' + r.id, r.agent, [['The job', r.title ? titleWords(r.title) : 'A job with no title'], ['State', `Ended ${clock(r.at)}, ${ended(r)}`], ['Done in', two ? r.tool : '']]) };
  });
  // a line from the notes opens as a card that says where it is written
  const lineCard = (x) => card(`w:${x.source}`, x.text, x.ticket ? taskRows(x) : [['Who', x.who], ['Kind of work', x.kind], ['Why', x.why.join('. ')], ['Since', x.told?.slice(6)], ['Written in', x.source]]);
  const stopped = stoppedToday(project, now)?.map((s, i) => ({ what: s.what, at: clock(s.ms), card: card('s:' + i, 'Stopped by a rule', [['Why', s.what], ['When', clock(s.ms)]]) })) ?? null;
  const asks = state.main.asks;
  const needs = [...mains.askers(asks).map(({ a, p }) => ({ what: ASKED[a] || ASKED.waiting, card: 'p:' + (p?.key || MAIN), where: a === 'codex-question' ? 'Codex' : 'Claude Code' })),
    ...persons.filter((p) => p.asks).map((p) => ({ what: askedWords(p.tool), card: 'p:' + p.key, where: p.tool })),
    ...cloud.filter((p) => p.state === 'waiting').map((p) => ({ what: `${p.who} is waiting for you`, card: 'p:' + p.key, where: 'Claude’s cloud' })),
    ...work.needs.lines.filter((n) => n.note).map((n) => ({ what: n.text, card: lineCard(n), where: n.file, note: true }))];

  const night = new Date(now).getHours() < 6 || new Date(now).getHours() >= 20;
  // the floor is marked down while anyone is stuck or anything stands stuck or failed
  const mood = work.stuck.lines.length || everyone.some((p) => p.state === 'stuck' || p.held) ? 'down' : 'calm';
  const floor = drawFloor({ deskRole: flat ? 'Front desk' : '', rooms: rooms.map((r) => ({ ...r, name: mask(r.name), members: r.members.map((m) => ({ ...m, who: mask(m.who), says: mask(m.says), tag: mask(m.tag) })) })), paths: made.paths, night, mood, asks: Math.min(99, needs.length), counts: { running: running.length, done: done.length }, built: now });
  // Alfred when a chat gets full: his card and his bubble (full.mjs)
  if (!hidden.has('claude')) try { tellFull({ project, home, now, cards, floor, esc }); } catch {}

  // one paper airplane for each order, in its sender's colour: the team's colour comes from the rooms
  const PL = globalThis.OfficePlanes, leads = /\b(lead|senior)\b/i;
  const orders = hidden.has('claude') ? [] : PL.orders({ fs, path, stamps, dir: recordsDir(project, home), now }).map(({ starts, ...o }) => {
    if (!o.from) return { ...o, colour: PL.BLUE };
    const a = mine.find((x) => x.id === o.from.agent), id = persons.find((p) => p.agent === o.from.agent)?.room || (a ? roomOf(a) : other);
    const lead = starts || id === 'lead' || leads.test(`${o.from.agent} ${table?.get(a?.name)?.works || ''}`);
    return { ...o, colour: lead ? PL.YELLOW : ROOMS[kindOfRoom(id)].color };
  });

  // a job that failed and stands under Stuck is not passed over by saying that nothing waits
  // something that would say who is at work cannot be read: "nobody" is then not known
  const blind = !!(state.unread || inCloud.unread || inCloud.tooBig || found.unread || work.unread);
  const failedJobs = work.stuck.lines.filter((l) => l.failed && !l.ticket).length;
  const said = !has && !needs.length && !failedJobs ? (blind ? "Can't tell right now." : `Nothing waits for you.${running.length === 1 ? ' 1 agent working.' : running.length ? ` ${running.length} agents working.` : ''}`) : `${needs.length ? `${needs.length} ${needs.length === 1 ? 'thing waits' : 'things wait'} for you. ` : failedJobs ? `${failedJobs} ${failedJobs === 1 ? 'job' : 'jobs'} failed. ` : blind ? "Can't tell whether anything waits for you. " : 'Nothing waits for you. '}${sessionsOpen.length > 1 ? `${sessionsOpen.length} sessions of your main assistant are open. ` : ''}${running.length === 1 ? '1 agent working.' : running.length ? `${running.length} agents working.` : blind ? "Can't tell who is working right now." : 'No agents working.'}${unknown ? ` Can't tell about ${which} right now.` : ''}`;
  const shape = (k, label) => `<span class="s ${k}" role="img" aria-label="${label}"></span>`;
  const li = (mark, label, x) => `<li class="row" data-card="${esc(x.card)}" tabindex="0" role="button">${shape(mark, label)}<b>${esc(x.who)}</b><span class="job">${esc(x.what)}</span>${x.tail ? `<span class="meta age">${esc(x.tail)}</span>` : ''}</li>`;
  const more = (n, k) => (n > lim.lines ? `<button type="button" class="see more" data-list="${k}">All ${n}</button>` : '');
  const sec = (title, big, body, p) => `<section class="sec" data-p="${p}"><div class="head"><h2>${title}</h2><span class="big">${big}</span></div>${body}</section>`;
  const paper = needs.length && show('needs') ? `<section class="paper" data-p="1" id="needs"><h2>${shape('need', 'Needs you')}Needs you</h2><p class="count"><b>${needs.length}</b><span>${needs.length === 1 ? (needs[0].note ? 'thing waits' : 'question waits') : needs.some((n) => n.note) ? 'things wait' : 'questions wait'} for you</span></p><p class="item" data-card="${esc(needs[0].card)}" tabindex="0" role="button">${esc(needs[0].what)}</p><div class="foot"><span>${needs[0].note ? 'It is written' : 'Answer it'} in ${esc(needs[0].where)}.</span>${needs.length > 1 ? `<button type="button" class="see" data-list="needs">All ${needs.length}</button>` : `<button type="button" class="see" data-open data-card="${esc(needs[0].card)}">Open it</button>`}</div></section>` : '';
  const parts = panelParts({ work, used, show, needsCount: needs.length, blind, esc, ago, now, sec, li, lineCard })(lim.lines);
  const secs = [];
  if (parts.needs) secs.push(parts.needs);
  if (!has) secs.push(sec(blind ? "Can't tell right now" : 'No records yet', '', '<p class="meta">Claude Code has no records for this project yet. Once it has run here, the desks light up.</p>', 0));
  if (found.unread) secs.push(sec('Your agents', "Can't tell", '<p class="meta">Some agent files cannot be read right now. Check that you may open .claude/agents here and in your home folder.</p>', 0));
  else if (!found.agents.length && !extras.length) secs.push(sec('Your agents', 'None yet', '<p class="meta">No agent files in this project or your home folder. Add one in .claude/agents and it takes a desk.</p>', 0));
  // trouble goes above the long lists, so that it is seen without scrolling; an empty section of it keeps its old place
  const top = secs.length, trouble = [];
  if (parts.plan) secs.push(parts.plan, parts.doing);
  if (has && show('running')) {
    secs.push(sec('Running now', running.length ? `${running.length} working` : blind ? "Can't tell" : 'Quiet', (running.length ? `<ul>${running.slice(0, lim.lines).map((x) => li('work', 'Working', x)).join('')}</ul>${more(running.length, 'running')}` : blind ? '<p class="meta">Some records cannot be read right now.</p>' : '<p class="meta">No agent is working right now.</p>') + (unknown ? `<p class="meta">Can't tell about ${esc(which)}: no record of ${unknown === 1 ? 'it' : 'them'} can be read now. Look in the tool it runs in.</p>` : ''), 2));
  }
  if (parts.planned) secs.push(parts.planned);
  if (parts.stuck) (work.stuck.total ? trouble : secs).push(parts.stuck);
  // the silent stand under Stuck; an office without tickets has no such panel and names them here, never in both
  else if (has && show('silent')) {
    (stuck.length ? trouble : secs).push(sec('Silent', stuck.length || (blind ? "Can't tell" : 'None'), stuck.length ? `<ul>${stuck.slice(0, lim.lines).map((x) => li('stuck', 'Silent', x)).join('')}</ul>${more(stuck.length, 'stuck')}` : blind ? '<p class="meta">Some records cannot be read right now.</p>' : '<p class="meta">Nobody has gone quiet. An agent that sends no word for a while shows here.</p>', 3));
  }
  const halted = persons.filter((p) => p.sign === 'error' || p.sign === 'stopped').map((p) => ({ who: p.who, what: SIGNS[p.sign], sign: p.sign, card: 'p:' + p.key }));
  if (has && halted.length) trouble.push(`<section class="sec" data-p="stopped"><div class="head"><h2>Stopped agents</h2><span class="big">${halted.length}</span></div><ul>${halted.map((x) => li(x.sign === 'error' ? 'error' : 'halt', x.what, x)).join('')}</ul></section>`);
  if (inCloud.tooBig) trouble.push(sec('Cloud sessions', '', '<p class="meta">The file of cloud sessions is over 4 MB, so none of them is shown. Remove .office/cloud.jsonl to start it anew.</p>', 3));
  if (inCloud.unread) trouble.push(sec('Cloud sessions', "Can't tell", inCloud.damaged ? '<p class="meta">.office/cloud.jsonl is damaged, so what was written there cannot all be read. Remove the file to start it anew.</p>' : '<p class="meta">The file of cloud sessions cannot be read right now.</p>', 3));
  secs.splice(top, 0, ...trouble);
  if (parts.spend) secs.push(parts.spend);
  if (parts.finished) secs.push(parts.finished);
  const shut = !work.tickets && ['tickets', '.scratch'].some((d) => { try { fs.readdirSync(path.join(project, d)); return false; } catch (e) { return e.code !== 'ENOENT' && e.code !== 'ENOTDIR'; } });
  if (shut && show('running')) secs.push('<p class="meta pk-none">Your tickets cannot be read right now.</p>');
  else if (!work.tickets && show('running')) secs.push('<p class="meta pk-none">No tickets yet. A ticket is one small file for one piece of work, such as tickets/01-price-page.md; planned work shows here once there is one.</p>');
  if (!show('listed')) { /* the business file hides it */ }
  else if (first && lim.seats.from === 'records') secs.push(sec('Listed, not seated', listed.length, `<p class="meta">${all.length} agents found. ${seatedAgents.length} are seated: ${seatedAgents.length > most ? `this project's own are all kept at a desk, though only about ${most} are at work at once on a busy day here.` : 'about as many as are at work at once on a busy day here.'}</p><p class="names">${listed.slice(0, 8).map(esc).join(', ')}${listed.length > 8 ? ` and ${listed.length - 8} more` : ''}</p><p class="looks"><button type="button" class="answer" data-seat="all">Seat everyone</button><button type="button" class="see" data-list="listed">All ${listed.length}</button></p>`, 4));
  else if (first) secs.push(sec('Listed, not seated', listed.length, `<p class="meta">${all.length} agents found. ${seatedAgents.length} are seated: your business file seats at most ${most}.</p><p class="names">${listed.slice(0, 8).map(esc).join(', ')}${listed.length > 8 ? ` and ${listed.length - 8} more` : ''}</p><button type="button" class="see more" data-list="listed">All ${listed.length}</button>`, 4));
  else if (listed.length) secs.push(sec('Listed, not seated', listed.length, `<p class="meta">${all.length} agents found. ${seatedAgents.length} are seated: this project's own, and any that worked here in the last ${lim.seen} days.</p><p class="names">${listed.slice(0, 8).map(esc).join(', ')}${listed.length > 8 ? ` and ${listed.length - 8} more` : ''}</p><p class="looks"><button type="button" class="answer" data-seat="all">Seat everyone</button><button type="button" class="see" data-list="listed">All ${listed.length}</button></p>`, 4));
  else if (crowd && set.seatAll && unusual) secs.push(sec('Seats', all.length, '<p class="meta">Everyone is seated.</p><button type="button" class="see more" data-seat="recent">Seat only the usual ones</button>', 4));
  if (fromElsewhere) {
    const places = new Set(all.map((a) => a.tool || 'claude')).size;
    secs.push(sec('Your agents', all.length, `<p class="meta">From ${places === 1 ? '1 place' : `${places} places`}.${hidden.size ? ` ${hidden.size} hidden.` : ''}</p><button type="button" class="see more" data-card="sources">Where your agents come from</button>`, 5));
    cards.sources = sourceList({ found, theirs, others: biz.others, hidden });
  }
  cards.limits = limitsList(lim, (a) => labels.get(a) || roleOf.get(a) && labels.get(roleOf.get(a)) || a, reading);
  const broken = found.broken.length ? `<p class="meta">${found.broken.length === 1 ? '1 agent file has' : `${found.broken.length} agent files have`} no readable header and ${found.broken.length === 1 ? 'is' : 'are'} left out.</p>` : '';
  // a link that leads out of the project is read like any file, and said
  const away = linkedOut(project), through = [away.files && !hidden.has('claude') ? `${away.files} agent ${away.files === 1 ? 'file' : 'files'}` : '', away.rules ? 'the .rulestop folder' : ''].filter(Boolean).join(' and ');
  const links = through ? `<p class="meta">Read through a link that leads out of this project: ${through}.</p>` : '';
  if (biz.wrong.length) secs.unshift(sec('Your business file', `${biz.wrong.length} to fix`, biz.wrong.slice(0, 12).map((w) => `<p class="meta">${esc(w)}</p>`).join('') + (biz.wrong.length > 12 ? `<p class="meta">And ${biz.wrong.length - 12} more.</p>` : ''), 1));
  secs.unshift(...newcomers(project, home));
  // the new list opens from one quiet line under the panels, not a panel of its own
  const slab = paper + (secs.length ? `<div class="panels"><div class="panels-in">${secs.join('')}${broken}${links}<button type="button" class="see more" data-card="limits">Your limits</button><button type="button" class="see more" data-sky style="margin-left:16px">The sky</button></div></div>` : '<button type="button" class="see more" data-card="limits">Your limits</button><button type="button" class="see more" data-sky style="margin-left:16px">The sky</button>');
  const block = (cls, p, list, none, some, label, key) => `<div class="${cls}" data-p="${p}"><p class="count2"><span class="big">${list.length || 'None'}</span><span class="meta">${list.length === 1 ? some[0] : list.length ? some[1] : none}</span></p>${list[0] ? `<p class="latest" title="${esc(list[0].what)}">Latest: ${esc(list[0].what)}</p><button type="button" class="see" data-list="${key}">See all</button>` : key === 'done' ? '<p class="latest">An agent’s job shows here once it ends.</p>' : ''}</div>`;
  const strip = (has && show('done') && (done.length || !state.unread) ? block('done', 6, done, 'agent jobs finished yet today', ['agent job finished today', 'agent jobs finished today'], 'Done today', 'done') : '')
    + (stopped && work.have.rules && show('stopped') ? block('done stopped', 7, stopped, 'stopped by a rule today', ['action stopped by a rule today', 'actions stopped by a rule today'], 'Stopped today', 'stopped') : '') + parts.strip;

  // what rings: each question and each stuck or failed piece of work, once, under a name that stays the same while it lasts.
  // at is null where nothing says when it began.
  const events = [
    ...mains.askers(asks).map(({ a, p, mark = '' }) => ({ id: `need:main:${a}${mark}`, type: 'need', text: ASKED[a] || ASKED.waiting, who: a === 'codex-question' ? 'Codex' : p?.who || 'Claude Code', at: null, card: 'p:' + (p?.key || MAIN) })),
    ...mains.hellos,
    ...persons.filter((p) => p.asks).map((p) => ({ id: `need:${p.agent}:${p.born || 0}`, type: 'need', text: askedWords(p.tool), who: p.who, at: p.at || null, card: 'p:' + p.key })),
    ...work.needs.lines.filter((n) => n.note).map((n) => ({ id: `need:note:${n.file}:${n.text}`, type: 'need', text: n.text, who: n.who, at: null, card: lineCard(n) })),
    ...everyone.filter((p) => p.state === 'stuck').map((p) => ({ id: `stuck:${p.agent}:${p.born || 0}`, type: 'stuck', text: p.job || 'Silent', who: p.who, at: p.at || null, card: 'p:' + p.key })),
    ...work.stuck.lines.filter((x) => x.ticket || x.failed || x.tell).map((x) => ({ id: `stuck:work:${x.id}`, type: 'stuck', text: x.text, who: x.who, at: x.since, card: lineCard(x) })),
  ];

  return {
    name: mask(name), orders, said, blind, boss: "Can't tell right now.", clock: clock(now), built: new Date(now).toISOString(), needs: needs.length, events: maskDeep(events), slab, strip,
    ...dress({ slab, strip }, { project, ...layout, work }),
    floor: { key: crypto.createHash('sha1').update(floor.svg + floor.tags + floor.css).digest('hex').slice(0, 12), ...floor },
    cards, desks, lists: maskDeep({ running, stuck, done, stopped: stopped || [], listed: listed.map((n) => ({ who: n, what: '' })), needs: needs.map(({ what, card }) => ({ what, card })) }),
    // plain facts, for the tests and for whatever draws the office next
    facts: { found: all.length, seated: seatedAgents.length, listed: listed.map(mask), rooms: rooms.map((r) => ({ id: r.id, head: r.head, gx: r.gx, gy: r.gy, raised: r.raised, members: r.members.map((m) => m.key) })), people: persons.map(({ key, state, job, room }) => ({ key, state, job: mask(job), room })) },
  };
}
