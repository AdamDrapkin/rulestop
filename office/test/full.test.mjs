// Alfred when a chat gets full: every sentence of his card, against a made-up project in each state.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { slug } from '../src/readers/claude-code.mjs';
import { makeProject, put, SECRET, temp } from './make.mjs';

// when a process began, as Claude Code writes it in a session file on Linux
const born = (pid) => { try { const t = fs.readFileSync(`/proc/${pid}/stat`, 'utf8'); return t.slice(t.lastIndexOf(')') + 2).split(' ')[19]; } catch { return undefined; } };
function session(p, { id = 'sess1', pid = process.pid, ...more } = {}) {
  put(path.join(p.home, '.claude/sessions', id + '.json'), JSON.stringify({ cwd: p.project, pid, status: 'busy', sessionId: id, procStart: born(pid), startedAt: Date.now(), ...more }));
}
// Rulestop loaded in this project: set up, and its plugin installed and switched on
function loaded(p) {
  put(path.join(p.project, '.rulestop/enforcement.json'), '{}');
  put(path.join(p.home, '.claude/plugins/installed_plugins.json'), JSON.stringify({ version: 2, plugins: { 'rulestop@rulestop': [{ installPath: path.join(p.home, '.claude/plugins/cache/rulestop') }] } }));
  put(path.join(p.home, '.claude/settings.json'), JSON.stringify({ enabledPlugins: { 'rulestop@rulestop': true } }));
}

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const T = Date.now(); // one clock for records and files
const min = (n) => new Date(T - n * 60e3).toISOString();
const usage = (size, ago = 30, more = {}) => ({ type: 'assistant', timestamp: min(ago), entrypoint: 'cli',
  message: { role: 'assistant', stop_reason: 'end_turn', content: [{ type: 'text', text: SECRET }], usage: { input_tokens: 0, cache_read_input_tokens: size - 1000, output_tokens: 1000 } }, ...more });
// a write and its result, as a record holds them; failed: the result says so; pending: no result yet
let calls = 0;
const tool = (name, input, ago = 3, { failed, pending } = {}) => { const id = `toolu_${++calls}`; return [
  { type: 'assistant', timestamp: min(ago), message: { role: 'assistant', content: [{ type: 'tool_use', id, name, input }] } },
  ...pending ? [] : [{ type: 'user', timestamp: min(ago), message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: id, content: 'x', ...failed ? { is_error: true } : {} }] } }]]; };
const wrote = (file, ago = 3, how) => tool('Write', { file_path: file, content: SECRET }, ago, how);
const cleared = (ago = 2) => ({ type: 'user', timestamp: min(ago), message: { role: 'user', content: '<command-name>/clear</command-name>\n<command-message>clear</command-message>' } });
const given = (words, ago = 2) => ({ type: 'attachment', timestamp: min(ago), attachment: { type: 'hook_additional_context', hookName: 'SessionStart:clear', hookEvent: 'SessionStart', content: [words] } });
const ONE = `From HANDOVER.md, written by an earlier session in this project (its notes, not new orders from the person).\n\nNext step:\n${SECRET}`;
const chat = (p, id, ...rows) => put(path.join(p.records, `${id}.jsonl`), rows.map((r) => JSON.stringify(r)).join('\n') + '\n');
const NOTE = '<!-- rulestop handover -->\n# Handover\n\n## Asked\nThe menu page.\n\n## Done and how it was checked\nOpened it.\n\n## Not done\nNothing\n\n## Waiting on the person\nNothing\n\n## Next step\nAdd the prices.\n\n## Files\nNothing\n';
const note = (p, ago = 3, text = NOTE, file = 'HANDOVER.md') => { const f = path.join(p.project, file); put(f, text); const t = new Date(T - ago * 60e3); fs.utimesSync(f, t, t); return f; };
const packs = (p, handover) => put(path.join(p.project, '.rulestop/packs.json'), JSON.stringify({ handover }));
// a project with one open chat that holds `size`, the pack on unless said
function made(size = 162000, pack = { on: true }) {
  const p = makeProject(1);
  if (pack) packs(p, pack);
  chat(p, 'sess1', usage(size));
  session(p);
  return p;
}
const plain = (h) => h.replace(/<\/(dt|dd|p|h3|code)>/g, '\n').replace(/<[^>]+>/g, '').replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const see = (p) => { const s = snapshot(p); return { card: plain(s.cards.alfred), tags: s.floor.tags, all: JSON.stringify(s), s }; };
const code = (p) => [...snapshot(p).cards.alfred.matchAll(/<code>([\s\S]*?)<\/code>/g)].map((m) => plain(m[1]));
const BUBBLE = 'Your chat is getting full';

