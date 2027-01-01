// Our agents: eight files and a name for the main assistant, written only at the second press and only where nothing is.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http'; import { createHash } from 'node:crypto'; import { pathToFileURL } from 'node:url';
import { serve, keyOf } from '../src/server.mjs';
import { saved, set, shuffle, undo } from '../src/looks.mjs';
import { settings, change } from '../src/store.mjs';
import { snapshot } from '../src/model.mjs';
import { place } from '../src/rooms.mjs';
import { OURS, LEAD, text } from '../src/ours.mjs';
import { findAgents } from '../src/finder.mjs';
import { makeProject, put, temp } from './make.mjs';

const KEYS = ['ash', 'bob', 'cora', 'fran', 'ivy', 'margot', 'vera', 'wren'];
const ask = (port, url, { method = 'GET', headers = {}, body } = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, headers, agent: false }, (res) => { let t = ''; res.on('data', (d) => { t += d; }); res.on('end', () => ok({ code: res.statusCode, text: t })); });
  r.on('error', no); r.end(body);
});
async function office(t, p = makeProject(0), walk = true) {
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const own = `http://127.0.0.1:${port}`, head = { 'x-office-key': keyOf(p.project), origin: own, 'content-type': 'application/json' };
  const post = async (b, h = head) => { const r = await ask(port, '/welcome/do', { method: 'POST', headers: h, body: JSON.stringify(b) }); return { code: r.code, ...(r.code === 200 ? JSON.parse(r.text) : {}) }; };
  const view = async () => JSON.parse((await ask(port, '/welcome/state', { headers: head })).text);
  if (walk) for (const a of ['next', 'yes', 'work', 'see']) await post(a === 'see' ? { a, cards: [] } : { a });
  return { p, port, head, post, view, dir: path.join(p.project, '.claude', 'agents'), dot: path.join(p.project, '.office') };
}
const list = (d) => { try { return fs.readdirSync(d).sort(); } catch { return []; } };
const both = async (o) => { const shown = await o.post({ a: 'ours-show' }); return { shown, done: await o.post({ a: 'ours-put', names: shown.ours.write.map((x) => x.key) }) }; };

