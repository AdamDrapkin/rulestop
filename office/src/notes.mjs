// The person's notes to their Claude, and the Yes or No questions a chat puts to them: the one way from the page to their
// agents. Off until switched on at a terminal (bin/set.mjs). No request reaches the switch. Everything sits in one file,
// .office/notes.json, signed with a secret kept outside the project, so a line put there by anything but the office is
// not believed. What is in it is data: the page and the chat are never given it as an order, and it approves nothing.
import fs from 'node:fs'; import path from 'node:path'; import { createHmac, randomBytes } from 'node:crypto';
import { officeDir, readPlain, write } from './store.mjs';
import { writeSwitch, setWrite, countWrite, record } from './yes.mjs';

export class No extends Error { constructor(why, code = 400) { super(why); this.code = code; } }
export const MOST = { text: 2000, question: 500, waiting: 20, open: 10, kept: 50, minutes: 24 * 60 };
const OFF = 'Writing to your Claude is switched off. It is switched on at the computer that runs the office.';
const CANT = "Can't tell what was sent before: the file was changed by something other than the office.";

export const writeOn = (project) => !!writeSwitch(project);
export function switchWrite(project, on) {
  if (!setWrite(project, on)) throw new Error('Open the office and say yes on the welcome page first.');
}
// line breaks and tabs stay; other control characters go, and every letter that is not seen (format characters, tag letters,
// fillers). A joiner stays between two emoji, and the one mark that draws a sign as an emoji
const unseen = /(?!(?<=(?=\p{L})\p{Script=Arabic}\p{M}*)\u200C(?=(?=\p{L})\p{Script=Arabic}))(?!(?<=[\u0D9A-\u0DC6]\u0DCA)\u200D(?=[\u0D9A-\u0DC6]))(?![\u0600-\u0605\u06DD](?=\p{Nd}))(?!(?<=[\p{Extended_Pictographic}\p{Emoji_Modifier}]\uFE0F?)\u200D(?=\p{Extended_Pictographic}))(?!(?<=\p{Emoji})\uFE0F)[\p{Cf}\p{Default_Ignorable_Code_Point}]/gu;
// Letters that belong to words stay: the Persian non-joiner between two Arabic letters, the Sinhala joiner after its vowel
// killer, the Arabic number signs before a digit, and the three flags spelt with tag letters. Anything else unseen goes
const flags = /(\u{1F3F4}\u{E0067}\u{E0062}(?:\u{E0065}\u{E006E}\u{E0067}|\u{E0073}\u{E0063}\u{E0074}|\u{E0077}\u{E006C}\u{E0073})\u{E007F})/u;
const strip = (t) => t.split(flags).map((part, i) => (i % 2 ? part : part.replace(unseen, ''))).join('');
const clean = (t) => strip(String(t).replace(/\r\n?|\u2028|\u2029/g, '\n').replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f]/g, '')).trim();
const words = (t, most, what) => {
  if (typeof t !== 'string' || !clean(t)) throw new No(`There is no ${what} to send.`);
  if ([...clean(t)].length > most) throw new No(`That ${what} is too long. The most is ${most} characters. Nothing was sent.`);
  return clean(t);
};
const fileOf = (project) => path.join(project, '.office', 'notes.json');
const sign = (secret, body) => createHmac('sha256', secret).update(body).digest('hex');
const empty = (since) => ({ since, next: 1, messages: [], cards: [] });
// what the file holds; `changed` when it is not as the office left it. A file from before the last switch-on is left behind
function load(project, sw) {
  try {
    const f = JSON.parse(readPlain(fileOf(project), 4 << 20).toString('utf8')), b = JSON.parse(f.body);
    if (b.since !== sw.since) return { ...empty(sw.since) };
    // a count that only goes up is kept beside the key: an older copy put back is not believed
    return sign(sw.secret, f.body) === f.mac && (b.seq || 0) >= (sw.count || 0) ? b : { ...empty(sw.since), changed: true };
  } catch (e) { return { ...empty(sw.since), ...(e.code === 'ENOENT' ? {} : { changed: true }) }; }
}
// one at a time, also across programs: the office and a chat's command both write the file
function locked(project, fn) {
  const lock = path.join(officeDir(project), 'notes.lock'), nap = new Int32Array(new SharedArrayBuffer(4));
  for (let i = 0; ; i++) {
    try { fs.closeSync(fs.openSync(lock, 'wx')); break; } catch (e) {
      if (e.code !== 'EEXIST' || i > 300) throw new No('The notes are busy. Nothing was sent. Try again.', 503);
      // left by a program that was stopped in the middle
      try { if (Date.now() - fs.statSync(lock).mtimeMs > 10000) fs.rmSync(lock, { force: true }); } catch {}
      Atomics.wait(nap, 0, 0, 10);
    }
  }
  try { return fn(); } finally { fs.rmSync(lock, { force: true }); }
}
function change(project, fn) {
  return locked(project, () => {
    const sw = writeSwitch(project);
    if (!sw) throw new No(OFF, 403);
    const { changed, ...all } = load(project, sw), got = fn(all);
    // the oldest that are done with go first; what waits to be read or answered stays
    const trim = (list, done) => { const over = list.filter(done).slice(0, -MOST.kept); return list.filter((x) => !over.includes(x)); };
    all.messages = trim(all.messages, (m) => m.readAt || old(m)); all.cards = trim(all.cards, (c) => c.readAt || old(c) || (!c.answer && Date.parse(c.until) < Date.now()));
    if (changed) try { fs.renameSync(fileOf(project), fileOf(project) + '.broken'); } catch {}
    all.seq = (sw.count || 0) + 1;
    const body = JSON.stringify(all);
    write(fileOf(project), JSON.stringify({ mac: sign(sw.secret, body), body }), 0o600);
    countWrite(project, all.seq, sw.secret);
    return got;
  });
}
// what a chat can still be handed: not what a device sent that is no longer in
const handable = (project) => { const inside = new Set([record(project).devices || []].flat().map((d) => d.id)); return (x) => !x.from || inside.has(x.from); };
// the step that takes a device out (server.mjs): its notes no chat was given go, and a question it answered so is open again
export function drop(project, id) {
  if (!writeOn(project)) return;
  const unsent = (x) => x.from === id && !x.handedAt && !x.readAt;
  change(project, (all) => {
    all.messages = all.messages.filter((m) => !unsent(m));
    for (const c of all.cards) if (unsent(c)) for (const k of ['answer', 'at', 'device', 'from']) delete c[k];
  });
}
const now = () => new Date(Date.now()).toISOString();
const old = (x) => Date.now() - Date.parse(x.handedAt) > 24 * 3600e3;

