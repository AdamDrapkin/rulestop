// The made-up company: any size, the same from the same seed, read by the office with nothing wrong, and kept out of the
// person's own records. Then its clock, and that the office says it is simulated.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn, spawnSync } from 'node:child_process';
import { temp } from './make.mjs';
import { make, staff, plan, wake, FOLDER, No } from '../examples/company.mjs';
import { KINDS, NAMES } from '../examples/company-words.mjs';
import { dayFor } from '../examples/company-clock.mjs';
import { list as records } from '../src/records.mjs';
import { snapshot } from '../src/model.mjs';
import { workNow } from '../src/work/now.mjs';
import { pastOf } from '../src/past.mjs';
import { spendOf } from '../src/work/spend.mjs';

const BIN = fileURLToPath(new URL('../examples/company.mjs', import.meta.url));
const run = (args, env = {}) => spawnSync(process.execPath, [BIN, ...args.map(String)], { encoding: 'utf8', env: { ...process.env, ...env } });
const files = (dir) => fs.readdirSync(dir, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.join(e.parentPath, e.name)).sort();
// every file with its bytes; the records folder is named after where the project lies, so its name is left out
const bytes = (p) => files(p.out).map((f) => [path.relative(p.out, f).replace(path.basename(p.records), 'RECORDS'), fs.readFileSync(f, 'utf8')]);
const work = (p) => { const x = { project: p.project, home: p.home }; return workNow({ ...x, past: pastOf({ ...x, wait: true }), spend: spendOf({ ...x, wait: true }) }); };
const made = (agents, kind = 'plumber', seed = 1, more = {}) => make({ agents, kind, seed, out: path.join(temp('oo-made-'), 'c'), ...more });

