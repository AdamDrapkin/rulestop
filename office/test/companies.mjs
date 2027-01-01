// Two made-up companies for the tests and for looking at the page. No real data. Nobody typed a line into their office.
// Fern Street Small Business has everything a project can have; Harbour Locksmith has only the record of a tool's actions.
import fs from 'node:fs'; import path from 'node:path';
import { put, temp, run, end, fail, session, mainLog } from './make.mjs';
import { slug } from '../src/readers/claude-code.mjs';
import { dayOf } from '../src/work/text.mjs';

const DAY = 864e5;
export const day = (n, now = Date.now()) => { const d = new Date(now); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + n); return dayOf(d); };
function place(name) {
  const root = fs.realpathSync(temp('oo-co-')), project = path.join(root, name), home = path.join(root, 'home');
  fs.mkdirSync(project); fs.mkdirSync(home);
  return { root, project, home, records: path.join(home, '.claude/projects', slug(project)) };
}
export function note(p, file, text, ago = 0) {
  const f = path.join(p.project, file); put(f, text);
  const t = new Date(Math.min(Date.now(), Date.now() - ago * DAY)); fs.utimesSync(f, t, t);
}
const ticket = (head, goal, proof = '') => `${Object.entries({ Status: 'open', Owner: '', Limit: 'one day', 'Blocked by': 'none', 'Waiting for': '', ...head }).map(([k, v]) => `${k}: ${v}`).join('\n')}\n\n## Goal\n${goal}\n\n## Done looks like\nThe owner has seen it.\n\n## Proof\n${proof || '<!-- what showed it works -->'}\n`;
export const usage = (p, sess, id, n, at = Date.now()) => fs.appendFileSync(path.join(p.records, sess + '.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date(at).toISOString(), message: { id, role: 'assistant', model: 'a-model', stop_reason: 'end_turn', content: [], usage: { input_tokens: n, output_tokens: 100, cache_read_input_tokens: 0 } } }) + '\n');
export function action(p, tool, ago = 0, name = 'Edit', id = tool) {
  const f = path.join(p.project, '.rulestop/state/session-record.jsonl'); fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.appendFileSync(f, JSON.stringify({ t: Math.floor((Date.now() - ago * 60e3) / 1000), tool, session: id, name, input: 'never shown' }) + '\n');
}
export function smallBusiness() {
  const p = place('Fern Street Small Business');
  note(p, 'tickets/01-door-sign.md', ticket({ Status: 'resolved', Owner: 'Mia', Finished: day(0) }, 'A new sign for the shop door', 'Printed and hung up.'), 0);
  note(p, 'tickets/02-care-list.md', ticket({ Status: 'resolved', Owner: 'Sam' }, 'A list of care notes for every pot', 'Read against the records.'), 3);
  note(p, 'tickets/03-old-photos.md', ticket({ Status: 'done', Owner: 'Mia', Finished: day(-20) }, 'New photos of the ferns'), 20);
  note(p, 'tickets/04-order-page.md', ticket({ Status: 'claimed', Owner: 'Sam', Due: day(4) }, 'Build the page where customers order pots'), 0.01);
  note(p, 'tickets/05-print-prices.md', ticket({ Status: 'claimed', Owner: 'Mia', 'Blocked by': '06' }, 'Print the spring price list'), 1.5);
  note(p, 'tickets/06-spring-prices.md', ticket({ Status: 'open', 'Waiting for': 'person', Due: day(-1) }, 'Set the prices for spring'), 2);
  note(p, 'tickets/07-newsletter.md', ticket({ 'Blocked by': '04' }, 'Write the spring newsletter'), 2.2);
  note(p, 'tickets/08-card-reader.md', ticket({ Status: 'failed', Owner: 'Sam', Reason: 'The bank refused the test payment' }, 'Try the new card reader'), 0.5);
  note(p, 'DECISIONS.md', `# Decisions\n\nOne line each, newest last: date, what, who said it, why.\n\n- ${day(-9)}: Prices are shown with tax. Reason: customers asked at the counter. Said by: the owner.\n- ${day(-1)}: Pots are ordered two days ahead. Said by: the owner.\n`);
  note(p, 'RULES.md', '# Rules\n\n| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n| D-001 | Never write to a customer without asking me | all | yours | your answer to start | not recorded | start-never-1 |\n| D-002 | Never change a price on your own | all | yours | your answer to start | not recorded | none yet |\n');
  note(p, 'PROGRESS.md', `# Progress\n\nThe work log: one line for each thing done, newest last.\n\n${day(-20)}, project started.\n- ${day(-3)}: care list done and read twice\n- ${day(0)}: door sign printed\n`);
  note(p, 'NEXT.md', '# Next\n\nRead first in a new session. One step only.\n\n## The next step\nFinish the pot size part of the order page.\n');
  note(p, 'HANDOVER.md', '<!-- rulestop handover -->\n# Handover\n\n## Asked\n"A page where people can order a pot"\n\n## Not done\nThe pot sizes\n\n## Waiting on the person\nWhich pot sizes do we sell online?\n\n## Next step\nAdd the pot sizes to the order page.\n', 0.1);
  note(p, 'QUESTIONS.md', '# Questions\n\n## Open\n- Are we open on Easter Monday?\n');
  note(p, '.rulestop/budget.json', JSON.stringify([{ id: 'J-1', for: 'the order page', tokens: 500000, until: day(20), asked: 'x', approved_by: 'the owner' }, { id: 'J-2', for: 'pictures for the newsletter', dollars: 20, until: day(9), asked: 'x' }], null, 2));
  put(path.join(p.project, '.claude/agents/builder.md'), '---\nname: builder\ndescription: Builds the pages\n---\n');
  put(path.join(p.project, '.claude/agents/checker.md'), '---\nname: checker\ndescription: Checks the work\n---\n');
  session(p); mainLog(p, { last: ['assistant', 'tool_use'] });
  run(p, 'builder', { id: 'b1', title: 'build the order form' });
  run(p, 'checker', { id: 'c1', title: 'check the care list' }); end(p, 'c1');
  run(p, 'checker', { id: 'c2', title: 'check the bank test' }); fail(p, 'c2');
  run(p, 'checker', { id: 'c3', title: 'check the old photos', finished: true, ageSec: 4 * 86400 });
  usage(p, 'sess1', 'm1', 1900); usage(p, 'older', 'm2', 900, Date.now() - 3 * DAY);
  action(p, 'cursor', 1); action(p, 'cursor', 0);
  return p;
}
export function locksmith() { const p = place('Harbour Locksmith'); action(p, 'cursor', 3, 'Read'); action(p, 'cursor', 0); return p; }

// Three for the parts an office shows only when the project has them: clients, money, an auditor, rules, decisions.
const agent = (p, name, does) => put(path.join(p.project, `.claude/agents/${name}.md`), `---\nname: ${name}\ndescription: ${does}\n---\n`);
export const clientList = (p, head = 'Customer') => { note(p, 'orders.csv', `${head},Item\nAvery,Sage pot\nBlake,Wedding wreath\n`); put(path.join(p.project, '.office/records/orders.json'), JSON.stringify({ name: 'Open orders', kind: 'list', from: 'orders.csv', at: 1, entries: [] })); };
export const auditor = (p, does = 'Audits the finished work') => agent(p, 'second-look', does);
export const RULES = '# Rules\n\n| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n| D-001 | Never send an invoice without asking me | all | yours | your answer | not recorded | none yet |\n';
export function allFive() { const p = smallBusiness(); clientList(p); auditor(p); return p; }
function small(name) {
  const p = place(name);
  note(p, 'tickets/01-window.md', ticket({ Status: 'claimed', Owner: 'Kit' }, 'Dress the front window'), 0.01);
  agent(p, 'builder', 'Builds the pages'); session(p); mainLog(p);
  return p;
}
// three of the five: clients, an auditor and rules; no money and no decisions
export function florist() { const p = small('Quay Flowers'); clientList(p, 'Client'); auditor(p); note(p, 'RULES.md', RULES); return p; }
// none of them
export function cobbler() { return small('Mill Lane Cobbler'); }
