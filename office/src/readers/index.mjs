// The reader interface. Another tool plugs in by adding one object to READERS:
//   { id, label, available({ project, home }) -> boolean,
//     changed?(ctx) -> a mark that differs when past jobs were added,
//     past?(ctx) -> generator of { file, size, at, isEnd, job(times) -> { agent, pause, spans, ended } | null }, or nothing for a breath,
//     read({ project, home, now }) -> { main: { state, asks?: [], step?: tool name, stop? }, runs: [{ id, agent, state, title?, at, born?, ended?, stop? ('stopped' by the person, or by an 'error'), refused? (steps of an ended job that a rule or the person refused), quietMin?, file? (the record it was read from) }], seen: Map(agent -> ms), unread? (someone is at work who cannot be named) } }
// state: 'working' | 'stuck' | 'finished' | 'idle' | 'unknown'. Answer 'unknown' whenever unsure. Never pass on message text.
import { claudeCode, cleanTitle } from './claude-code.mjs';
import { codex } from './codex.mjs';
import { record } from './record.mjs';
import { miss, missed } from '../missed.mjs';
export const READERS = [claudeCode, codex, record];
const STATES = ['working', 'stuck', 'finished', 'idle', 'unknown'];
const RANK = ['unknown', 'idle', 'finished', 'working'];
const state = (s) => (STATES.includes(s) ? s : 'unknown');
const stopWord = (s) => (s === 'stopped' || s === 'error' ? s : '');
const num = (n) => (Number.isFinite(n) ? n : 0);
export function readState(ctx, readers = READERS) {
  const main = { state: 'unknown', asks: [], step: '' }, runs = [], seen = new Map(), tools = [], mains = [];
  let available = false, stop = '', unread = false;
  const before = missed();
  // what the other tools say, apart from Claude Code's own chats: with two leads it goes to the first desk
  const beside = { state: 'unknown', step: '', asks: [], tools: [] };
  for (const r of readers) {
    try {
      if (!r.available({ ...ctx, seenTools: tools })) continue;
      const got = r.read({ ...ctx, seenTools: tools });
      const s = state(got.main?.state);
      const mine = got.runs.map((x) => ({ id: String(x.id).slice(0, 80), agent: String(x.agent).slice(0, 130), state: state(x.state), title: cleanTitle(x.title), at: num(x.at), born: num(x.born), ended: !!x.ended, stop: stopWord(x.stop), refused: num(x.refused), quietMin: num(x.quietMin), tool: x.desk || r.label, ...(x.sess ? { sess: String(x.sess).slice(0, 80) } : {}), file: String(x.file || ''), ...(x.desk ? { desk: String(x.desk).slice(0, 40), source: String(x.source), step: String(x.step || '').slice(0, 40), failed: num(x.failed), asks: !!x.asks } : {}) }));
      if (RANK.indexOf(s) > RANK.indexOf(main.state)) main.state = s;
      if (got.main?.step && s === 'working') main.step = String(got.main.step).slice(0, 40);
      stop ||= stopWord(got.main?.stop);
      if (Array.isArray(got.main?.open)) main.open = got.main.open.map(state);
      if (Array.isArray(got.main?.chats)) main.chats = got.main.chats.map((x) => ({ id: String(x.id).slice(0, 80), window: String(x.window || '').slice(0, 80), born: num(x.born), name: String(x.name || '').slice(0, 60), state: state(x.state), step: String(x.step || '').slice(0, 40), stop: stopWord(x.stop), asks: String(x.asks || '').slice(0, 40) }));
      unread ||= !!got.unread;
      const asks = (got.main?.asks || []).map((a) => String(a).slice(0, 40));
      main.asks.push(...asks);
      if (r.id !== 'claude-code') {
        beside.asks.push(...asks);
        if (RANK.indexOf(s) > RANK.indexOf(beside.state)) { beside.state = s; beside.tools = []; }
        if (s === beside.state && s !== 'unknown') beside.tools.push(r.label);
        if (got.main?.step && s === 'working') beside.step = String(got.main.step).slice(0, 40);
      }
      runs.push(...mine);
      for (const [n, at] of got.seen) if (num(at) > (seen.get(n) || 0)) seen.set(String(n).slice(0, 130), at);
      tools.push(...(got.tools || [r.label]));
      mains.push({ tool: r.label, state: s });
      available = true;
    } catch { miss(); /* a reader that fails says nothing, and that nothing is not taken for none */ }
  }
  // which tool the main session is in: those that say what the merged state says
  main.tools = mains.filter((m) => m.state === main.state && m.state !== 'unknown').map((m) => m.tool);
  if (main.state === 'idle' && stop) main.stop = stop;
  main.beside = beside;
  return { main, runs, seen, available, tools, unread: unread || missed() > before };
}