// `press` marks one press of Send, so that a note sent again after a lost answer is held once
export function say(project, text, device, press, from) {
  const said = words(text, MOST.text, 'message'), one = /^[0-9a-f]{32}$/.test(press) ? press : undefined;
  change(project, (all) => {
    if (one && all.messages.some((m) => m.press === one && m.text === said)) return;
    if (all.messages.filter(handable(project)).filter((m) => !m.handedAt && !m.readAt).length >= MOST.waiting) throw new No(`${MOST.waiting} messages are waiting to be read. Nothing more is taken until a chat has read them.`, 429);
    all.messages.push({ id: randomBytes(8).toString('hex'), at: now(), device, text: said, press: one, from });
  });
}
// only a chat's own command comes here; the office's server has no way in to it
export function ask(project, question, minutes = 30) {
  const q = words(question, MOST.question, 'question'), m = Math.min(Math.max(Math.round(Number(minutes)) || 30, 1), MOST.minutes);
  return change(project, (all) => {
    if (all.cards.filter((c) => !c.answer && Date.parse(c.until) > Date.now()).length >= MOST.open) throw new No(`${MOST.open} questions are open already.`, 429);
    const card = { n: all.next++, id: randomBytes(8).toString('hex'), q, askedAt: now(), until: new Date(Date.now() + m * 60000).toISOString() };
    all.cards.push(card);
    return card;
  });
}
export function answer(project, { n, id, answer: a }, device, from) {
  if (a !== 'yes' && a !== 'no') throw new No('The answer is Yes or No. Nothing was sent.');
  change(project, (all) => {
    const card = all.cards.find((c) => c.n === n && c.id === id);
    if (!card) throw new No('There is no such question. It may be from before writing was switched off. Your answer was not sent.', 409);
    if (card.answer) throw new No(`This question was already answered: ${card.answer === 'yes' ? 'Yes' : 'No'}. Your answer was not sent.`, 409);
    if (Date.parse(card.until) <= Date.now()) throw new No('Too late: the time for this question has passed. Your answer was not sent.', 409);
    Object.assign(card, { answer: a, at: now(), device, from });
  });
}
// for the page
export function view(project) {
  const sw = writeSwitch(project);
  if (!sw) return { on: false };
  const all = load(project, sw);
  return { on: true, looking: looking(project), most: MOST.text, now: Date.now(), messages: all.messages, cards: all.cards, ...(all.changed ? { cant: CANT } : {}) };
}
// whether a chat's wait is running now: it touches this every other second
const lookFile = (project) => path.join(project, '.office', 'notes.looking');
export const look = (project) => { officeDir(project); write(lookFile(project), '', 0o600); };
function looking(project) { try { return Date.now() - fs.lstatSync(lookFile(project)).mtimeMs < 8000; } catch { return false; } }

// What no chat has said it read. `handedAt` says it was given to a chat's command, `readAt` that the chat said it had it.
// Handing over marks nothing by itself, so a command whose words go nowhere loses nothing: it is given again. A wait
// leaves what was handed less than ten minutes ago, so that it does not return at once forever
export function unread(project, waiting = false) {
  const sw = writeSwitch(project);
  if (!sw) return null;
  const can = handable(project), all = load(project, sw), due = (x) => can(x) && !x.readAt && !(waiting && Date.now() - Date.parse(x.handedAt) < 10 * 60e3);
  const got = [];
  for (const m of all.messages) if (due(m)) got.push({ kind: 'note', id: m.id, at: m.at, device: m.device || "can't tell", text: m.text });
  for (const c of all.cards) if (c.answer && due(c)) got.push({ kind: 'answer', id: c.id, card: c.n, question: c.q, answer: c.answer, at: c.at, device: c.device || "can't tell" });
  return got.sort((a, b) => a.at.localeCompare(b.at));
}
// `handedAt` is the latest hand-over, which the ten-minute pause counts from; `readAt` stays the first. Gives how many of
// the ids named no note and no answer
export function mark(project, ids, field) {
  if (!ids.length) return 0;
  return change(project, (all) => {
    const at = now(), there = [...all.messages, ...all.cards];
    for (const x of there) if (ids.includes(x.id)) x[field] = field === 'handedAt' ? at : x[field] || at;
    return ids.filter((id) => !there.some((x) => x.id === id)).length;
  });
}
