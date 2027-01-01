// A made-up hour in a new project: a stand-in agent writes what a real one writes (tickets, its tools' records, notes) and
// nobody types a line. After every step Planned, In progress ("Running now"), Finished and Stuck are exactly what happened.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { serve, keyOf } from '../src/server.mjs';
import { snapshot } from '../src/model.mjs';
import { makeProject, put, session, SECRET } from './make.mjs';

// the made-up clock: only Date is made up, so the server and every file the stand-in writes agree on the time
const START = new Date(2026, 2, 10, 9, 0, 0).getTime();

const ask = (port, url, headers) => new Promise((ok, no) => {
  http.get({ host: '127.0.0.1', port, path: url, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text })); }).on('error', no);
});

function standIn(p) {
  const stamp = (f) => { const t = new Date(); fs.utimesSync(f, t, t); };
  const write = (f, text) => { put(f, text); stamp(f); };
  const add = (f, entry) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.appendFileSync(f, JSON.stringify({ timestamp: new Date().toISOString(), ...entry }) + '\n'); stamp(f); };
  const record = (id) => path.join(p.records, 'sess1/subagents', `agent-${id}`);
  const says = (stop, content = [{ type: 'text', text: SECRET }]) => ({ type: 'assistant', message: { role: 'assistant', stop_reason: stop, content } });
  const uses = (name) => says('tool_use', [{ type: 'tool_use', name, input: { text: SECRET } }]);
  return {
    note: (file, text) => write(path.join(p.project, file), text),
    ticket(file, title, head) {
      const all = { Status: 'open', Owner: '', 'Blocked by': 'none', ...head };
      this.note(`tickets/${file}.md`, `${Object.entries(all).map(([k, v]) => `${k}: ${v}`).join('\n')}\n\n## Goal\n${title}\n`);
    },
    main(tool) { session(p); add(path.join(p.records, 'sess1.jsonl'), uses(tool)); },
    mainEnds() { session(p, { status: 'idle' }); add(path.join(p.records, 'sess1.jsonl'), says('end_turn')); },
    helper(id, agent, title) { write(record(id) + '.meta.json', JSON.stringify({ agentType: agent, description: title, toolUseId: id })); add(record(id) + '.jsonl', uses('Read')); },
    step: (id) => add(record(id) + '.jsonl', uses('Edit')),
    ends: (id) => add(record(id) + '.jsonl', says('end_turn')),
    errs: (id) => add(record(id) + '.jsonl', { type: 'assistant', isApiErrorMessage: true, message: { role: 'assistant', content: [] } }),
  };
}

const PAGE = 'Build the order page', PRICES = 'Write the price list', MENU = 'Print the spring menu', PHOTOS = 'Take new photos';