test('every size from 1 to 150 has exactly that many, a lead for each three builders, and two head leads above six leads', () => {
  for (let n = 1; n <= 150; n++) {
    const s = staff(n);
    assert.equal(Object.values(s).reduce((a, b) => a + b), n); assert.ok(s.builder >= 1 && s.helper >= 0, String(n));
    if (n < 5) { assert.equal(s.lead + s.head, 0); continue; }
    assert.equal(s.lead, Math.ceil(s.builder / 3)); assert.equal(s.head, s.lead > 6 ? 2 : 0); assert.deepEqual([s.desk, s.money, s.auditor], [1, 1, 1]);
    const team = plan({ agents: n, kind: 'software', seed: 1, day: '2026-12-01' }).team;
    assert.equal(new Set(team.map((a) => a.name)).size, n);
    for (const l of team.filter((a) => a.role === 'lead')) { const crew = team.filter((a) => a.boss === l.name).length; assert.ok(crew >= 1 && crew <= 3); if (s.head) assert.match(l.boss, /^head-/); }
  }
  assert.equal(new Set(NAMES).size, 200);
});
test('the same seed gives the same company byte for byte, also an hour later; another seed or kind does not', () => {
  const now = new Date('2026-12-01T14:00:00').getTime(), a = bytes(made(25, 'clinic', 7, { now }));
  assert.deepEqual(bytes(made(25, 'clinic', 7, { now: now + 3600e3 })), a);
  assert.notDeepEqual(bytes(made(25, 'clinic', 8, { now })), a); assert.notDeepEqual(bytes(made(25, 'software', 7, { now })), a);
});
test('every kind at small and large sizes is read by the office with nothing wrong, every state is there and everyone is found', () => {
  for (const kind of Object.keys(KINDS)) for (const n of [1, 2, 5, 28, 150]) {
    const p = made(n, kind); wake(p);
    const w = work(p), c = p.company, at = `${kind} ${n}`;
    assert.deepEqual(w.wrong, [], at); assert.equal(w.tickets, c.tickets.length, at);
    assert.equal(new Set(c.tickets.map((t) => t.title)).size, c.tickets.length, at);
    for (const k of ['needs', 'planned', 'doing', 'stuck', 'finished', 'decisions', 'rules', 'progress', 'next', 'handovers', 'helpers', 'budget']) assert.ok(w[k].total > 0, `${at}: ${k}`);
    assert.ok(w.finished.today > 0 && w.finished.week > w.finished.today, at); assert.equal(w.unsure.total, 0, at);
    assert.ok(w.needs.lines.some((x) => x.text === c.tickets.find((t) => t.state === 'person').title), at);
    const working = new Set(c.jobs.filter((j) => j.end === 'working').map((j) => j.agent));
    assert.equal(w.doing.lines.filter((x) => x.live && x.who !== 'Your main assistant').length, working.size, at);
    const s = snapshot({ project: p.project, home: p.home });
    assert.equal(s.facts.found, n, at); assert.ok(!/Your business file/.test(s.slab), at); assert.match(s.name, /^Simulated: /);
  }
});
test('the program makes one, says it is simulated, and writes only under its folder', () => {
  const root = temp('oo-made-'), home = path.join(root, 'mine'), out = path.join(root, 'co'); fs.mkdirSync(home);
  const r = run(['--agents', 10, '--kind', 'shipping', '--seed', 4, '--out', out], { HOME: home, USERPROFILE: home });
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /^Simulated: .*\n10 simulated agents/);
  assert.deepEqual(fs.readdirSync(home), []); assert.deepEqual(fs.readdirSync(root).sort(), ['co', 'mine']);
  assert.deepEqual(fs.readdirSync(out).sort(), [FOLDER, 'company.json', 'home']);
});
test('a folder that holds anything is refused and left as it was; an empty one is taken', () => {
  const root = temp('oo-made-'), full = path.join(root, 'full'), empty = path.join(root, 'empty'), file = path.join(root, 'file'), link = path.join(root, 'link');
  fs.mkdirSync(full); fs.writeFileSync(path.join(full, '.hidden'), 'mine'); fs.mkdirSync(empty); fs.writeFileSync(file, 'mine'); fs.symlinkSync(path.join(root, 'gone'), link);
  for (const out of [full, file, link]) { const r = run(['--agents', 1, '--kind', 'plumber', '--out', out]); assert.equal(r.status, 1, out); assert.match(r.stderr, /Nothing was written/); }
  assert.deepEqual(fs.readdirSync(full), ['.hidden']); assert.equal(fs.readFileSync(file, 'utf8'), 'mine'); assert.ok(!fs.existsSync(path.join(root, 'gone')));
  assert.equal(run(['--agents', 1, '--kind', 'plumber', '--out', empty]).status, 0);
  assert.equal(run(['--agents', 1, '--kind', 'plumber', '--out', empty]).status, 1);
});
test('never in the person\'s own records, also not through a link or a folder they moved them to', () => {
  const root = temp('oo-made-'), home = path.join(root, 'mine'), moved = path.join(root, 'moved'), link = path.join(root, 'link');
  for (const d of ['.claude/projects', '.codex/sessions']) fs.mkdirSync(path.join(home, d), { recursive: true });
  fs.mkdirSync(moved); fs.symlinkSync(path.join(home, '.claude'), link);
  const before = files(root), env = { HOME: home, USERPROFILE: home, CLAUDE_CONFIG_DIR: moved, CODEX_HOME: '' };
  for (const out of ['mine/.claude/projects/x', 'mine/.claude/projects', 'mine/.codex/sessions/x', 'link/projects/x', 'moved/x', 'moved']) {
    const r = run(['--agents', 2, '--kind', 'plumber', '--out', path.join(root, out)], env); assert.equal(r.status, 1, out); assert.match(r.stderr, /your own records/, out);
  }
  assert.deepEqual(files(root), before);
});
test('wrong words are refused in one sentence and nothing is written', () => {
  const root = temp('oo-made-'), out = path.join(root, 'c'), good = { agents: 3, kind: 'plumber', seed: 1 };
  for (const bad of [{ agents: 0 }, { agents: 151 }, { agents: 1.5 }, { agents: '3' }, { kind: 'zoo' }, { kind: 'constructor' }, { seed: -1 }, { day: '2026-02-30' }, { day: 'today' }]) assert.throws(() => make({ ...good, ...bad, out }), No, JSON.stringify(bad));
  for (const args of [[], ['--agents', '3'], ['--agents', 'x', '--kind', 'plumber', '--out', out], ['--agents', '3', '--kind', 'plumber', '--out'], ['--agents', '3', '--agents', '4', '--kind', 'plumber', '--out', out], ['--nope', '1'], ['x']]) { const r = run(args); assert.equal(r.status, 1); assert.match(r.stderr, /\nUse: node examples\/company\.mjs/); }
  assert.deepEqual(fs.readdirSync(root), []);
});

