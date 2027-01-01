// Every command written on the office's pages is run as written, from the folder the page means, or has a line here
// saying why it cannot be. It runs on a copy of the office in a temporary folder, with a made-up HOME and project,
// and no program it starts may reach past this computer.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import http from 'node:http';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const md = (dir, keep = () => true) => fs.readdirSync(path.join(ROOT, dir)).filter((n) => n.endsWith('.md') && keep(n)).map((n) => `${dir}/${n}`);
const PAGES = ['office/README.md', 'office/skill/office/SKILL.md', ...md('office/kit'), ...md('docs/office-cities'), ...md('docs', (n) => n.startsWith('office') || n === 'building-sounds.md')];
// where a page's commands are typed: the office folder, except for the pictures' page, which names them from the top
const folderOf = (page) => (page.startsWith('docs/office-cities/') ? '' : 'office');

// A command is: a line of an indented block or of a fence with no language (or sh), or words in backticks that begin
// with a program's name or a slash command. A block that begins with { or an address is data.
const PROGRAM = /^(?:(?:node|npm|npx|yarn|pnpm|git|cd|mkdir|cp|ln|rm|mv|cat|ls|curl|wget|pip3?|python3?|brew|apt|sudo|ssh|scp|sh|bash|docker|make|open|export|source|tailscale|claude|codex) |\/[a-z][a-z-]*( [a-z]+)?$)/;
function commands(text) {
  const out = [], lines = text.split('\n');
  let fence = null, block = null, blank = true, heredoc = null;
  const take = (line) => {
    if (heredoc) { heredoc.text += '\n' + line; if (line === heredoc.end) { out.push(heredoc.text); heredoc = null; } return; }
    const end = line.match(/<<'(\w+)'/)?.[1];
    if (end) heredoc = { end, text: line }; else if (line) out.push(line);
  };
  for (const line of lines) {
    const mark = line.match(/^\s*```(\w*)/);
    if (mark) { fence = fence === null ? mark[1] : null; continue; }
    if (fence !== null) { if (['', 'sh', 'bash'].includes(fence)) take(line.trim()); continue; }
    const indented = /^ {4,}\S/.test(line);
    if (indented && (block || blank)) { block ??= /^\s*(\{|https?:)/.test(line) ? 'data' : 'commands'; if (block === 'commands') take(line.trim()); continue; }
    if (line.trim()) block = null;
    blank = !line.trim();
    for (const m of line.matchAll(/`([^`]+)`/g)) if (PROGRAM.test(m[1])) out.push(m[1]);
  }
  return out;
}

// ---- what is done with each command ----
const no = (why) => ({ why });
const sh = (more = {}) => ({ how: 'sh', ...more });
const server = (more = {}) => ({ how: 'server', ...more });
const CLAUDE = 'typed into Claude Code: it needs an account and asks a model';
const TAILSCALE = 'needs Tailscale installed and signed in to an account, and changes this computer\'s network sharing';
const CODEX = 'needs Codex installed and an account, and changes its settings';
const COPY = ['R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"', 'mkdir -p ~/rulestop', 'cp -R "${R}office" ~/rulestop/'];
const LINK = ['mkdir -p ~/.claude/skills', 'ln -sfn "$PWD/skill/office" ~/.claude/skills/office'];
const KIT = (what) => sh({ says: /pass/i, what });
const SKILL = (name) => `node "\${CLAUDE_SKILL_DIR}/${name}`;

const COMMANDS = {
  [COPY[0]]: sh(),
  [COPY[1]]: sh(),
  [COPY[2]]: sh({ before: COPY.slice(0, 2), then: 'test -f ~/rulestop/office/bin/office.mjs' }),
  'cd ~/rulestop/office': sh({ then: 'test -f bin/office.mjs' }),
  'git clone https://github.com/AdamDrapkin/rulestop ~/rulestop': no('needs the internet'),
  'claude plugin install': no(CLAUDE),
  'claude -p': no(CLAUDE),
  'claude -p "/clear" --cloud <id>': no(CLAUDE + ', and clears a real cloud chat'),
  '/clear': no(CLAUDE),
  '/office': no(CLAUDE),
  '/office close': no(CLAUDE),
  '/office welcome': no(CLAUDE),
  '/mcp': no(CLAUDE),
  'codex explorer': no('not a command: the name a Codex helper is given on the floor'),
  'codex helper': no('not a command: the name a Codex helper is given on the floor'),
  'tailscale serve': no(TAILSCALE),
  'node bin/demo.mjs': server(),
  'node examples/company.mjs --agents 25 --kind software --seed 1 --out /path/to/a/new/folder': sh(),
  'node examples/company-clock.mjs --agents 25 --kind software': server(),
  'node bin/office.mjs /path/to/your/project': server(),
  'node bin/plans.mjs': server(),
  [LINK[0]]: sh(),
  [LINK[1]]: sh({ before: LINK.slice(0, 1), then: 'test -f ~/.claude/skills/office/SKILL.md' }),
  'rm ~/.claude/skills/office': sh({ before: LINK, then: 'test ! -e ~/.claude/skills/office && test -f skill/office/SKILL.md' }),
  'rm -r "<project>/.office"': sh({ then: 'test ! -e "$PROJECT/.office"' }),
  'tailscale serve status': no(TAILSCALE),
  'tailscale serve --bg 4173': no(TAILSCALE),
  'tailscale serve --https=443 off': no(TAILSCALE),
  'tailscale funnel': no('the page says never to run it: it puts the office on the internet'),
  'node bin/set.mjs <project> phone my-computer.tail1234.ts.net': sh({ says: /address for your phone/ }),
  'node bin/set.mjs <project> phone off': sh({ says: /Saved/ }),
  'node bin/set.mjs <project> private 10.1.2.3': sh({ says: /Saved/ }),
  'node bin/set.mjs <project> private off': sh({ says: /Saved/ }),
  // only a typed yes at a terminal switches it on, and a test has none
  'node bin/set.mjs <project> write on': sh({ exit: 1, says: /terminal/ }),
  'node bin/set.mjs <project> write off': sh({ says: /Saved/ }),
  // it draws the code on a screen only, which a test is not: run up to the point where it says so
  'node bin/week.mjs <project>': sh({ says: /Nothing was changed/ }),
  'node bin/code.mjs <project>': sh({ before: ['node bin/set.mjs <project> phone my-computer.tail1234.ts.net'], exit: 1, says: /only on the screen/ }),
  'node bin/set.mjs <project> name "My office"': sh({ says: /Saved/ }),
  'node bin/newcomers.mjs <project>                  # who is waiting, and the room names': sh(),
  'node bin/newcomers.mjs <project> <agent> writing  # give one a room': sh({ says: /Done/ }),
  'node bin/newcomers.mjs <project> all keep         # leave everyone listed where they are': sh(),
  'node bin/set.mjs <project> room <agent> writing': sh({ says: /Saved/ }),
  'node bin/set.mjs <project> seat all': sh({ says: /Saved/ }),
  'node bin/look.mjs <project> <agent> style=bun hair=#9a9aa0 glasses=true': sh({ says: /bun/ }),
  'node bin/look.mjs <project> <agent> roll': sh({ says: /\{/ }),
  'node bin/look.mjs <project> <agent> undo': sh({ before: ['node bin/look.mjs <project> <agent> roll'], says: /Undone/ }),
  'node bin/example.mjs <project> plumbing': sh({ says: /Copied/ }),
  'node --test': no('the whole set of tests holds this one, so it would start itself without end'),
  'node bin/kit-check.mjs <my project> reader': KIT('reader'),
  'node bin/kit-check.mjs <project> reader [file]': KIT('reader'),
  'node bin/kit-check.mjs <my project> music': KIT('music'),
  'node bin/kit-check.mjs <project> music': KIT('music'),
  'node bin/kit-check.mjs <my project> trade': KIT('trade'),
  'node bin/kit-check.mjs <project> trade': KIT('trade'),
  'node bin/kit-check.mjs <my project> voices': KIT('voices'),
  'node bin/kit-check.mjs <project> voices': KIT('voices'),
  'claude mcp add --transport http elevenlabs https://api.elevenlabs.io/v1/mcp': no('needs the internet and an ElevenLabs account, and changes Claude Code\'s settings'),
  'codex plugin marketplace add elevenlabs/plugin': no(CODEX),
  'codex plugin add elevenlabs@elevenlabs': no(CODEX),
  'codex mcp login elevenlabs': no(`${CODEX}; it opens a browser to sign in`),
  'claude --cloud': no('starts a cloud session on your own account'),
  'node office/cities/cities-shoot.mjs': no('needs a browser (Playwright), and writes over the pictures in docs/office-cities'),
  [`${SKILL('office.mjs')}" open "<project>"`]: sh({ says: /Your office: http:\/\/127\.0\.0\.1/, then: `${SKILL('office.mjs')}" close "$PROJECT"` }),
  [`${SKILL('office.mjs')}" close "<project>"`]: sh({ before: [`${SKILL('office.mjs')}" open "<project>"`], says: /is closed/ }),
  [`${SKILL('office.mjs')}" welcome "<project>"`]: sh({ says: /WELCOME/, then: `${SKILL('office.mjs')}" close "$PROJECT"` }),
  'node bin/office.mjs <project>': server(),
  'node bin/shape.mjs <project> try --file new.json    # show before and after, write nothing': sh({ says: /After:/ }),
  // without --yes only a typed yes will do, and a test has no terminal: run up to the point where it says so
  'node bin/shape.mjs <project> write --file new.json  # write after you type yes': sh({ exit: 1, says: /yes/i }),
  'node bin/shape.mjs <project> undo                   # take the last write back': sh({ before: ['node bin/shape.mjs <project> write --file new.json --yes'], exit: 1, says: /yes/i }),
  'node bin/shape.mjs <project>                        # show the layout': sh({ says: /usual layout/ }),
  [`${SKILL('search.mjs')}" "<project>" <<'OFFICE_QUESTION'\nWhen are invoices sent out?\nOFFICE_QUESTION`]: sh({ exit: 1, says: /say yes on the welcome page/ }),
  [`${SKILL('like.mjs')}" "<project>" <<'OFFICE_WORDS'\nsign, signage, signboard\nOFFICE_WORDS`]: sh(),
  [`${SKILL('newcomers.mjs')}" "<project>"`]: sh(),
  [`${SKILL('newcomers.mjs')}" "<project>" "<name>" "<room or keep>"`]: sh({ exit: 1, says: /No agent has that name/ }), // the page's placeholders, typed as they stand
  [`${SKILL('newcomers.mjs')}" "<project>" who`]: sh(),
  [`${SKILL('week.mjs')}" "<project>"`]: sh({ says: /Nothing was changed/ }),
  [`${SKILL('week.mjs')}" "<project>" on`]: sh({ says: /On\./ }),
  [`${SKILL('shape.mjs')}" "<project>"`]: sh(),
  [`${SKILL('shape.mjs')}" "<project>" try <<'OFFICE_LAYOUT'\n{"groups":[{"name":"Guests","why":"You said they get the invitations"},{"name":"Venue"},{"name":"Thank-you notes","later":true}],"jobs":[{"text":"Send the invitations","group":"Guests"}],"steps":[{"name":"Invited","file":"guests.csv"},{"name":"Paid","fill":"a list of payments"}]}\nOFFICE_LAYOUT`]: sh(),
  [`${SKILL('shape.mjs')}" "<project>" undo`]: sh({ exit: 1, says: /nothing to take back/ }),
  [`${SKILL('cloud.mjs')}" "<project>" start <<'OFFICE_CLOUD'\n{"name":"Nora","job":"build the booking form","role":"builder","lead":"Pip"}\nOFFICE_CLOUD`]: sh({ says: /Written down/ }),
  [`${SKILL('cloud.mjs')}" "<project>" news <<'OFFICE_CLOUD'\n{"name":"Nora"}\nOFFICE_CLOUD`]: sh({ before: [`${SKILL('cloud.mjs')}" "<project>" start <<'OFFICE_CLOUD'\n{"name":"Nora","job":"build the booking form","role":"builder","lead":"Pip"}\nOFFICE_CLOUD`], says: /Written down/ }),
  [`${SKILL('cloud.mjs')}" "<project>" waiting <<'OFFICE_CLOUD'\n{"name":"Nora"}\nOFFICE_CLOUD`]: sh({ before: [`${SKILL('cloud.mjs')}" "<project>" start <<'OFFICE_CLOUD'\n{"name":"Nora","job":"build the booking form","role":"builder","lead":"Pip"}\nOFFICE_CLOUD`], says: /Written down/ }),
  [`${SKILL('cloud.mjs')}" "<project>" end <<'OFFICE_CLOUD'\n{"name":"Nora"}\nOFFICE_CLOUD`]: sh({ before: [`${SKILL('cloud.mjs')}" "<project>" start <<'OFFICE_CLOUD'\n{"name":"Nora","job":"build the booking form","role":"builder","lead":"Pip"}\nOFFICE_CLOUD`], says: /Written down/ }),
  [`${SKILL('notes.mjs')}" got "<project>" "<ids>"`]: sh({ exit: 1 }), // the page's placeholder, typed as it stands
  [`${SKILL('add.mjs')}" "<project>"`]: sh({ says: /Coming up/ }),
  [`${SKILL('add.mjs')}" "<project>" "Coming up" <<'OFFICE_ENTRY'\n{"text":"the Miller job","date":"2027-01-08"}\nOFFICE_ENTRY`]: sh({ says: /Added to Coming up/ }),
  // with no office open both say "closed" and end well
  [`${SKILL('notes.mjs')}" read "<project>"`]: sh({ says: /"off":true/ }),
  [`${SKILL('notes.mjs')}" wait "<project>"`]: sh({ says: /"off":true/ }),
  [`${SKILL('notes.mjs')}" ask "<project>" 30 <<'OFFICE_ASK'\nShall I draft the reply to the Miller order today?\nOFFICE_ASK`]: sh({ exit: 1, says: /switched off/ }),
  [`${SKILL('talk.mjs')}" wait "<project>"`]: sh({ says: /closed/ }),
  [`${SKILL('talk.mjs')}" say "<project>" <id> <<'OFFICE_ANSWER'\n{"look":{"cloth":"cardigan"}}\nOFFICE_ANSWER`]: sh({ says: /closed/ }),
};

const found = PAGES.flatMap((page) => commands(fs.readFileSync(path.join(ROOT, page), 'utf8')).map((command) => ({ page, command })));

test('every command on an office page is run here or has a line saying why not', () => {
  const unknown = found.filter((f) => !Object.hasOwn(COMMANDS, f.command)).map((f) => `${f.page}: ${f.command}`);
  assert.deepEqual(unknown, [], 'on a page, with no way to run it and no reason: add it to COMMANDS');
  const written = new Set(found.map((f) => f.command));
  assert.deepEqual(Object.keys(COMMANDS).filter((c) => !written.has(c)), [], 'in COMMANDS, but on no page');
  // a program of the office's own that is not run must still be where the page says
  for (const { page, command } of found) {
    const file = command.match(/^node ([\w./-]+\.mjs)/)?.[1];
    if (file) assert.ok(fs.existsSync(path.join(ROOT, folderOf(page), file)), `${page}: there is no ${file} in the folder where it is typed`);
  }
});

// Loaded into every node program the commands start: nothing but this computer can be reached.
const GUARD = `import net from 'node:net'; import dgram from 'node:dgram';
const near = (h) => h === undefined || h === 'localhost' || h === '::1' || String(h).startsWith('127.');
const real = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...a) {
  const first = Array.isArray(a[0]) ? a[0][0] : a[0];
  const host = typeof first === 'object' ? (first.path ? undefined : first.host) : typeof a[1] === 'string' ? a[1] : undefined;
  if (!near(host)) throw new Error('this test lets nothing reach ' + host);
  return real.apply(this, a);
};
dgram.Socket.prototype.send = () => { throw new Error('this test lets nothing be sent'); };
`;

// A copy of the office, a made-up HOME with the plugin in it, and a made-up project: new for every command.
function world() {
  const top = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'office-pages-')));
  const home = path.join(top, 'home'), project = path.join(top, 'project'), office = path.join(top, 'repo/office'), bin = path.join(top, 'bin'), tmp = path.join(top, 'tmp');
  const put = (file, text, mode) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text, mode ? { mode } : {}); };
  const own = path.join(ROOT, 'office'), copy = (to) => fs.cpSync(own, to, { recursive: true, filter: (f) => !['test', '.office', 'node_modules'].includes(path.basename(f)) });
  copy(office); copy(path.join(home, '.claude/plugins/cache/rulestop/rulestop/1.0.0/office')); copy(path.join(home, 'rulestop/office'));
  fs.mkdirSync(tmp, { recursive: true }); fs.mkdirSync(bin);
  fs.symlinkSync(process.execPath, path.join(bin, 'node'));
  for (const name of ['open', 'xdg-open', 'tailscale', 'claude', 'codex', 'git', 'curl', 'wget']) put(path.join(bin, name), '#!/bin/sh\necho "not in this test: $0" >&2\nexit 97\n', 0o755);
  put(path.join(bin, 'opener'), '#!/bin/sh\nexit 0\n', 0o755);
  put(path.join(top, 'guard.mjs'), GUARD);
  put(path.join(project, '.claude/agents/builder.md'), '---\nname: builder\ndescription: Builds the order page\n---\n');
  const env = { HOME: home, USERPROFILE: home, TMPDIR: tmp, PATH: `${bin}:/usr/bin:/bin`, LANG: 'C', OFFICE_OPENER: path.join(bin, 'opener'),
    NODE_OPTIONS: `--import=${pathToFileURL(path.join(top, 'guard.mjs')).href}`, CLAUDE_SKILL_DIR: path.join(office, 'skill/office'), PROJECT: project };
  return { top, home, project, office, env, put, gone: () => fs.rmSync(top, { recursive: true, force: true }) };
}
const filled = (w, command) => command
  .replaceAll('<project>', () => w.project).replaceAll('<my project>', () => w.project).replaceAll('<agent>', 'builder').replaceAll('<id>', '1')
  .replaceAll('/path/to/your/project', () => w.project).replaceAll('/path/to/a/new/folder', () => path.join(w.top, 'new')).replace(' [file]', '');

