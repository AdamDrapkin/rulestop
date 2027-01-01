// Over the whole office, nobody and nothing is counted in two places that exclude each other, and one name of a count
// means one thing wherever it stands.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put, run, end, mainLog, session } from './make.mjs';

const today = new Date().toLocaleDateString('en-CA');
function office() {
  const p = makeProject(4); session(p); mainLog(p);
  const ticket = (n, title, head) => put(`${p.project}/tickets/0${n}-t.md`, `# ${title}\n${head}\n`);
  ticket(1, 'Set the price of sage', 'Status: open\nOwner: helper-1\nWaiting for: person');
  ticket(2, 'Choose the compost', 'Status: claimed\nOwner: helper-1\nWaiting for: person');
  ticket(3, 'Order the boxes', 'Status: open');
  ticket(4, 'Paint the sign', `Status: resolved\nOwner: helper-2\nFinished: ${today}`);
  run(p, 'helper-3', { title: 'ring the mill', ageSec: 1500 });
  run(p, 'helper-4', { title: 'count the ferns' }); end(p, 'helper-4');
  return p;
}
async function read(t) {
  const p = office(), srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const get = async (url) => (await fetch(`http://127.0.0.1:${srv.address().port}${url}`, { headers: { 'x-office-key': keyOf(p.project) } })).json();
  for (;;) { const w = await get('/work.json'); if (!w.reading && !w.spend.reading) return { w, s: await get('/state.json') }; }
}
const part = (s, id) => s.slab.split(/<(?:section|div) class="(?:sec|paper|done)/).find((x) => x.includes(`data-p="${id}"`)) || '';

test('a ticket stands in one list; one that waits for the owner stands under Needs you only', async (t) => {
  const { w } = await read(t), texts = (k) => w[k].lines.map((x) => x.text);
  for (const title of ['Set the price of sage', 'Choose the compost']) {
    assert.ok(texts('needs').includes(title), title);
    for (const k of ['planned', 'doing', 'stuck', 'finished', 'unsure']) assert.ok(!texts(k).includes(title), `${title} is also in ${k}`);
  }
  const files = ['needs', 'planned', 'doing', 'stuck', 'finished', 'unsure'].flatMap((k) => w[k].lines.filter((x) => x.ticket).map((x) => x.file));
  assert.equal(new Set(files).size, files.length, files.join());
});
test('a silent agent stands under Stuck only, with "No word since"', async (t) => {
  const { w, s } = await read(t), mine = w.stuck.lines.filter((x) => x.who === 'helper-3');
  assert.equal(mine.length, 1); assert.match(mine[0].why.join('. '), /^No word since (\w+ \d+, )?\d\d:\d\d$/); assert.ok(!mine[0].told, 'the time is said twice');
  assert.ok(!s.slab.includes('<h2>Silent</h2>'), 'a second section counts the silent again');
  assert.match(part(s, 'w-stuck'), /helper-3/);
  assert.ok(!w.doing.lines.some((x) => x.who === 'helper-3'));
});
test('"finished, 7 days" counts tickets everywhere; helper jobs have their own count beside it', async (t) => {
  const { w, s } = await read(t);
  assert.equal(w.finished.week, 1); assert.equal(w.finished.total, 1); assert.equal(w.finished.today, 1);
  assert.deepEqual(w.finished.helperJobs, { today: 1, week: 1 });
  assert.match(part(s, 'w-finished'), /1 today, 1 in 7 days/);
});
test('nobody is both running and stuck on the floor\'s lists', async (t) => {
  const { w, s } = await read(t), running = new Set(s.lists.running.map((x) => x.card));
  assert.deepEqual(s.lists.stuck.map((x) => x.card).filter((c) => running.has(c)), []);
  const doing = new Set(w.doing.lines.map((x) => x.id));
  assert.deepEqual(w.stuck.lines.filter((x) => doing.has(x.id)), []);
});