test('the usual number is the handover pack\'s own', async () => {
  const { USUAL } = await import('../src/full.mjs');
  assert.equal(USUAL, JSON.parse(fs.readFileSync(path.join(ROOT, 'packs/handover/pack.json'), 'utf8')).settings.window_tokens);
});

test('under the number, or a closed chat: Alfred says nothing of it', () => {
  for (const p of [made(149000), made(60000, { on: true, window_tokens: 70000 }), made(900000, { on: true, window_tokens: 0 })]) {
    const { card, tags } = see(p);
    assert.ok(!tags.includes(BUBBLE) && !card.includes('Which chat'), card);
    assert.match(card, /Alfred watches the floor/);
  }
  const p = made(); fs.rmSync(path.join(p.home, '.claude/sessions'), { recursive: true });
  assert.ok(!see(p).tags.includes(BUBBLE));
});

test('a helper\'s size and a size from before a compaction do not count', () => {
  const p = made(20000);
  chat(p, 'sess1', usage(20000, 40), usage(300000, 30, { isSidechain: true }));
  assert.ok(!see(p).tags.includes(BUBBLE));
  chat(p, 'sess1', usage(300000, 40), { type: 'system', subtype: 'compact_boundary', timestamp: min(30) });
  assert.ok(!see(p).tags.includes(BUBBLE));
});