// what a command needs that the person would have made first
function prepare(w, command, entry) {
  const at = (f) => path.join(w.project, '.office', f);
  if (entry.what === 'voices') w.put(at('voices/lines.json'), '{ "builder": { "finished": "Done." } }\n');
  if (entry.what === 'music') { w.put(at('music/calm.mp3'), 'made up'); w.put(at('music/from.txt'), 'calm.mp3: made for this test.\n'); }
  if (entry.what === 'trade') w.put(at('business.json'), '{ "name": "Flower shop" }\n');
  if (entry.what === 'reader') { // the page's own example, put where the page says it goes
    const code = fs.readFileSync(path.join(ROOT, 'office/kit/a-reader.md'), 'utf8').match(/```js\n([\s\S]*?)```/)[1];
    w.put(path.join(w.office, 'src/readers/mine.mjs'), code);
    w.put(path.join(w.home, '.mytool/jobs/1.json'), JSON.stringify({ folder: w.project, agent: 'builder', status: 'running', updated: Date.now() }));
  }
  if ([command, ...(entry.before || [])].some((c) => c.includes('--file new.json'))) w.put(path.join(w.office, 'new.json'), '{ "name": "Flower shop" }\n');
  if (command.startsWith('rm -r ')) w.put(at('settings.json'), '{}\n');
  if (command.includes('add.mjs')) w.put(at('records/coming-up.json'), JSON.stringify({ v: 1, id: 'coming-up', kind: 'dates', name: 'Coming up', order: 1, entries: [] }));
}

