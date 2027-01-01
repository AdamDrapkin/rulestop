// The welcome: what happens between the first /office and the office. Until the person says yes, no agent file and no
// record is opened: every function that reads them is behind `state().read`. A sentence typed on the page goes to the
// Claude session that is waiting for it, and only a look or a room from the office's own lists is taken back from it.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
import { findAgents, agentFiles } from './finder.mjs';
import { findOthers } from './others.mjs';
import { readState } from './readers/index.mjs';
import { ROOMS, suggestRoom, ownRoom } from './rooms.mjs';
import { business } from './business.mjs';
import { HEADS, BESIDE, standing, CLIPS } from './people.mjs';
import { LISTS, unlike, setRole, set, same, drop, shuffle, undo, saved, OWNER_PARTS, ownerLook, ownerAnswered, setOwner } from './looks.mjs';
import { officeDir, settings, change, write } from './store.mjs';
import { keptKey, saidYes, sayYes, agreed } from './yes.mjs';
import { phoneOf, privateOf } from './phone.mjs';
import { claudeAgents, recordsDir, promise, otherFiles } from './reads.mjs';
import { TOOLS } from './others.mjs';
import { KINDS, addCards } from './records.mjs';
import { suggest, trades } from './suggest.mjs';
import { drawFloor } from './towers.mjs';
import { ICON } from './page.mjs';
import { place } from './rooms.mjs';
import { OURS, LEAD, plan, put } from './ours.mjs';

// The floor seen behind the card before anyone is shown: the usual rooms, empty. Nothing of the person's is read for it.
const empty = () => { const f = drawFloor({ rooms: place(Object.keys(ROOMS).filter((id) => id !== 'audit')).map((r) => ({ ...r, stuck: false, members: [] })) }); return { key: 'empty', ...f }; };
// what has to be known before the yes, on the card itself; the whole of it is one click away (reads.mjs)
export const SHORT = 'What is read: your agent files, your coding tool\u2019s records of this project (they hold your conversation) and its list of open sessions, your project notes, the STATE file on its git branches and plugin settings. Nothing is sent over the internet unless you switch on the weather or alerts on your phone; Claude Code sees what you type here. To remove it, delete the .office folder.';

const STEPS = ['hello', 'ask', 'work', 'see', 'team', 'office', 'done'];
// The yes itself is kept outside the project (yes.mjs): without it, what .office says of a finished welcome counts for nothing
export function state(project) {
  const o = settings(project).onboard, step = STEPS.includes(o?.step) ? o.step : 'hello';
  if (saidYes(project)) return { step, read: o?.read === true };
  return { step: step === 'hello' ? 'hello' : 'ask', read: false };
}
// what .office turns on and the yes will bring back, to be said before it
function comesOn(project) {
  const phone = agreed(project, 'phone') ? '' : phoneOf(project), at = agreed(project, 'private') ? '' : privateOf(project), sky = settings(project).sky;
  return [
    ...phone ? [`Your phone: the office opens to a phone under the name ${phone}.`] : [],
    ...at ? [`Your private network: the office listens on ${at} as well.`] : [],
    ...!agreed(project, 'weather') && sky?.answer === 'yes' && sky.on?.weather === true ? ['The weather: your rounded place is sent to the US National Weather Service every 15 minutes.'] : [],
    ...phone || at ? ['The address for your phone holds a new key: after your yes, get the new one.'] : [],
  ];
}
const go = (project, patch) => change(project, { onboard: { ...state(project), ...patch } });
export const again = (project) => go(project, { step: 'hello', read: false });

// the second key: for the session's script, never given to the page
export const talkKey = (project) => keptKey(project, 'talk-key');

