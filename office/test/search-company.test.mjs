// Twenty questions about a made-up pottery, asked through collect() and search() as the office asks them. Fifteen have one
// right entry, which has to come first; five have no answer in the records and have to find nothing.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { put } from './make.mjs';
import { note, day } from './companies.mjs';
import { slug } from '../src/readers/claude-code.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { change } from '../src/store.mjs';
import { collect } from '../src/search/collect.mjs';
import { buildIndex, search } from '../src/search/find.mjs';

delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
const PLANTED = ['sk-' + 'ant-abc123DEF456ghi789JKL012mno', 'ghp_A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6', 'hunter2-pelican', '9f8e7d6c5b4a39281706f5e4d3c2b1a09f8e7d6c5b4a3928'];
function pottery() {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'oo-search-'))), project = path.join(root, 'larkspur-pottery'), home = path.join(root, 'home');
  fs.mkdirSync(project); fs.mkdirSync(home);
  const p = { project, home, records: path.join(home, '.claude/projects', slug(project)) };
  for (const [name, does] of [['Quill', 'Keeps the accounts and writes invoices'], ['Bramble', 'Builds the shop website']]) put(path.join(project, '.claude/agents', name + '.md'), `---\nname: ${name}\ndescription: ${does}\n---\nprivate body\n`);
  put(path.join(project, '.cursor/agents/fennel.md'), '---\nname: Fennel\ndescription: Photographs the teapots\n---\n');
  const ticket = (file, head, goal, ago = 0) => note(p, 'tickets/' + file, `${Object.entries(head).map(([k, v]) => `${k}: ${v}`).join('\n')}\n\n## Goal\n${goal}\n`, ago);
  ticket('01-kiln.md', { Status: 'resolved', Owner: 'Quill', Finished: day(-40) }, 'Repair the big kiln door', 40);
  ticket('02-checkout.md', { Status: 'claimed', Owner: 'Bramble' }, 'Build the checkout page of the web shop');
  ticket('03-catalogue.md', { Status: 'open', Due: day(9) }, 'Print the winter catalogue of mugs', 3);
  ticket('04-courier.md', { Status: 'failed', Owner: 'Bramble', Reason: 'The courier refused the trial parcel' }, 'Try the new courier for breakables', 1);
  ticket('05-clay.md', { Status: 'open', 'Waiting for': 'person' }, 'Choose the clay supplier for spring', 2);
  note(p, 'DECISIONS.md', `# Decisions\n\n- ${day(-12)}: Teapots are sold with a spare lid. Reason: lids break most. Said by: the owner.\n- ${day(-1)}: The Saturday stall moves to Maple Square. Said by: the owner.\n`);
  note(p, 'RULES.md', '# Rules\n\n| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n| D-1 | Never email a wholesale customer without asking | all | yours | x | x | start-never-1 |\n');
  note(p, 'QUESTIONS.md', '# Questions\n\n## Open\n- Do we close the studio over the new year holiday?\n');
  note(p, 'PROGRESS.md', `# Progress\n\n- ${day(-6)}: photographed the autumn vases\n`);
  note(p, 'NEXT.md', '# Next\n\n## The next step\nAdd gift wrapping to the basket.\n');
  note(p, 'HANDOVER.md', `# Handover\n\n## Not done\nThe postage table for Iceland\n\n## Next step\nMeasure the parcel weights. api_key = ${PLANTED[2]} and ${PLANTED[0]}\n`);
  note(p, '.rulestop/budget.json', JSON.stringify([{ id: 'J-1', for: 'pictures of the porcelain range', dollars: 30, until: day(30), asked: 'x' }]));
  note(p, '.rulestop/log/' + day(0) + '.jsonl', JSON.stringify({ time: new Date().toISOString(), result: 'block', tried: '1', why: 'Deleting the glaze archive is not allowed' }) + '\n');
  const card = addPart(project, 'Craft fairs', 'dates');
  addEntry(project, card.id, { text: 'Harvest fair at Wrenfield hall', date: day(20) });
  addEntry(project, addPart(project, 'Shopping', 'list').id, { text: `Buy cobalt oxide, login token ${PLANTED[1]} key ${PLANTED[3]}` });
  put(path.join(p.records, 'sess1/subagents/agent-h1.meta.json'), JSON.stringify({ agentType: 'Quill', description: 'reconcile the October ledger', finished: true }));
  put(path.join(p.records, 'sess1/subagents/agent-h1.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'end_turn', content: [] } }) + '\n');
  return p;
}
const p = pottery();
const entries = collect({ project: p.project, home: p.home }), index = buildIndex(entries);
const ask = (q) => search(index, q);

// the question, the kind of the right entry and words its title or text holds
const YES = [
  ['who repaired the kiln door?', 'work', /kiln door/],
  ['checkout page', 'work', /checkout page/],
  ['winter catalog of mugs', 'planned', /winter catalogue/],
  ['why did the courier refuse the parcel', 'work', /courier/],
  ['which clay supplier', 'question', /clay supplier/],
  ['spare lids for teapots', 'decision', /spare lid/],
  ['where is the Saturday stall moving yesterday', 'decision', /Maple Square/],
  ['rule about emailing wholesale customers', 'rule', /wholesale/],
  ['closing the studio for new year', 'question', /new year/],
  ['autumn vases photographed', 'work', /autumn vases/],
  ['gift wraping', 'work', /gift wrapping/],
  ['postage to Iceland', 'work', /Iceland/],
  ['porcelain pictures spending limit', 'spend', /porcelain/],
  ['deleting the glaze archive', 'refusal', /glaze archive/i],
  ['Wrenfield harvest fair', 'record', /Wrenfield/],
];
for (const [q, kind, want] of YES) test(`first hit: ${q}`, () => {
  const r = ask(q), h = r.hits[0];
  assert.ok(h, 'nothing found: ' + JSON.stringify(r.searched));
  assert.equal(h.kind, kind, `${h.title} | ${h.line}`);
  assert.match(`${h.title} ${entries.find((x) => x.id === h.id).text}`, want);
});
for (const q of ['submarine engine', 'what is the salary of the lawyer', 'holiday in Portugal', 'did Quill order a forklift', 'insurance renewal for the helicopter']) test(`no answer: ${q}`, () => {
  const r = ask(q);
  assert.equal(r.total, 0, r.hits.map((h) => h.title).join('; '));
  assert.equal(r.searched.count, entries.length);
});

test('entries have the agreed shape, one id each, and agents and helper runs are there', () => {
  for (const x of entries) {
    assert.deepEqual(Object.keys(x), ['id', 'kind', 'title', 'text', 'date', 'who', 'where'], x.id);
    assert.ok(['agent', 'work', 'planned', 'question', 'rule', 'decision', 'spend', 'refusal', 'record'].includes(x.kind), x.kind);
    assert.ok(x.title && typeof x.text === 'string' && (x.date === null || Number.isFinite(x.date)) && x.where.view, x.id);
  }
  assert.equal(new Set(entries.map((x) => x.id)).size, entries.length);
  assert.ok(entries.some((x) => x.kind === 'agent' && x.title === 'Fennel'));
  assert.equal(ask('reconcile october ledger').hits[0]?.who, 'Quill');
});
test('no key or token comes out, and nothing of an agent file beyond its header', () => {
  const all = JSON.stringify(entries);
  for (const s of [...PLANTED, 'private body']) assert.ok(!all.includes(s), s.slice(0, 8));
  assert.ok(all.includes('cobalt oxide'));
});
test('collect writes nothing, and a hidden source gives nobody', () => {
  const list = () => fs.readdirSync(p.project, { recursive: true }).sort().join();
  const before = list(); collect({ project: p.project, home: p.home }); assert.equal(list(), before);
  change(p.project, { hidden: ['cursor'] });
  assert.ok(!collect({ project: p.project, home: p.home }).some((x) => x.title === 'Fennel'));
});