function run(w, script, cwd) {
  return new Promise((done) => {
    const c = spawn('/bin/sh', ['-c', `set -e\n${script}`], { cwd, env: w.env, stdio: ['ignore', 'pipe', 'pipe'] });
    let said = ''; c.stdout.on('data', (d) => { said += d; }); c.stderr.on('data', (d) => { said += d; });
    const slow = setTimeout(() => c.kill('SIGKILL'), 30e3);
    c.on('exit', (code) => setTimeout(() => { clearTimeout(slow); c.stdout.destroy(); c.stderr.destroy(); done({ code, said }); }, 50));
  });
}
// starts it, asks for the page at the address it prints, then ends it as Ctrl+C would
async function serveAndStop(w, command, cwd) {
  const c = spawn('/bin/sh', ['-c', `exec ${command}`], { cwd, env: w.env, stdio: ['ignore', 'pipe', 'pipe'] });
  const gone = new Promise((ok) => c.on('exit', (code, signal) => ok({ code, signal })));
  let said = '';
  try {
    const url = await new Promise((ok, fail) => {
      const slow = setTimeout(() => fail(new Error(`no address after 20 s: ${said}`)), 20e3);
      const hear = (d) => { said += d; const m = said.match(/http:\/\/127\.0\.0\.1:\d+\//); if (m) { clearTimeout(slow); ok(m[0]); } };
      c.stdout.on('data', hear); c.stderr.on('data', hear);
      c.on('exit', () => { clearTimeout(slow); fail(new Error(`ended without an address: ${said}`)); });
    });
    const status = await new Promise((ok, fail) => http.get(url, { agent: false }, (res) => { res.resume(); ok(res.statusCode); }).on('error', fail));
    assert.ok(status === 200 || status === 302, `${status} ${said}`); // the first opening sends on to the welcome
  } finally {
    c.kill('SIGINT');
    const hard = setTimeout(() => c.kill('SIGKILL'), 5000);
    await gone; clearTimeout(hard);
  }
}

test('each command on an office page works as written', { skip: process.platform === 'win32', timeout: 300e3 }, async (t) => {
  const seen = new Set();
  for (const { page, command } of found) {
    const entry = COMMANDS[command];
    if (!entry?.how || seen.has(`${folderOf(page)} ${command}`)) continue;
    seen.add(`${folderOf(page)} ${command}`);
    await t.test(`${page}: ${command.split('\n')[0]}`, async (t) => {
      const w = world(), cwd = path.join(w.top, 'repo', folderOf(page));
      prepare(w, command, entry);
      // an office started in the background is closed also when the command went wrong
      if (command.includes('office.mjs" ')) t.after(() => run(w, filled(w, `${SKILL('office.mjs')}" close "<project>"`), cwd));
      t.after(w.gone);
      if (entry.how === 'server') return serveAndStop(w, filled(w, command), cwd);
      const { code, said } = await run(w, [...(entry.before || []), command, entry.then || ''].map((l) => filled(w, l)).join('\n'), cwd);
      assert.equal(code, entry.exit || 0, said);
      if (entry.says) assert.match(said, entry.says);
    });
  }
});