// what "Show me the files first" shows: names from the folders, nothing opened
export function filesToRead(project, home) {
  const agents = [], p = fs.realpathSync(project);
  for (const [from, root] of [['this project', p], ['your home folder', home]]) {
    const dir = claudeAgents(root);
    for (const f of agentFiles(dir)) agents.push(`${from}: ${path.relative(dir, f)}`);
  }
  const seen = new Set();
  for (const tool of TOOLS) for (const [from, root, sub] of [['this project', p, tool.project], ['your home folder', home, tool.home]]) {
    const dir = path.join(root, sub);
    if (seen.has(dir) || !fs.existsSync(dir)) continue;
    seen.add(dir);
    const walk = (d, depth) => { let l; try { l = fs.readdirSync(d, { withFileTypes: true }); } catch { return; }
      for (const e of l.sort((a, b) => a.name.localeCompare(b.name))) { const f = path.join(d, e.name); if (e.isDirectory()) { if (tool.deep && depth < 3) walk(f, depth + 1); } else if (tool.ext.test(e.name)) agents.push(`${from}, ${tool.label}: ${path.relative(dir, f)}`); } };
    walk(dir, 0);
  }
  return { more: agents.length - 200, records: recordsDir(p, home), shown: agents.slice(0, 200), also: otherFiles(p, home) };
}

// a look that fits the job: the clothes from the words of the file, the rest from a fingerprint of them
const JOBS = [
  [/invoic|money|budget|account|billing|bookkeep|pric/, { cloth: 'waistcoat', glasses: true }],
  [/review|check|test|audit|inspect|verif/, { cloth: 'coat', glasses: true }],
  [/pipe|plumb|repair|install|boiler|drain|stock|ship|parcel|order|warehouse|parts/, { cloth: 'dungarees' }],
  [/customer|phone|call|support|enquir|complaint/, { cloth: 'shirt', grin: true }],
  [/design|photo|brand|picture/, { cloth: 'scarf' }],
  [/writ|copy|email|post|listing|repl|blog|content/, { cloth: 'cardigan', pencil: true }],
  [/plan|schedul|dispatch|book|rota/, { cloth: 'lanyard' }],
  [/code|build|site|deploy|develop|software|program|bug/, { cloth: 'hoodie', pencil: true }],
];
export function fit(name, description) {
  const d = String(description || '').toLowerCase();
  let best = { cloth: 'roll' }, at = Infinity;
  for (const [re, parts] of JOBS) { const i = d.search(re); if (i >= 0 && i < at) { best = parts; at = i; } }
  const h = createHash('sha1').update(name + '\n' + d).digest();
  return unlike({ skin: LISTS.skin[h[0] % LISTS.skin.length], hair: LISTS.hair[h[1] % 7], style: LISTS.style[h[2] % 8], glasses: false, pencil: false, grin: false, ...best }, h[3]);
}

const KIND = 'I can only change a look or a room from my own lists, so I left things as they were. Try saying it another way, or use the lists.';
// Claude's answer is taken only when it is exactly one look or one room, every value from the office's own lists
export function accept(text) {
  let a; try { a = JSON.parse(text); } catch { return null; }
  const plain = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
  if (!plain(a) || Object.keys(a).length !== 1) return null;
  if (Object.hasOwn(a, 'room')) return typeof a.room === 'string' && Object.hasOwn(ROOMS, a.room) ? { room: a.room } : null;
  if (!Object.hasOwn(a, 'look') || !plain(a.look)) return null;
  const parts = Object.entries(a.look);
  return parts.length && parts.every(([k, v]) => Object.hasOwn(LISTS, k) && LISTS[k].includes(v)) ? { look: a.look } : null;
}