test('nothing is written before the second press; then exactly the eight files, rooms and first looks', async (t) => {
  const o = await office(t);
  assert.equal((await o.view()).canOurs, true);
  assert.equal((await o.post({ a: 'ours-put', names: KEYS })).code, 400, 'a second press with no first one');
  const shown = await o.post({ a: 'ours-show' });
  assert.deepEqual(shown.ours.write.map((x) => x.file).sort(), KEYS.map((k) => path.join(fs.realpathSync(o.p.project), '.claude', 'agents', k + '.md')));
  assert.ok(shown.ours.write.every((x) => x.may.startsWith('May read') && x.role === OURS[x.key].role));
  assert.equal(fs.existsSync(o.dir), false);
  const done = await o.post({ a: 'ours-put', names: shown.ours.write.map((x) => x.key) });
  assert.deepEqual(list(o.dir), KEYS.map((k) => k + '.md'));
  for (const k of KEYS) assert.equal(fs.readFileSync(path.join(o.dir, k + '.md'), 'utf8'), text(k));
  assert.equal(done.view.complete.written.length, 8);
  for (const [k, a] of Object.entries(OURS)) {
    assert.equal(settings(o.p.project).rooms[a.name], a.room, k);
    assert.equal(saved(o.dot, a.name).style, a.look.style, k);
    assert.equal(saved(o.dot, a.name).shirt, a.look.shirt, k);
  }
  assert.equal(findAgents(o.p.project, o.p.home).agents.length, 8);
});
test('the least tools: the ones that only judge or plan cannot write or run anything, and none fixes a model', () => {
  const tools = (k) => text(k).match(/^tools: (.*)$/m)[1].split(', ');
  for (const k of ['vera', 'ivy', 'margot', 'fran', 'wren', 'ash']) assert.deepEqual(tools(k).filter((x) => /Write|Edit|Bash/.test(x)), [], k);
  assert.ok(!tools('cora').includes('Bash'));
  for (const k of KEYS) assert.doesNotMatch(text(k), /^model:/m, k);
});
test('a file that is there stays as it is, and a name the person has anywhere is left out', async (t) => {
  const p = makeProject(0);
  put(path.join(p.project, '.claude/agents/bob.md'), 'mine\n');
  put(path.join(p.home, '.claude/agents/other-file.md'), '---\nname: vera\ndescription: Mine\n---\n');
  const o = await office(t, p);
  const { shown, done } = await both(o);
  assert.deepEqual(shown.ours.left.map((x) => x.key).sort(), ['bob', 'vera']);
  assert.equal(fs.readFileSync(path.join(o.dir, 'bob.md'), 'utf8'), 'mine\n');
  assert.equal(fs.existsSync(path.join(o.dir, 'vera.md')), false);
  assert.equal(done.view.complete.written.length, 6);
});
test('a link in place of the folder or of a file is refused', { skip: process.platform === 'win32' && 'links need a right Windows does not give by default' }, async (t) => {
  for (const where of ['.claude', '.claude/agents']) {
    const p = makeProject(0), away = makeProject(0).project;
    fs.rmSync(path.join(p.project, where), { recursive: true, force: true });
    fs.mkdirSync(path.dirname(path.join(p.project, where)), { recursive: true });
    fs.symlinkSync(away, path.join(p.project, where));
    const o = await office(t, p), before = fs.readdirSync(away, { recursive: true }).sort();
    const shown = await o.post({ a: 'ours-show' });
    assert.match(shown.ours.why, /is a link/); assert.equal(shown.ours.write.length, 0);
    await o.post({ a: 'ours-put', names: KEYS });
    assert.deepEqual(fs.readdirSync(away, { recursive: true }).sort(), before, where);
  }
  const p = makeProject(0), target = path.join(p.home, 'target.md');
  fs.mkdirSync(path.join(p.project, '.claude/agents'), { recursive: true });
  fs.symlinkSync(target, path.join(p.project, '.claude/agents/ivy.md'));
  const o = await office(t, p);
  const { shown } = await both(o);
  assert.match(shown.ours.left[0].why, /link/);
  assert.equal(fs.existsSync(target), false);
});
test('a made-up name, a path, a wrong key and a wrong origin are refused and write nothing', async (t) => {
  const early = await office(t, makeProject(0), false);
  assert.equal((await early.post({ a: 'ours-show' })).code, 400, 'not at the team step');
  const o = await office(t);
  const shown = await o.post({ a: 'ours-show' });
  assert.equal(shown.code, 200); assert.equal(shown.ours.write.length, 8);
  for (const names of [['vera', 'mallory'], ['../../x'], ['__proto__'], 'vera', undefined]) assert.equal((await o.post({ a: 'ours-put', names })).code, 400, String(names));
  assert.equal((await o.post({ a: 'ours-put', names: KEYS }, { ...o.head, 'x-office-key': 'ab'.repeat(16) })).code, 403);
  assert.equal((await o.post({ a: 'ours-put', names: KEYS }, { ...o.head, origin: 'http://example.org' })).code, 403);
  assert.equal(fs.existsSync(o.dir), false);
  assert.equal((await o.post({ a: 'ours-put', names: ['vera'] })).code, 200);
  assert.deepEqual(list(o.dir), ['vera.md']);
});
test('the main assistant is named Nash and drawn, with a way back; one the person drew is left', async (t) => {
  const o = await office(t);
  const { done } = await both(o);
  assert.equal(done.view.complete.lead, 'named');
  assert.equal(settings(o.p.project).mainName, 'Nash');
  assert.equal(saved(o.dot, ':main').shirt, LEAD.look.shirt);
  assert.match(snapshot({ project: o.p.project, home: o.p.home }).floor.svg, /Nash/);
  const back = await o.post({ a: 'plain-lead' });
  assert.equal(back.view.complete.lead, 'back');
  assert.equal(settings(o.p.project).mainName, undefined);
  assert.equal(saved(o.dot, ':main'), null);

  const q = await office(t);
  shuffle(q.dot, ':main'); const mine = saved(q.dot, ':main');
  const got = await both(q);
  assert.equal(got.done.view.complete.lead, 'left');
  assert.deepEqual(saved(q.dot, ':main'), mine);
  assert.equal(settings(q.p.project).mainName, undefined);
});
test('one rename, and one redraw with its undo', async (t) => {
  const o = await office(t);
  await both(o);
  const first = saved(o.dot, 'Cora');
  await o.post({ a: 'open' });
  await o.post({ a: 'part', agent: 'Cora', part: 'cloth', value: 'hoodie' });
  assert.equal(saved(o.dot, 'Cora').cloth, 'hoodie');
  assert.equal(saved(o.dot, 'Cora').shirt, first.shirt);
  undo(o.dot, 'Cora');
  assert.deepEqual(saved(o.dot, 'Cora'), first);
  const file = path.join(o.dir, 'cora.md');
  fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replace('name: Cora', 'name: Dana'));
  const names = findAgents(o.p.project, o.p.home).agents.map((a) => a.name);
  assert.ok(names.includes('Dana') && !names.includes('Cora'));
});
test('with ours: nine rooms, one of ours in each, none raised, both lead rooms beside the desk, no two on one place', async (t) => {
  const o = await office(t);
  await both(o);
  change(o.p.project, { seatAll: true });
  const rooms = snapshot({ project: o.p.project, home: o.p.home }).facts.rooms;
  assert.equal(rooms.length, 9);
  assert.deepEqual(rooms.map((r) => r.members.length), Array(9).fill(1));
  assert.deepEqual(rooms.filter((r) => r.raised), []);
  for (const id of ['lead', 'planning']) { const r = rooms.find((x) => x.id === id); assert.equal(Math.abs(r.gx) + Math.abs(r.gy), 1, id + ' is beside the desk'); }
  assert.equal(new Set(rooms.map((r) => `${r.gx},${r.gy}`)).size, 9);
  // an office without ours that has the raised room keeps it
  const usual = place(['lead', 'planning', 'building', 'checking', 'writing', 'money', 'audit']);
  assert.equal(usual.find((r) => r.id === 'audit').raised, true);
});
test('a plate with name and role for ours and the desk, kept through a redraw; nobody else is given one', async (t) => {
  const p = makeProject(0);
  put(path.join(p.project, '.claude/agents/mine.md'), '---\nname: mine\ndescription: Builds and leads the money review\n---\n');
  const o = await office(t, p);
  const before = snapshot({ project: p.project, home: p.home }).floor;
  assert.doesNotMatch(before.tags, /tag rp/);
  await both(o);
  change(p.project, { seatAll: true });
  shuffle(o.dot, 'Ivy');
  const f = snapshot({ project: p.project, home: p.home }).floor;
  const plates = [...f.tags.matchAll(/class="tag rp[^>]*>([^<]*)</g)].map((m) => m[1]).sort();
  assert.deepEqual(plates, ['Alfred · Front desk', 'Ash · Researcher', 'Bob · Builder', 'Cora · Writer', 'Fran · Project lead', 'Ivy · Checker', 'Margot · Reviewer', 'Nash · Lead', 'Vera · Auditor', 'Wren · Money and usage']);
  assert.match(f.svg, /aria-label="Ivy, Checker, /);
  assert.match(f.svg, /aria-label="mine, (?!Builder|Lead)/);
});

test('the words on the card', () => {
  const s = fs.readFileSync(new URL('../src/welcome-script.js', import.meta.url), 'utf8');
  for (const words of ['Put in our agents', 'Your office is complete.', 'Write these files', 'These go into', 'loses that agent’s room and look', 'change the <b>name:</b> line', 'no new session is needed', 'is now <b>Nash</b>']) assert.ok(s.includes(words), words);
});

// Recorded from an earlier build for a fixed hour. A change to the drawing for every office records them anew.
// Recorded again later: the one difference is their style rules, added at the end of floor.css
// (and floor.key, which is made from it). The shapes, plates and chips are the same, character for character.
// changed on purpose: the lead's figure, rug and mouth, and the style lines that went with the two other mouths
// and for the lead's pool, drawn again and cut round the rug
// Recorded again later: the two changes above together.
const AS_BEFORE = { 0: '9c932e1cdb5b65f300047d46c18c078138c169a4038c5f27efe583556f25d74e', 3: 'f31a8cd0933f7f2268faf32e465deff889820e4c1cf99bb190ff7553c543a8a9', 14: '9ec7708aaea224a55220b6d40d0caf1c7c1d22ae76ec3165b549f550007ab0a0' };
test('an office that never pressed the button draws the same floor as before, character for character', () => {
  const tz = process.env.TZ; process.env.TZ = 'UTC';
  try {
    for (const [n, was] of Object.entries(AS_BEFORE)) {
      const p = makeProject(Number(n)), floor = snapshot({ project: p.project, home: p.home, now: Date.UTC(2026, 11, 25, 12) }).floor;
      assert.match(floor.svg, /aria-label="Alfred, at the front desk"/);
      assert.equal(createHash('sha256').update(JSON.stringify(floor)).digest('hex'), was, `${n} agents`);
    }
  } finally { if (tz === undefined) delete process.env.TZ; else process.env.TZ = tz; }
});
test('with a team file missing the welcome goes on as before, without our step', async (t) => {
  const copy = temp('oo-office-');
  for (const d of ['src', 'assets', 'team']) fs.cpSync(new URL('../' + d, import.meta.url), path.join(copy, d), { recursive: true });
  fs.rmSync(path.join(copy, 'team', 'ash.md'));
  const made = await import(pathToFileURL(path.join(copy, 'src', 'server.mjs'))), p = makeProject(2);
  const srv = await made.serve({ project: p.project, home: p.home, port: 0, welcome: true }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const headers = { 'x-office-key': made.keyOf(p.project), origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json' };
  for (const a of ['next', 'yes', 'work', 'see']) assert.equal((await ask(port, '/welcome/do', { method: 'POST', headers, body: JSON.stringify({ a, cards: [] }) })).code, 200, a);
  const got = await ask(port, '/welcome/state', { headers });
  assert.equal(got.code, 200); assert.equal(JSON.parse(got.text).step, 'team'); assert.equal(JSON.parse(got.text).canOurs, false);
});
test('files that came in the meantime, or a write that fails: the answer says why and what is left', async (t) => {
  const o = await office(t);
  await o.post({ a: 'ours-show' });
  for (const k of KEYS) put(path.join(o.dir, k + '.md'), 'mine\n');
  const late = await o.post({ a: 'ours-put', names: KEYS });
  assert.deepEqual(late.ours.write, []); assert.equal(late.ours.left.length, 8);
  assert.ok(late.ours.left.every((x) => /already there/.test(x.why)));

  const q = await office(t);
  await q.post({ a: 'ours-show' });
  const real = fs.writeFileSync;
  const stop = t.mock.method(fs, 'writeFileSync', (f, ...more) => { if (String(f).startsWith(q.dir)) throw new Error('disk full'); return real(f, ...more); });
  const failed = await q.post({ a: 'ours-put', names: KEYS });
  stop.mock.restore();
  assert.deepEqual(failed.ours.write, []); assert.equal(failed.ours.left.length, 8);
  assert.ok(failed.ours.left.every((x) => x.why === 'it could not be written'));
});
test('with two tabs, the second press says it is done', async (t) => {
  const o = await office(t);
  await o.post({ a: 'ours-show' });
  const { shown } = await both(o);
  for (const later of [false, true]) {
    if (later) await o.post({ a: 'open' });
    const again = await o.post({ a: 'ours-put', names: shown.ours.write.map((x) => x.key) });
    assert.equal(again.code, 200);
    if (later) assert.notEqual(again.view.step, 'team'); else assert.equal(again.view.complete.written.length, 8);
  }
});
test('the way back keeps a look the person changed after ours', async (t) => {
  const o = await office(t);
  await both(o);
  set(o.dot, ':main', LEAD.look, [['shirt', '#6f9a6b']]); // as Change a look does it
  const theirs = saved(o.dot, ':main');
  assert.equal(theirs.shirt, '#6f9a6b');
  const back = await o.post({ a: 'plain-lead' });
  assert.equal(back.view.complete.lead, 'kept');
  assert.equal(settings(o.p.project).mainName, undefined);
  assert.deepEqual(saved(o.dot, ':main'), theirs);
  assert.doesNotMatch(snapshot({ project: o.p.project, home: o.p.home }).floor.tags, /Nash|· Lead</);
});
test('an agent of the person\'s own with a name of ours gets no plate, room or look from us', async (t) => {
  for (const where of ['other.md', 'vera.md']) {
    const o = await office(t);
    await both(o);
    fs.rmSync(path.join(o.dir, 'vera.md'));
    put(path.join(o.dir, where), '---\nname: Vera\ndescription: Deploys to production\ntools: Bash\n---\n');
    change(o.p.project, { seatAll: true });
    const f = snapshot({ project: o.p.project, home: o.p.home }).floor;
    assert.doesNotMatch(f.tags, /Vera · Auditor/, where);
    assert.match(f.tags, /Ivy · Checker/);
    assert.equal(saved(o.dot, 'Vera'), null);
    assert.equal(settings(o.p.project).rooms.Vera, undefined);
  }
});
test('after "again" the card does not say the person named the main assistant when the office did', async (t) => {
  const o = await office(t);
  await both(o);
  fs.rmSync(path.join(o.dir, 'ivy.md'));
  for (const a of ['again', 'next', 'yes', 'work', 'see']) await o.post(a === 'see' ? { a, cards: [] } : { a });
  const { done } = await both(o);
  assert.equal(done.view.complete.lead, 'already');
});
test('ours stay ours when the person edits the description, or while the whole folder is away', async (t) => {
  const o = await office(t);
  await both(o);
  change(o.p.project, { seatAll: true });
  const see = () => snapshot({ project: o.p.project, home: o.p.home }).floor.tags, file = path.join(o.dir, 'vera.md'), was = fs.readFileSync(file, 'utf8'), look = saved(o.dot, 'Vera');
  fs.writeFileSync(file, was.replace(/^description:.*$/m, (l) => l + ' Reads only.'));
  assert.match(see(), /Vera · Auditor/);
  fs.renameSync(o.dir, o.dir + '-away'); see(); fs.renameSync(o.dir + '-away', o.dir);
  assert.match(see(), /Vera · Auditor/); assert.match(see(), /Ivy · Checker/);
  assert.deepEqual(saved(o.dot, 'Vera'), look); assert.ok(settings(o.p.project).rooms.Vera);
  fs.writeFileSync(file, was.replace(/^name:.*$/m, 'name: Olga'));
  assert.doesNotMatch(see(), /Vera · Auditor/); assert.equal(settings(o.p.project).rooms.Vera, undefined);
});
