// Two or more main chats open on one project: each is a lead of its own, "Main lead 1" for the one open longest.
// With one chat nothing here changes anything.
import crypto from 'node:crypto';
import path from 'node:path';
import { read, write } from './store.mjs';

const RANK = ['unknown', 'idle', 'finished', 'working'];
const KINDS = 'Another session of your main assistant, open in this project';
const short = (id) => crypto.createHash('sha1').update(id).digest('hex').slice(0, 12);
const MOST = 40; // assumed

// A chat's lines in the bell are named after the chat, not after its place, so they stay when another chat closes.
// What is remembered: the chat's tag (for its hello) and whether its question carries the tag (the first one's does
// not, as with one chat). A chat is known again by its session or, after /clear, by its window.
function known(chats, dir) {
  const file = path.join(dir, 'leads.json');
  const kept = [read(file).chats].flat().filter((e) => typeof e?.tag === 'string' && typeof e.id === 'string' && typeof e.window === 'string');
  const was = JSON.stringify(kept), taken = new Set();
  const find = (same) => chats.map((c, i) => { const e = kept.find((x) => !taken.has(x) && same(x, c)); if (e) taken.add(e); return e; });
  const byId = find((e, c) => e.id === c.id);
  const byWindow = chats.map((c, i) => byId[i] || (c.window && kept.find((x) => !taken.has(x) && x.window === c.window)) || null);
  const none = byWindow.every((e) => !e);
  const got = chats.map((c, i) => {
    let e = byWindow[i];
    if (e) Object.assign(e, { id: c.id, window: c.window });
    else {
      e = { id: c.id, window: c.window, tag: short(c.id), bare: chats.length < 2 || (none && !i) };
      if (chats.length > 1) kept.push(e); // one chat alone leaves nothing behind
    }
    return e;
  });
  // only one open chat may carry the unmarked id
  got.filter((e) => e.bare).slice(1).forEach((e) => { e.bare = false; });
  if (JSON.stringify(kept) !== was) try { write(file, JSON.stringify({ chats: kept.slice(-MOST) }), 0o600); } catch {}
  return got.map((e) => ({ tag: e.tag, mark: e.bare ? '' : `:${e.tag}` }));
}

export function setLeads(state, has, persons, main, dir) {
  const chats = has ? state.main.chats || [] : [];
  const ids = chats.length ? known(chats, dir) : [];
  const beside = state.main.beside || { state: 'unknown', step: '', asks: [], tools: [] };
  // another tool's question names no chat, so it carries no mark
  const marked = (a, mark) => (a === 'codex-question' ? '' : mark);
  if (chats.length < 2) return { names: new Map(), askers: (asks) => asks.map((a) => ({ a, mark: marked(a, ids[0]?.mark || '') })), hellos: [] };
  const leads = chats.map((c, i) => {
    const who = `Main lead ${i + 1}${c.name ? `, ${c.name}` : ''}`;
    const more = { who, lead: who, chat: c.id, step: c.step, stop: c.stop, opened: c.born || null, own: c.asks ? [c.asks] : [] };
    if (!i) {
      // the first desk also speaks for another tool's main session, as it does with one chat: the two of them, no other chat
      const both = RANK.indexOf(beside.state) > RANK.indexOf(c.state) ? beside.state : c.state;
      const tools = both === 'unknown' ? [] : [...(c.state === both ? ['Claude Code'] : []), ...(beside.state === both ? beside.tools : [])];
      return Object.assign(persons[0], more, { state: both, tool: tools.join(' and '), stop: both === 'idle' ? c.stop : '',
        step: both === 'working' && c.state !== 'working' ? beside.step : c.step, own: [...more.own, ...beside.asks] });
    }
    return { key: `${main}#${i + 1}`, agent: ':session', room: 'lead', does: KINDS, state: c.state, title: '', tool: '', ended: false, refused: 0, quiet: 0, ...more };
  });
  persons.splice(0, persons.length, ...leads, ...persons.slice(1).filter((p) => p.agent !== ':session'));
  return {
    names: new Map(leads.map((p, i) => [p.chat, `Main lead ${i + 1}`])),
    askers: () => leads.flatMap((p, i) => p.own.map((a) => ({ a, p, mark: marked(a, ids[i].mark) }))),
    hellos: leads.slice(1).map((p, i) => ({ id: `hello:${ids[i + 1].tag}`, type: 'hello', text: `Main lead ${i + 2} says hello and is excited to get started.`, who: p.who, at: p.opened, card: 'p:' + p.key })),
  };
}