export function welcome({ project, home, look, past }) {
  const queue = [];
  let shown = false, complete = null;
  let waiter = null, asked = null, heard = 0, note = null, seq = 0, nextId = 0, undoable = null;
  const say = (text, more = {}) => { note = { seq: ++seq, text, ...more }; };
  const listening = () => !!waiter || Date.now() - heard < 4000 || (!!asked && Date.now() - asked.at < 90000);
  const everyone = () => [...findAgents(project, home).agents, ...findOthers(project, home).agents];
  // the business file's own rooms where it names some, as the office itself seats them
  const biz = () => business(project, everyone().map((a) => a.name));
  const roomList = (b = biz()) => b.rooms || Object.entries(ROOMS).map(([id, r]) => ({ id, name: r.name }));
  const kindOfRoom = (id) => (ROOMS[id] ? id : biz().rooms?.find((r) => r.id === id)?.kind || 'helping');
  const roomName = (id) => roomList().find((r) => r.id === id)?.name;
  const roomOf = (a, b = biz()) => {
    const set = settings(project).rooms?.[a.name], said = roomList(b).find((r) => r.id === set || r.name === set)?.id;
    return b.agents.get(a.name) || said || (b.rooms ? ownRoom(a.description, b.rooms) : suggestRoom(a.description));
  };
  const dir = () => officeDir(project);
  // our lead's name and look for the main assistant, only where the person has given it neither
  function nameLead() {
    if (settings(project).mainName === LEAD.name) return 'already';
    if (settings(project).mainName || saved(dir(), ':main')) return 'left';
    set(dir(), ':main', LEAD.look, []);
    setRole(dir(), ':main', LEAD.role);
    change(project, { mainName: LEAD.name });
    return 'named';
  }
  function plainLead() {
    if (settings(project).mainName !== LEAD.name) return;
    // a look the person changed after ours is theirs and stays; only the plate's role and our name go
    const theirs = saved(dir(), ':main') && !same(dir(), ':main', LEAD.look);
    if (theirs) setRole(dir(), ':main', ''); else drop(dir(), ':main');
    change(project, { mainName: undefined });
    if (complete) complete.lead = theirs ? 'kept' : 'back';
  }
  const taken = () => [...everyone().map((a) => a.name), ...biz().others.map((a) => a.name)];
  // the figure of the team each one sits in, so that changing one part leaves the rest as the office draws it
  const heads = () => new Map(look().facts.rooms.flatMap((r) => r.members.map((k) => [k.split('#')[0], r.head])));
  // an agent starts from its room's figure, but never from the lead's own
  const headOf = (a, all = heads()) => { const h = all.get(a.id) || HEADS[kindOfRoom(roomOf(a))]; return h.style === 'swept' && h.cloth === 'roll' ? BESIDE : h; };

  // each agent gets their figure when first shown, and keeps it: in every step, and in the office afterwards
  const dress = () => { const all = heads(); for (const a of everyone()) if (!saved(dir(), a.id)) set(dir(), a.id, headOf(a, all), Object.entries(fit(a.name, a.description))); };

  function deliver() {
    if (!waiter || !queue.length) return;
    const send = waiter; waiter = null; heard = Date.now();
    asked = { ...queue.shift(), at: Date.now() };
    send({ ...asked.send, id: asked.id });
  }
  function ask(kind, agent, words) {
    if (!listening()) return say('No Claude session is listening. Go to Claude Code and type /office, or use the lists here.');
    if (queue.length >= 5) return say('One moment, I am still on the last one.');
    const a = agent && everyone().find((x) => x.id === agent);
    const send = kind === 'job' ? { kind } : { kind, agent: a.name, fileSays: a.description, words, rooms: Object.keys(ROOMS), parts: LISTS };
    queue.push({ id: ++nextId, kind, agent: a?.id, send });
    say(kind === 'job' ? 'I have asked Claude to start one small job. The lamp comes on when the record shows it.' : 'I have passed that to Claude.');
    deliver();
  }
  // a look or a room put in place, and what would take it back
  function apply(a, got) {
    if (got.room) {
      const rooms = { ...settings(project).rooms }, was = rooms[a.name] ?? null;
      change(project, { rooms: { ...rooms, [a.name]: got.room } });
      return { agent: a.id, what: 'room', was };
    }
    set(dir(), a.id, headOf(a), Object.entries(got.look));
    return { agent: a.id, what: 'look' };
  }
  function takeBack() {
    const a = undoable && everyone().find((x) => x.id === undoable.agent);
    if (!a) return;
    if (undoable.what === 'look') undo(dir(), a.id);
    else {
      const rooms = { ...settings(project).rooms };
      if (undoable.was === null) delete rooms[a.name]; else rooms[a.name] = undoable.was;
      change(project, { rooms });
    }
    undoable = null;
    say('Undone.');
  }
  const keep = (a, text) => say(`${a.name}: ${text}. Keep it?`, { keep: true, agent: a.id });

  return {
    // the session's script waits here; it gets one request from the page, or word that the welcome is over
    wait(send, onClose) {
      if (waiter) waiter({ replaced: true });
      waiter = null; heard = Date.now();
      if (state(project).step === 'done') return send({ done: true });
      waiter = send;
      onClose(() => { if (waiter === send) { waiter = null; heard = 0; } });
      deliver();
    },
    answer(id, text) {
      heard = Date.now();
      if (!asked || asked.id !== id) return false;
      const was = asked; asked = null;
      if (was.kind === 'job') { say(/"started"\s*:\s*true/.test(text) ? 'Claude has started that job.' : 'Claude did not start a job.'); return true; }
      const got = accept(text), a = got && everyone().find((x) => x.id === was.agent);
      if (!a) { say(KIND); return true; }
      undoable = apply(a, got);
      keep(a, got.room ? 'moved to ' + roomName(got.room) : 'a new look');
      return true;
    },
    // one thing the person pressed on the welcome page; false: it cannot be done
    act(b) {
      const s = state(project);
      if (b.a === 'next') return void (s.step === 'hello' && go(project, { step: 'ask' }));
      if (b.a === 'files') return { files: filesToRead(project, home) };
      // the owner's own figure: nothing of the project is read for it, so it needs no yes
      if (b.a === 'you') return setOwner(dir(), b) ? undefined : false;
      // a welcome that .office holds as finished stays so: the yes goes straight back to the office
      const finished = settings(project).onboard?.step === 'done';
      if (b.a === 'no') return void (finished && !saidYes(project) ? null : go(project, { step: 'ask', read: false }));
      if (b.a === 'yes') { const back = finished && !saidYes(project); sayYes(project); go(project, { step: back ? 'done' : 'work', read: true }); note = null; if (back && waiter) { waiter({ done: true }); waiter = null; } return void past(); }
      if (b.a === 'again') { note = undoable = complete = null; shown = false; return void again(project); }
      if (!s.read) return false;
      // what they work on, then what they want to see; each may be left out
      if (b.a === 'work') {
        if (s.step !== 'work') return false;
        const work = typeof b.work === 'string' ? b.work.trim().slice(0, 200) : '';
        change(project, { records: { work, kind: suggest({ work, kind: b.kind }).kind } });
        return void go(project, { step: 'see' });
      }
      if (b.a === 'see') { if (s.step !== 'see') return false; addCards(project, b.cards); return void go(project, { step: 'team' }); }
      if (b.a === 'done') { note = null; change(project, { officeOpened: Date.now() }); go(project, { step: 'done' }); if (waiter) waiter({ done: true }); waiter = null; return; }
      if (b.a === 'job') return void ask('job');
      if (b.a === 'seat') return void change(project, { seatAll: b.all === true });
      if (b.a === 'keep') { undoable = null; return void say('Kept.'); }
      if (b.a === 'takeback') return void takeBack();
      if (b.a === 'open') {
        dress();
        // the rooms shown were agreed to, so these are not asked about again
        change(project, { roomsSeen: [...new Set([...[settings(project).roomsSeen].flat().filter(Boolean), ...everyone().map((a) => a.name)])] });
        note = null;
        return void go(project, { step: 'office' });
      }
      // our own agents: the first press says what would be written, the second writes it
      if (b.a === 'ours-show') { if (s.step !== 'team') return false; shown = true; return { ours: plan(project, taken()) }; }
      if (b.a === 'ours-put') {
        if (!Array.isArray(b.names) || !b.names.every((n) => typeof n === 'string' && Object.hasOwn(OURS, n))) return false;
        if (complete && !shown) return; // another tab has written them: the answer's view says it is done
        if (s.step !== 'team' || !shown) return false;
        const got = put(project, taken(), b.names);
        if (!got.written.length) return { ours: got };
        shown = false;
        const rooms = { ...settings(project).rooms };
        for (const { key, name } of got.written) {
          if (!saved(dir(), name)) set(dir(), name, OURS[key].look, []);
          setRole(dir(), name, OURS[key].role);
          rooms[name] = OURS[key].room;
        }
        const ours = { ...settings(project).ours, ...Object.fromEntries(got.written.map((x) => [x.name, x.key])) };
        change(project, { rooms, ours, flat: true }); // ours: no room stands raised, and the lead's is beside the desk
        complete = { lead: nameLead(), written: got.written.map((x) => ({ name: x.name, role: x.role, file: x.file })), left: got.left.map((x) => ({ name: x.name, why: x.why })) };
        return;
      }
      if (b.a === 'plain-lead') return void plainLead();
      const a = everyone().find((x) => x.id === b.agent);
      if (!a) return false;
      if (b.a === 'move') { if (!roomName(b.room)) return false; undoable = apply(a, { room: b.room }); return void say(`${a.name} now sits in ${roomName(b.room)}.`); }
      if (b.a === 'part') {
        if (!Object.hasOwn(LISTS, b.part)) return false;
        const value = LISTS[b.part].find((v) => String(v) === String(b.value));
        if (value === undefined) return false;
        undoable = apply(a, { look: { [b.part]: value } });
        return void keep(a, 'changed');
      }
      if (b.a === 'surprise') { shuffle(dir(), a.id); undoable = { agent: a.id, what: 'look' }; return void keep(a, 'a surprise'); }
      if (b.a === 'claude') return void ask('look', a.id, '');
      if (b.a === 'say') {
        const words = typeof b.words === 'string' ? b.words.trim().slice(0, 500) : '';
        return words ? void ask('look', a.id, words) : false;
      }
      return false;
    },
    // what the page shows. Before a yes this holds nothing about the project.
    view() {
      const s = state(project), out = { ...s, listening: listening(), note, ground: empty(), ...(s.step === 'ask' ? { short: SHORT, promise: promise(), ...comesOn(project).length ? { comes: comesOn(project) } : {} } : {}),
        you: { answered: ownerAnswered(dir()), look: ownerLook(dir()) }, youParts: Object.fromEntries(OWNER_PARTS.map((k) => [k, LISTS[k]])) };
      if (!s.read) return out;
      if (settings(project).mainName === LEAD.name) out.ourLead = true;
      if (s.step === 'work') out.trades = trades();
      if (s.step === 'see') Object.assign(out, { suggest: suggest(settings(project).records), kinds: Object.entries(KINDS) });
      if (s.step === 'team') dress();
      const d = look(), found = findAgents(project, home), all = [...found.agents, ...findOthers(project, home).agents];
      const sits = new Set(d.facts.people.map((p) => p.key.split('#')[0]));
      const n = all.length, seated = all.filter((a) => sits.has(a.id)).length;
      let sentence = n ? `I found ${n} ${n === 1 ? 'agent' : 'agents'} besides your main assistant.` : '';
      if (n > seated) {
        const seen = readState({ project, home, now: Date.now(), limitsOf: () => ({ quiet: 5, stuck: 20 }), folders: new Map() }).seen;
        const worked = found.agents.filter((a) => (seen.get(a.name) || 0) > Date.now() - 30 * 864e5).length;
        sentence += ` ${worked} worked here in the last 30 days. I'll seat ${seated} and list the other ${n - seated}.`;
      }
      const said = biz();
      if (s.step === 'team') Object.assign(out, { canOurs: plan(project, taken()).write.length > 0, ...(complete ? { complete } : {}) });
      return { ...out, sentence, seated, parts: LISTS, rooms: roomList(said).map(({ id, name }) => ({ id, name })),
        agents: all.map((a) => ({ id: a.id, name: a.name, does: a.description, room: roomOf(a, said), sits: sits.has(a.id) })),
        floor: s.step === 'work' || s.step === 'see' ? undefined : d.floor, // the main session is at work all the while it waits here, so only others light the lamp
        running: d.lists.running.filter((x) => x.card !== 'p::main').map((x) => `${x.who}: ${x.what}`) };
    },
  };
}

