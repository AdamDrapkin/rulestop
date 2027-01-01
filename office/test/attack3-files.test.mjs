// A pipe standing where the office keeps a file must not hang it, and the note of what was found is private and masked.
// Each look that could wait for ever is made in a program of its own, with a time limit.
import { fileURLToPath } from 'node:url';
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { makeProject, put } from './make.mjs';

const POSIX = { skip: process.platform === 'win32' && 'no pipes or file modes here' };
const PORT = 46000 + (process.pid % 500) * 2;
const src = (name) => JSON.stringify(new URL('../src/' + name, import.meta.url).href);
function inChild(p, code) {
  const r = spawnSync(process.execPath, ['--input-type=module', '-e', code, p.project, p.home], { encoding: 'utf8', timeout: 15000, killSignal: 'SIGKILL',
    env: { ...process.env, HOME: p.home, USERPROFILE: p.home, OFFICE_PORT: String(PORT) } });
  assert.equal(r.error?.code, undefined, 'it did not end in time');
  assert.equal(r.status, 0, r.stderr);
  return r.stdout.trim();
}
const pipe = (file) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.rmSync(file, { force: true }); assert.equal(spawnSync('mkfifo', [file]).status, 0); };
const office = (p, name) => path.join(p.project, '.office', name);
const KEYS = `const { keyOf, computerKey } = await import(${src('server.mjs')}); const { talkKey } = await import(${src('onboarding.mjs')});
const all = () => [keyOf(process.argv[1]), computerKey(process.argv[1]), talkKey(process.argv[1])];`;

test('a pipe in place of a key file is replaced by a new key', POSIX, () => {
  const p = makeProject(1);
  for (const name of ['key', 'computer-key', 'talk-key']) pipe(office(p, name));
  const keys = JSON.parse(inChild(p, `${KEYS} console.log(JSON.stringify(all()))`));
  for (const k of keys) assert.match(k, /^[0-9a-f]{48}$/);
  assert.ok(fs.lstatSync(office(p, 'key')).isFile());
});

test('keys that are plain files are kept from one look to the next', () => {
  const p = makeProject(1), [a, b] = inChild(p, `${KEYS} console.log(JSON.stringify(all())); console.log(JSON.stringify(all()))`).split('\n');
  assert.equal(a, b);
});

test('a pipe in place of the key does not hang the search for a running office', POSIX, () => {
  const p = makeProject(1); pipe(office(p, 'key'));
  assert.equal(inChild(p, `const { find } = await import(${src('running.mjs')}); console.log(JSON.stringify(await find(process.argv[1])))`), '[]');
});

test('a pipe in place of this computer’s own record of the office counts as no record', POSIX, () => {
  const p = makeProject(1);
  const YES = `const y = await import(${src('yes.mjs')});`;
  inChild(p, `${YES} y.sayYes(process.argv[1])`);
  assert.equal(inChild(p, `${YES} console.log(y.saidYes(process.argv[1]))`), 'true');
  const dir = path.join(process.env.RULESTOP_MEMORY, 'office');
  const mine = fs.readdirSync(dir).map((n) => path.join(dir, n)).find((f) => fs.readFileSync(f, 'utf8').includes(JSON.stringify(p.project)));
  pipe(mine);
  assert.equal(inChild(p, `${YES} console.log(y.saidYes(process.argv[1]))`), 'false');
});

// opening and closing in one program; the office it starts is a plain server, no model or coding tool
const OPEN = `const r = await import(${src('running.mjs')});
try { const o = await r.start(process.argv[1]); console.log(o.already); } finally { await r.stop(process.argv[1]); }`;

test('a pipe in place of the start lock or the start notes does not hold up opening', POSIX, () => {
  const p = makeProject(1);
  pipe(office(p, 'starting.lock')); pipe(office(p, 'starting.txt'));
  assert.equal(inChild(p, OPEN), 'false');
});

test('the office opens and closes as usual', () => {
  assert.equal(inChild(makeProject(1), OPEN), 'false');
});

const SNAP = `const { snapshot } = await import(${src('model.mjs')}); snapshot({ project: process.argv[1], home: process.argv[2] });`;
const mode = (f) => fs.statSync(f).mode & 0o777;

test('a pipe in place of found.json is replaced', POSIX, () => {
  const p = makeProject(1); pipe(office(p, 'found.json'));
  inChild(p, SNAP);
  assert.ok(fs.lstatSync(office(p, 'found.json')).isFile());
});

test('found.json is for its owner only, and one that was open is closed even when nothing changed', POSIX, () => {
  const p = makeProject(1), file = office(p, 'found.json');
  inChild(p, SNAP);
  assert.equal(mode(file), 0o600);
  fs.chmodSync(file, 0o644);
  inChild(p, SNAP);
  assert.equal(mode(file), 0o600);
});

test('found.json is masked, still lists what was found, and the agent’s own file is left as it was', () => {
  const p = makeProject(1), secret = 'ghp_' + 'a1B2'.repeat(6), agent = path.join(p.project, '.claude/agents/helper-2.md');
  put(agent, `---\nname: helper-2\ndescription: Deploys with ${secret}\ntools: Read\n---\nYou are helper 2.\n`);
  inChild(p, SNAP);
  const text = fs.readFileSync(office(p, 'found.json'), 'utf8');
  assert.ok(!text.includes(secret));
  assert.deepEqual(JSON.parse(text).agents.map((a) => a.name).sort(), ['helper-1', 'helper-2']);
  assert.ok(fs.readFileSync(agent, 'utf8').includes(secret));
});

test('a pipe in place of the key does not hang the command that shows the phone\'s code', { skip: process.platform === 'win32' }, () => {
  const p = makeProject(0);
  fs.mkdirSync(path.join(p.project, '.office'));
  fs.writeFileSync(office(p, 'settings.json'), JSON.stringify({ phone: 'my-computer.tail1234.ts.net' }));
  pipe(office(p, 'key'));
  // the command shows its code only on a screen, so it is told it has one
  const got = spawnSync(process.execPath, ['--import', 'data:text/javascript,process.stdout.isTTY=true', fileURLToPath(new URL('../bin/code.mjs', import.meta.url)), p.project], { encoding: 'utf8', timeout: 8000 });
  assert.equal(got.status, 1, String(got.signal)); assert.match(got.stderr, /no key yet/);
});