const look = (p) => snapshot({ project: p.project, home: p.home });
test('the clock: a day has starts, a stall, an alert, a question and ends, at one agent as at sixty, and can be played again', () => {
  for (const n of [1, 10, 60]) {
    const p = made(n), day = dayFor(p), marks = {};
    for (let round = 0; round < 2; round++) {
      let i = 0;
      const until = (h) => { while (i < day.list.length && day.list[i].h <= h) day.list[i++].run(); day.time(h); return look(p); };
      const morning = until(8); assert.equal(morning.lists.done.length, 0); assert.equal(morning.lists.running.length, 1); assert.deepEqual(morning.lists.stopped, []);
      const eleven = until(11); assert.ok(eleven.lists.running.length > 1); assert.equal(eleven.lists.stuck.length, 0);
      const noon = until(12), silent = work(p).stuck.lines.filter((x) => /^No word since/.test(x.why[0]));
      assert.equal(silent.length, 1);
      // with more at work than seats, the office of today leaves the silent one off the floor; the dashboard has it
      if (n <= 12) assert.equal(noon.lists.stuck.length, 1);
      assert.equal(noon.lists.stopped.length, 1); assert.match(noon.lists.stopped[0].what, /simulated/i);
      const one = until(13); assert.ok(one.lists.needs.some((x) => x.what === 'Claude Code asked you a question.'));
      const three = until(15); assert.equal(three.lists.stuck.length, 0); assert.ok(!three.lists.needs.some((x) => x.what === 'Claude Code asked you a question.'));
      const evening = until(18), today = p.company.jobs.filter((j) => !j.days);
      assert.equal(evening.lists.running.length, 0); assert.equal(evening.lists.done.length, today.filter((j) => j.end !== 'error').length); assert.equal(i, day.list.length);
      assert.match(evening.name, /^Simulated 18:00: /);
      const w = work(p); assert.deepEqual(w.wrong, []); assert.equal(w.tickets, p.company.tickets.length);
      assert.equal(w.finished.lines.filter((x) => x.ticket && x.day === w.today).length, p.company.tickets.filter((t) => ['finished', 'running'].includes(t.state) && !t.days).length);
      marks[round] = [evening.lists.done.length, w.finished.week, w.progress.total];
    }
    assert.deepEqual(marks[0], marks[1], 'a second day is as the first');
  }
});
test('the office says it is simulated: in its name, on the dashboard, for every agent, and on what was stopped or asked', () => {
  const p = made(25, 'software', 3); wake(p);
  const s = look(p), people = Object.entries(s.cards).filter(([k]) => k.startsWith('p:') && k !== 'p::main');
  assert.match(s.name, /^Simulated: /); assert.ok(people.length > 0);
  for (const [k, html] of people) assert.match(html, /<dt>What it does<\/dt><dd>Simulated /, k);
  assert.match(records(p.project).parts[0].entries[0].text, /^Everything here is simulated/);
  for (const x of s.lists.stopped) assert.match(x.what, /simulated/i);
  assert.ok(s.lists.needs.some((x) => /^Simulated question/.test(x.what)));
  // when its business file is lost, the folder still says it
  fs.rmSync(path.join(p.project, '.office/business.json')); assert.equal(look(p).name, FOLDER);
});
test('the clock program shows a changing office, reads nothing of the person\'s and leaves nothing behind', { timeout: 40e3 }, async (t) => {
  const home = temp('oo-mine-'), tmp = temp('oo-tmp-');
  fs.mkdirSync(path.join(home, '.claude/agents'), { recursive: true }); fs.writeFileSync(path.join(home, '.claude/agents/mine.md'), '---\nname: my-own-agent\ndescription: Writes the docs\n---\n');
  const child = spawn(process.execPath, [fileURLToPath(new URL('../examples/company-clock.mjs', import.meta.url)), '--agents', '10', '--seconds', '8', '--once'], { env: { ...process.env, HOME: home, USERPROFILE: home, CLAUDE_CONFIG_DIR: path.join(home, '.claude'), TMPDIR: tmp, TEMP: tmp, TMP: tmp } });
  t.after(() => child.kill('SIGKILL'));
  let out = ''; child.stdout.on('data', (d) => { out += d; });
  while (!/#k=\w+\n/.test(out)) await new Promise((r) => setTimeout(r, 50));
  const [, origin, key] = out.match(/(http:\/\/127\.0\.0\.1:\d+)\/#k=(\w+)/), seen = new Set(), names = new Set();
  for (const end = Date.now() + 25e3; Date.now() < end && !names.has('18:00');) {
    const s = await (await fetch(origin + '/state.json', { headers: { 'x-office-key': key } })).json();
    assert.ok(!JSON.stringify(s).includes('my-own-agent')); assert.match(s.name, /^Simulated/);
    for (const m of JSON.stringify(s).matchAll(/tag sg sg-(\w+)/g)) seen.add(m[1]);
    names.add(s.name.match(/\d\d:\d\d/)?.[0]); if (s.lists.stopped.length) seen.add('alert');
    await new Promise((r) => setTimeout(r, 120));
  }
  assert.deepEqual([...seen].sort(), ['alert', 'done', 'error', 'need', 'silent']); assert.ok(names.size > 8, [...names].join());
  if (process.platform === 'win32') return; // it cannot be told to close there, only ended
  const gone = new Promise((ok) => child.on('exit', ok)); child.kill('SIGINT'); await gone;
  assert.deepEqual(fs.readdirSync(tmp), []); assert.deepEqual(files(home).map((f) => path.basename(f)), ['mine.md']);
});
test('the measuring program opens the office at each size and says what is left out', () => {
  const r = spawnSync(process.execPath, [fileURLToPath(new URL('../examples/company-measure.mjs', import.meta.url)), '1,10', 'software'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  const got = r.stdout.trim().split('\n').map((l) => JSON.parse(l)); assert.deepEqual(got.map((x) => x.agents), [1, 10]);
  for (const x of got) { assert.equal(x.everyone.seated, x.agents); assert.ok(x.asItComes.page.middle > 0 && x.asItComes.kb > 0 && x.work.kb > 0 && x.work.tickets > 0); }
});