const figure = `<svg class="fig" viewBox="-20 -86 40 90" aria-hidden="true"><defs>${CLIPS}</defs>${standing(0, 0, HEADS.front, { clasp: true })}</svg>`;
// The office's own clear glass, sky and floor (look.css, light.js, sky-draw.js): only what the welcome adds to them is here.
const css = `body{width:auto;height:auto;min-height:100vh;overflow:auto;background:rgb(84 107 148);padding:16px}
#lifesky{position:fixed;inset:0;z-index:0}#floor{display:none}
#office{position:fixed;inset:0;z-index:1;display:flex;align-items:center;justify-content:center;pointer-events:none}#office svg{display:block;width:100%;height:100%}
main{position:relative;z-index:2;min-height:calc(100vh - 32px);display:flex;align-items:center;justify-content:center}
#card{width:100%;max-width:500px;padding:24px}
@media (min-width:900px){#office{right:452px}main{justify-content:flex-end}#card{max-width:420px;margin-right:20px}#speech{font-size:22px;line-height:28px}}
@media (max-width:899px){#office{bottom:auto;top:4vh;height:42vh}main{align-items:flex-start}#card{margin-top:44vh;padding:20px}}
.who{display:flex;gap:14px;align-items:center}.fig{width:44px;height:98px;flex:none}#speech{font-size:26px;line-height:32px;font-weight:600;flex:1}
h1{font-size:13px;line-height:18px;font-weight:600;margin-bottom:8px}h2{margin:16px 0 4px}p,ul{margin-top:12px;overflow-wrap:anywhere}ul{list-style:none}li{border-top:1px solid rgb(127 132 165/.45);padding:8px 0;overflow-wrap:anywhere}ul.plain li{border:0;padding:2px 0;font-size:13px}
#card :is(button,select,input,textarea){font:inherit;color:inherit;min-height:44px;border-radius:14px;border:1px solid rgb(127 132 165/.75);background:rgb(255 255 255/.22);padding:6px 16px;max-width:100%}#card button{cursor:pointer;margin:12px 8px 0 0}select{height:44px}
#card select option{color:#1E1B16;background:#FFFDF8}
#card button.go{background:#1E1B16;border-color:#1E1B16;color:#FFFDF8;font-weight:700}label{display:block;margin-top:8px;font-size:13px}label select,label input{display:block;width:100%}
label.tick{display:flex;gap:10px;align-items:center;min-height:44px;margin:0;font-size:16px}#card label.tick input{display:inline-block;width:22px;min-height:22px}
details{margin-top:8px}summary{cursor:pointer;min-height:44px;line-height:44px;font-weight:600;text-decoration:underline;text-underline-offset:3px}pre{white-space:pre-wrap;font-size:13px;border:1px solid rgb(127 132 165/.45);border-radius:8px;padding:8px}
/* long text stands on a little fuller glass, which stays light */
.long{background:rgb(255 255 255/.34);border-radius:14px;padding:2px 14px 12px}html:not([data-sky=light]) .long{background:rgb(0 0 0/.24)}
.note{border:2px solid var(--amber);border-radius:10px;padding:8px 12px;margin-top:12px}#ptr{position:absolute;width:26px;z-index:9;pointer-events:none;transition:left .4s,top .4s;filter:drop-shadow(0 2px 3px #0008)}#ptr[hidden]{display:none}
.wfold:not(:has(>div>:not([hidden]):not(:empty))){display:none}
#brandq[hidden],#youq[hidden]{display:none}#youq{margin-bottom:12px}.youfig{display:block;width:96px;height:144px;margin:8px auto 0}.youfig .cast{fill:#1E1B1626}
.sw{display:flex;flex-wrap:wrap;gap:4px}#card #youq .sw button{width:44px;min-height:44px;margin:0;padding:0;border:3px solid rgb(255 255 255/.8);box-shadow:0 0 0 1px rgb(127 132 165)}#card #youq button[aria-pressed=true]{border-color:#1E1B16;box-shadow:0 0 0 2px #1E1B16}#youq fieldset{border:0;margin-top:8px;min-width:0}#youq legend{font-size:13px}
body{transition:opacity .45s}body.leaving{opacity:0}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}`;