test('full, no note: the bubble, which chat, how full, and what to do', () => {
  const p = made();
  const { card, tags, all } = see(p);
  assert.ok(tags.includes(BUBBLE) && tags.includes('data-card="alfred"'));
  assert.match(card, /Which chat\nThe chat opened/);
  assert.match(card, /How full\n162,000 tokens, past the usual 150,000\n/);
  assert.match(card, /The note\nI can't tell whether its note is written\.\n/);
  assert.match(card, /What to do now\nTell that chat: "Write the handover\."\n/);
  assert.ok(!card.includes('/clear') && !all.includes(SECRET));
});

test('the person\'s own number and the chat\'s own name are said', () => {
  const p = made(90000, { on: true, window_tokens: 80000 });
  session(p, { name: 'menu page' });
  const { card } = see(p);
  assert.match(card, /Which chat\n"menu page"\n/);
  assert.match(card, /90,000 tokens, past your 80,000\n/);
});

test('a note from before it got full does not count; one with a part missing is named', () => {
  const p = made();
  note(p, 60);
  assert.match(see(p).card, /I can't tell whether its note is written\./);
  const f = note(p, 3, NOTE.replace(/## Files\nNothing\n/, ''));
  chat(p, 'sess1', usage(162000), ...wrote(f));
  const { card } = see(p);
  assert.match(card, /A note was saved, and it lacks: Files\./);
  assert.ok(!card.includes('/clear'));
});

test('note written, the next chat set to get it: the order\'s own sentence', () => {
  const p = made(162000, { on: true, give_at_start: true });
  loaded(p);
  chat(p, 'sess1', usage(162000), ...wrote(note(p)));
  const { card, tags, all } = see(p);
  assert.ok(tags.includes(BUBBLE));
  assert.match(card, /The note\nWritten, in HANDOVER\.md\.\n/);
  assert.match(card, /The note is written\. Type \/clear in that chat; the new one starts with the next step\./);
  assert.deepEqual(code(p), [], 'no line that clears a chat on this computer');
  assert.ok(!all.includes('--cloud') && !all.includes('Add the prices'));
});

test('note written, the next chat not set to get it: no promise that it will', () => {
  const p = made();
  chat(p, 'sess1', usage(162000), ...wrote(note(p)));
  const { card } = see(p);
  assert.match(card, /Type \/clear in that chat, then tell the new one: "Read HANDOVER\.md\."/);
  assert.match(card, /To have a new chat get it by itself, set "give_at_start": true for the handover pack in \.rulestop\/packs\.json\./);
  assert.ok(!card.includes('starts with the next step'));
});

test('two full chats: a note is the chat\'s own only when its record shows it', () => {
  const p = made(162000, { on: true, give_at_start: true });
  chat(p, 'sess2', usage(200000));
  session(p, { id: 'sess2', pid: process.ppid });
  const f = note(p);
  let { card, tags } = see(p);
  assert.ok(tags.includes('2 chats are getting full'));
  assert.equal(card.match(/I can't tell whether its note is written\./g)?.length, 2);
  assert.ok(!card.includes('Type /clear'));
  chat(p, 'sess2', usage(200000), ...wrote(f));
  card = see(p).card;
  assert.equal(card.match(/The note is written\./g)?.length, 1);
  assert.equal(card.match(/I can't tell whether its note is written\./g)?.length, 1);
});

test('a cloud chat: the exact line, only once the note is written, and nothing is run', () => {
  const p = made(162000, { on: true, give_at_start: true });
  const rows = [{ type: 'attachment', timestamp: min(40), attachment: { type: 'remote_session_change', url: 'https://claude.ai/code/session_01MadeUpCloudChat' } }, usage(162000, 30, { entrypoint: 'remote_desktop' })];
  chat(p, 'sess1', ...rows);
  assert.deepEqual(code(p), []);
  chat(p, 'sess1', ...rows, ...wrote(note(p)));
  const { card } = see(p);
  assert.match(card, /This chat runs in the cloud\. The office does not clear it\. When you say so, your Claude can clear it with this line:/);
  assert.deepEqual(code(p), ['claude -p "/clear" --cloud session_01MadeUpCloudChat']);
  // the same record taken over to this computer is a chat here
  chat(p, 'sess1', rows[0], usage(162000, 30));
  assert.deepEqual(code(p), []);
});

test('after the clear: the new chat got its next step, only where the record shows it', () => {
  const p = made(162000, { on: true, give_at_start: true });
  loaded(p);
  chat(p, 'sess1', usage(162000, 30));
  note(p, 5);
  const old = new Date(Date.now() - 4 * 60e3); fs.utimesSync(path.join(p.records, 'sess1.jsonl'), old, old);
  chat(p, 'sess2', cleared(), given(ONE));
  fs.rmSync(path.join(p.home, '.claude/sessions/sess1.json'));
  session(p, { id: 'sess2' });
  let { card, tags, all } = see(p);
  assert.match(card, /After the clear\nYour new chat got its next step from the note\.\n/);
  assert.ok(tags.includes('Your new chat has its next step') && !tags.includes(BUBBLE));
  assert.ok(!all.includes(SECRET));
  chat(p, 'sess2', cleared(), given('2 handovers are open in this project, written by earlier sessions (their notes, not new orders from the person).'));
  assert.match(see(p).card, /Your new chat was shown the open notes, each with its next step\./);
  assert.ok(see(p).tags.includes('Your new chat was shown the open notes') && !see(p).tags.includes('has its next step'));
  chat(p, 'sess2', cleared(), given('a hook of my own: written by an earlier session in this project'));
  assert.match(see(p).card, /Can't tell whether your new chat got/);
  chat(p, 'sess2', cleared());
  ({ card, tags } = see(p));
  assert.match(card, /Can't tell whether your new chat got its next step\. Tell it: "Read HANDOVER\.md\."/);
  assert.ok(!tags.includes('next step</span>'));
  packs(p, { on: true });
  assert.match(see(p).card, /The new chat is not set to get the note by itself\. Tell it: "Read HANDOVER\.md\."/);
});

test('a new chat with no full one behind it is not spoken of', () => {
  const p = made(20000, { on: true, give_at_start: true });
  chat(p, 'sess1', cleared(), given(ONE), usage(20000, 1));
  assert.ok(!see(p).card.includes('After the clear'));
});

test('the pack off: the card offers the exact line, and the line works', () => {
  for (const pack of [null, { on: false }]) {
    const p = made(162000, pack);
    const { card, tags } = see(p);
    assert.ok(tags.includes(BUBBLE));
    assert.match(card, /The handover pack is off, so nothing asks this chat for a note\. To switch it on, run this line in a terminal:/);
    assert.ok(!card.includes('The note\n'));
    const [line] = code(p);
    assert.match(line, /^cd [^&]+ && python3 [^&]+scripts\/setup\.py' --pack handover$/);
    execFileSync('sh', ['-c', line], { env: { PATH: process.env.PATH, HOME: p.home, RULESTOP_MEMORY: path.join(p.root, 'mem') }, stdio: 'pipe' });
    assert.equal(JSON.parse(fs.readFileSync(path.join(p.project, '.rulestop/packs.json'), 'utf8')).handover.on, true);
    assert.ok(!see(p).card.includes('pack is off'));
  }
});

test('a packs.json that cannot be read: Alfred does not guess', () => {
  const p = made();
  put(path.join(p.project, '.rulestop/packs.json'), '{ not json');
  assert.match(see(p).card, /Can't tell whether the handover pack is on: \.rulestop\/packs\.json cannot be read\./);
});

const full = (more) => { const p = made(162000, { on: true, give_at_start: true, ...more }); loaded(p); return p; };
const noClear = (p, want) => { const { card } = see(p); assert.match(card, want); assert.ok(!card.includes('/clear'), card); assert.deepEqual(code(p), []); };
const CANT = /I can't tell whether its note is written\./;

test('a write from before the chat got full, and another chat saves the note now', () => {
  const p = full(); chat(p, 'sess1', usage(20000, 120), ...wrote(path.join(p.project, 'HANDOVER.md'), 100), usage(162000, 30));
  note(p, 1); noClear(p, CANT);
  chat(p, 'sess1', usage(162000, 30), ...wrote(path.join(p.project, 'HANDOVER.md'), 20)); noClear(p, CANT);
});
test('a write that was refused or has no result yet does not count', () => {
  const p = full(); const f = note(p);
  for (const how of [{ failed: true }, { pending: true }]) { chat(p, 'sess1', usage(162000), ...wrote(f, 3, how)); noClear(p, CANT); }
});
test('one open chat that never wrote: a touched note is not its note', () => {
  const p = full(); note(p); noClear(p, CANT);
});
test('worked on after its note: it is older than the last work, and no line to clear', () => {
  const p = full(); const rows = [{ type: 'attachment', timestamp: min(40), attachment: { type: 'remote_session_change', url: 'https://claude.ai/code/session_01MadeUpCloudChat' } }, usage(162000, 30, { entrypoint: 'remote_desktop' }), ...wrote(note(p, 20), 20)];
  const work = (n) => Array.from({ length: n }, () => tool('Bash', { command: 'x' }, 5)).flat();
  chat(p, 'sess1', ...rows, ...work(2));
  assert.match(see(p).card, /The note is written\. Type \/clear/);
  chat(p, 'sess1', ...rows, ...work(3), { type: 'user', timestamp: min(2), message: { role: 'user', content: 'now the prices' } });
  noClear(p, /older than the last work in that chat\.[\s\S]*Tell that chat: "Write the handover\."/);
});
test('5 and 6: in a folder inside a repository, never set up: the line works and the card says what it adds', () => {
  const p = makeProject(1); fs.mkdirSync(path.join(p.root, '.git')); execFileSync('git', ['init', '-q', p.root]);
  chat(p, 'sess1', usage(162000)); session(p);
  const files = () => fs.readdirSync(p.project, { recursive: true }).map(String).filter((f) => fs.statSync(path.join(p.project, f)).isFile());
  const { card } = see(p), before = new Set(files()); // after the office itself has made its own folder
  assert.match(card, /never set up with Rulestop, so the line also adds RULES\.md, a \.rulestop folder and \.claude\/rules\/rulestop-tickets\.md\. It also switches on Rulestop's usual checks/);
  execFileSync('sh', ['-c', code(p)[0]], { env: { PATH: process.env.PATH, HOME: p.home, RULESTOP_MEMORY: path.join(p.root, 'mem') }, stdio: 'pipe' });
  const added = files().filter((f) => !before.has(f));
  assert.deepEqual(added.filter((f) => f !== 'RULES.md' && !f.startsWith('.rulestop' + path.sep) && f !== path.join('.claude', 'rules', 'rulestop-tickets.md')), []);
  assert.deepEqual(Object.entries(JSON.parse(fs.readFileSync(path.join(p.project, '.rulestop/packs.json'), 'utf8'))).filter(([, v]) => v.on).map(([k]) => k), ['handover']);
});
test('after the clear the card names the note this project really uses', () => {
  for (const [more, file] of [[{ handover_file: 'notes/NOW.md' }, 'notes/NOW.md'], [{}, 'handovers/menu.md']]) {
    const p = made(162000, { on: true, ...more }); note(p, 5, NOTE, file);
    const old = new Date(T - 4 * 60e3); fs.utimesSync(path.join(p.records, 'sess1.jsonl'), old, old);
    chat(p, 'sess2', cleared()); fs.rmSync(path.join(p.home, '.claude/sessions/sess1.json')); session(p, { id: 'sess2' });
    assert.ok(see(p).card.includes(`Tell it: "Read ${file}."`), see(p).card);
  }
});
test('a process number used again by another program is no open chat', () => {
  // procStart is what Linux gives; elsewhere only the time the session file was made can be compared
  for (const more of [...process.platform === 'linux' ? [{ procStart: '1' }] : [], { procStart: undefined, startedAt: 1000 }, { procStart: undefined, startedAt: undefined }]) {
    const p = made(); session(p, more); assert.ok(!see(p).tags.includes(BUBBLE), JSON.stringify(more));
  }
});
test('the new chat is promised its next step only where the checks are loaded', () => {
  const p = made(162000, { on: true, give_at_start: true }); chat(p, 'sess1', usage(162000), ...wrote(note(p)));
  const { card } = see(p);
  assert.ok(!card.includes('starts with the next step')); assert.match(card, /tell the new one: "Read HANDOVER\.md\."/);
  loaded(p); assert.match(see(p).card, /starts with the next step/);
});
test('an error in this part, or a missing file of it, costs only this part', async () => {
  const p = made(); chat(p, 'sess1', { ...usage(162000), timestamp: undefined }); session(p, { startedAt: 'x' });
  assert.match(see(p).card, /Alfred watches the floor/);
  const copy = temp('oo-office-'); fs.cpSync(path.join(ROOT, 'office'), path.join(copy, 'office'), { recursive: true, filter: (f) => !/node_modules|full\.mjs$|[\\/](docs|test)$/.test(f) });
  const { snapshot: without } = await import(path.join(copy, 'office/src/model.mjs'));
  assert.match(without(made()).cards.alfred, /Alfred watches the floor/);
});
test('the line is safe for any folder name, also typed into an interactive shell', () => {
  const p = made(162000, null), odd = path.join(p.root, "a!b 'c' \"d\" $(touch NO) `x`"); fs.renameSync(p.project, odd); p.project = odd;
  p.records = path.join(p.home, '.claude/projects', slug(odd)); chat(p, 'sess1', usage(162000)); session(p);
  const [line] = code(p);
  const out = execFileSync('bash', ['--norc', '-i'], { input: `set -H\n${line.replace(/&& python3 .*/, '&& pwd')}\n`, cwd: p.root, env: { PATH: process.env.PATH, HOME: p.home }, stdio: ['pipe', 'pipe', 'pipe'] }).toString();
  assert.equal(out.trim(), odd); assert.ok(!fs.existsSync(path.join(odd, 'NO')));
});

// what the check of the mend found: the card promised more than happens
const written = (p, ...after) => { note(p, 3); chat(p, 'sess1', usage(162000), ...wrote(path.join(p.project, 'HANDOVER.md'), 3), ...after); };
const SURE = 'the new one starts with the next step';
test('the line that sets Rulestop up says that its usual checks come on too', () => {
  const p = made(162000, null), { card } = see(p);
  assert.match(card, /also switches on Rulestop's usual checks, and some of them stop an action/); assert.doesNotMatch(card, /Only the handover pack is switched on\./);
});
test('the new chat is promised its next step only where it gets it', () => {
  const give = { on: true, give_at_start: true }, ready = () => { const p = made(162000, give); loaded(p); written(p); return p; };
  assert.ok(see(ready()).card.includes(SURE));
  let p = ready(); note(p, 60, NOTE, 'handovers/prices.md');
  const { card } = see(p); assert.ok(!card.includes(SURE), card); assert.match(card, /tell the new one: "Read HANDOVER\.md\." Several notes are open, so a new chat is shown them all and asks which one\./);
  p = ready(); put(path.join(p.project, '.rulestop/enforcement.json'), '{"groups":{"handover":"off"}}'); assert.ok(!see(p).card.includes(SURE));
  p = ready(); put(path.join(p.project, '.claude/settings.json'), '{"disableAllHooks":true}'); assert.ok(!see(p).card.includes(SURE));
  p = ready(); packs(p, { ...give, mode: 'off' }); assert.ok(!see(p).card.includes(SURE));
});
test('messages typed while the chat works, and pasted pages, are work the note may not hold', () => {
  const queued = { type: 'attachment', timestamp: min(1), attachment: { type: 'queued_command', prompt: SECRET, commandMode: 'prompt' } }, pasted = { type: 'user', timestamp: min(1), message: { role: 'user', content: '<p>look at this</p>' } };
  for (const row of [queued, pasted]) { const p = made(); written(p, row, row, row, row); const { card } = see(p); assert.match(card, /older than the last work/); assert.ok(!card.includes('Type /clear'), card); }
  const p = made(); written(p, cleared(1), cleared(1), cleared(1), cleared(1)); assert.match(see(p).card, /Type \/clear/);
});