test('a made-up hour: after every step the four lists are true, and nobody typed a line', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: START });
  const p = makeProject(0), agent = standIn(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  const port = srv.address().port, key = keyOf(p.project);
  const at = (minute) => t.mock.timers.setTime(START + minute * 60e3);

  // /work.json and the page made at the same moment, held against what happened
  async function check(step, want) {
    let w;
    do { const r = await ask(port, '/work.json', { 'x-office-key': key }); assert.equal(r.code, 200, r.text); w = JSON.parse(r.text); } while (w.reading || w.spend.reading);
    const lines = (list) => list.lines.map((x) => `${x.who || '-'}: ${x.text}`).sort();
    const got = { planned: lines(w.planned), doing: lines(w.doing), finished: lines(w.finished), stuck: lines(w.stuck) };
    const sorted = Object.fromEntries(Object.entries(want).filter(([k]) => k !== 'floor').map(([k, v]) => [k, [...v].sort()]));
    assert.deepEqual(got, sorted, step);
    // "finished" counts tickets; agent jobs are listed with them and counted beside them
    for (const k of Object.keys(sorted)) assert.equal(w[k].total + (k === 'finished' ? w.finished.helperJobs.week : 0), sorted[k].length, `${step}: the count of ${k}`);
    assert.equal(w.finished.today + w.finished.helperJobs.today, sorted.finished.length, `${step}: finished today`);
    const s = snapshot({ project: p.project, home: p.home });
    // "Running now" on the page is who is at work, one line for each
    assert.deepEqual(s.lists.running.map((x) => x.who).sort(), [...want.floor].sort(), `${step}: Running now`);
    const section = (name) => s.slab.split(`data-p="${name}"`)[1]?.split('</section>')[0] || '';
    for (const [name, list] of [['w-planned', sorted.planned], ['w-stuck', sorted.stuck], ['w-finished', w.finished.lines.filter((x) => x.ticket)]]) {
      const count = name === 'w-finished' ? (list.length ? `${list.length} today, ${list.length} in 7 days` : 'None') : String(list.length || 'None');
      assert.ok(section(name).includes(`<span class="big">${count}</span>`), `${step}: ${name} on the page says ${count}: ${section(name).slice(0, 200)}`);
    }
    assert.ok(!fs.existsSync(path.join(p.project, '.office/records')), `${step}: something was typed or stored`);
  }

  // minute 0: the session writes its plan as tickets
  agent.main('Write');
  agent.ticket('01-order-page', PAGE, {}); agent.ticket('02-price-list', PRICES, {}); agent.ticket('03-menu', MENU, { 'Blocked by': '02' });
  await check('minute 0', { planned: [`-: ${PAGE}`, `-: ${PRICES}`, `-: ${MENU}`], doing: ['Your main assistant: Writing changes'], finished: [], stuck: [], floor: ['Your main assistant'] });

  // minute 5: one ticket is claimed and given to a helper; a second helper does a job that has no ticket
  at(5);
  agent.ticket('01-order-page', PAGE, { Status: 'claimed', Owner: 'builder' });
  agent.helper('b1', 'builder', PAGE); agent.helper('c1', 'checker', 'check the old prices'); agent.main('Task');
  await check('minute 5', { planned: [`-: ${PRICES}`, `-: ${MENU}`], doing: [`builder: ${PAGE}`, 'checker: Check the old prices', 'Your main assistant: Handing out work'], finished: [], stuck: [], floor: ['Your main assistant', 'builder', 'checker'] });

  // minute 20: both helpers end, the ticket is not yet marked; another helper claims a ticket and an error ends it
  at(20);
  agent.ends('b1'); agent.ends('c1');
  agent.ticket('02-price-list', PRICES, { Status: 'claimed', Owner: 'writer' });
  agent.helper('w1', 'writer', PRICES); agent.errs('w1'); agent.main('Task');
  await check('minute 20', { planned: [`-: ${MENU}`], doing: [`builder: ${PAGE}`, 'Your main assistant: Handing out work'], finished: ['checker: Check the old prices'], stuck: [`writer: ${PRICES}`], floor: ['Your main assistant'] });

  // minute 22: the same job is given out again
  at(22);
  agent.helper('w2', 'writer', PRICES);
  await check('minute 22', { planned: [`-: ${MENU}`], doing: [`builder: ${PAGE}`, `writer: ${PRICES}`, 'Your main assistant: Handing out work'], finished: ['checker: Check the old prices'], stuck: [], floor: ['Your main assistant', 'writer'] });

  // minute 35: the second try ends well; its ticket is still marked claimed. The first ticket is now resolved
  at(35);
  agent.ends('w2');
  agent.ticket('01-order-page', PAGE, { Status: 'resolved', Owner: 'builder', Finished: '2026-03-10' });
  agent.main('Edit');
  await check('minute 35', { planned: [`-: ${MENU}`], doing: [`writer: ${PRICES}`, 'Your main assistant: Writing changes'], finished: [`builder: ${PAGE}`, 'checker: Check the old prices'], stuck: [], floor: ['Your main assistant'] });

  // minute 40: the second ticket is resolved, which frees the third; its helper starts
  at(40);
  agent.ticket('02-price-list', PRICES, { Status: 'resolved', Owner: 'writer', Finished: '2026-03-10' });
  agent.ticket('03-menu', MENU, { Status: 'claimed', Owner: 'printer', 'Blocked by': '02' });
  agent.helper('p1', 'printer', MENU); agent.main('Task');
  const done = [`builder: ${PAGE}`, `writer: ${PRICES}`, 'checker: Check the old prices'];
  await check('minute 40', { planned: [], doing: [`printer: ${MENU}`, 'Your main assistant: Handing out work'], finished: done, stuck: [], floor: ['Your main assistant', 'printer'] });

  // minute 50: an error ends it, and the session writes on the ticket that it failed
  at(50);
  agent.errs('p1');
  agent.ticket('03-menu', MENU, { Status: 'failed', Owner: 'printer', Reason: 'The printer is out of paper' });
  agent.ticket('04-photos', PHOTOS, { Status: 'claimed', Owner: 'camera' });
  agent.helper('f1', 'camera', PHOTOS);
  await check('minute 50', { planned: [], doing: [`camera: ${PHOTOS}`, 'Your main assistant: Handing out work'], finished: done, stuck: [`printer: ${MENU}`], floor: ['Your main assistant', 'camera'] });

  // minute 60: the session leaves its notes and stops; the camera has been quiet for 10 minutes. By minute 75 it is silent
  at(60); agent.note('PROGRESS.md', `# Progress\n\n- 2026-03-10: order page and price list done\n`);
  agent.note('NEXT.md', '# Next\n\n## The next step\nBuy paper for the printer.\n');
  agent.note('HANDOVER.md', '<!-- rulestop handover -->\n# Handover\n\n## Not done\nThe menu and the photos\n\n## Next step\nBuy paper for the printer.\n');
  agent.mainEnds();
  await check('minute 60', { planned: [], doing: [`camera: ${PHOTOS}`], finished: done, stuck: [`printer: ${MENU}`], floor: ['camera'] });
  at(75);
  await check('minute 75', { planned: [], doing: [], finished: done, stuck: [`printer: ${MENU}`, `camera: ${PHOTOS}`], floor: [] });
});