export const welcomePage = `<!doctype html>
<html lang="en" data-view="classic"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Welcome</title><link rel="icon" href="${ICON}"><link rel="stylesheet" href="/look.css"><style id="floorcss"></style><style>${css}</style></head>
<body><div id="lifesky" aria-hidden="true"></div><div id="floor"></div><div id="office" aria-hidden="true"></div><main><section id="card" class="glass" aria-label="Alfred"><h1 id="count">Welcome, only on this computer</h1><div class="who">${figure}<p id="speech" aria-live="polite">Loading</p></div><div id="box"></div><details class="wfold" id="youfold"><summary>Your own figure</summary><div><div id="youq" hidden></div></div></details><details class="wfold" id="brandfold"><summary>Your name and logo</summary><div><div id="brandq" hidden></div></div></details><details class="wfold" id="skyfold"><summary>Your sky: may the office use your place?</summary><div class="long"><div id="skyq"></div></div></details></section></main>
<svg id="ptr" viewBox="0 0 13 17" aria-hidden="true" hidden><path d="M1,1v13l3.5-3 2 5 2.5-1-2-4.8h4.5z" fill="#fff" stroke="#000"/></svg><script src="/light.js"></script><script src="/sky-draw.js"></script><script src="/welcome-sky.js"></script><script src="/sky-ask.js"></script><script src="/brand.js"></script><script src="/welcome.js"></script></body></html>`;
