// Stuck work still unmended 15 minutes on is told once more. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
let browser;
test.after(() => browser?.close());
// a stand-in for the computer's notices, and a clock the test can push on; the push is kept through a reload
const fake = () => { window.shown = []; window.Notification = class { constructor(t, o) { window.shown.push(o?.body); } static get permission() { return 'granted'; } };
  document.hasFocus = () => false; const real = Date.now; Date.now = () => real() + Number(localStorage.getItem('skew') || 0); };
const STUCK = 'Work is stuck.', NEED = 'Someone needs you.';
const ev = (type) => ({ id: type + ':a:1', type, text: 'a job', who: 'Helper', at: null, card: 'p:a' });

async function open(t, first = [], notices = true) {
  browser ||= await (await import(lib)).default.chromium.launch();
  const p = makeProject(1); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const context = await browser.newContext(), page = await context.newPage();
  t.after(() => context.close());
  await context.addInitScript(fake);
  if (notices) await context.addInitScript(() => localStorage.setItem('office-notify', '1'));
  let events = first;
  await page.route('**/state.json', async (r) => { try { const res = await r.fetch(); await r.fulfill({ response: res, json: { ...await res.json(), events } }); } catch { } });
  page.setDefaultTimeout(8000);
  const ready = () => page.waitForFunction(() => window.officeAlerts && window.officeEvents);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`);
  await ready();
  const o = {
    page,
    say: (next) => { events = next; return page.evaluate((e) => window.officeTake(e), next); },
    pass: async (minutes) => { await page.evaluate(([m, e]) => { localStorage.setItem('skew', Number(localStorage.getItem('skew') || 0) + m * 60000); window.officeTake(e); }, [minutes, events]); },
    shown: () => page.evaluate(() => window.shown),
    name: () => page.getAttribute('#bell', 'aria-label'),
    look: async () => { await page.click('#bell'); await page.keyboard.press('Escape'); },
    reload: async () => { await page.reload(); await ready(); },
  };
  return o;
}

test('ring again: once when stuck appears, once more at 15 minutes, never a third; seen counts again', skip, async (t) => {
  const o = await open(t);
  await o.say([ev('stuck')]);
  assert.deepEqual(await o.shown(), [STUCK]);
  await o.look();
  assert.equal(await o.name(), 'Alerts, none new');
  await o.pass(14);
  assert.equal((await o.shown()).length, 1);
  assert.equal(await o.name(), 'Alerts, none new');
  await o.pass(1);
  assert.deepEqual(await o.shown(), [STUCK, STUCK]);
  assert.equal(await o.name(), 'Alerts, 1 new');
  await o.look(); await o.pass(16); await o.pass(60);
  assert.equal((await o.shown()).length, 2);
  assert.equal(await o.name(), 'Alerts, none new');
});
test('ring again: a question is never told twice, nor work that is gone; work that comes back is new', skip, async (t) => {
  const o = await open(t);
  await o.say([ev('need')]); await o.look(); await o.pass(16);
  assert.deepEqual(await o.shown(), [NEED]);
  assert.equal(await o.name(), 'Alerts, none new');
  await o.say([ev('stuck')]); await o.look(); await o.say([]); await o.pass(16);
  assert.deepEqual(await o.shown(), [NEED, STUCK]);
  assert.equal(await o.name(), 'Alerts, none new');
  await o.say([ev('stuck')]);
  assert.deepEqual(await o.shown(), [NEED, STUCK, STUCK], 'back again: a new one');
  await o.pass(14);
  assert.equal((await o.shown()).length, 3);
  await o.pass(1);
  assert.equal((await o.shown()).length, 4);
});
test('ring again: there when the page opened, and a reload keeps the time', skip, async (t) => {
  const o = await open(t, [ev('stuck')]);
  assert.deepEqual(await o.shown(), []);
  await o.look(); await o.pass(10); await o.reload(); await o.pass(4);
  assert.deepEqual(await o.shown(), []);
  await o.pass(1);
  assert.deepEqual(await o.shown(), [STUCK]);
  assert.equal(await o.name(), 'Alerts, 1 new');
  await o.reload(); await o.pass(30);
  assert.deepEqual(await o.shown(), []);
});
test('ring again: the 15 minutes run from the ring, and with notices off it only counts again', skip, async (t) => {
  const o = await open(t, [], false);
  await o.say([ev('stuck')]); await o.look(); await o.pass(15);
  assert.equal(await o.name(), 'Alerts, 1 new');
  await o.look(); await o.pass(30);
  assert.equal(await o.name(), 'Alerts, none new');
  assert.deepEqual(await o.shown(), []);
  await o.say([{ ...ev('stuck'), id: 'stuck:b:1' }]); await o.pass(10);
  await o.page.click('#notify'); await o.say([ev('stuck'), { ...ev('stuck'), id: 'stuck:b:1' }]);
  assert.deepEqual(await o.shown(), [STUCK], 'first ring, late');
  await o.pass(14);
  assert.equal((await o.shown()).length, 1);
  await o.pass(1);
  assert.equal((await o.shown()).length, 2);
});
