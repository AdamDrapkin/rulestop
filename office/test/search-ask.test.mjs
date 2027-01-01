// Twenty questions asked in whole sentences about the made-up small business, and the command a coding tool searches with.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { smallBusiness } from './companies.mjs';
import { sayYes } from '../src/yes.mjs';
import { change } from '../src/store.mjs';
import { collect } from '../src/search/collect.mjs';
import { buildIndex, search } from '../src/search/find.mjs';

delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
const p = smallBusiness();
const entries = collect({ project: p.project, home: p.home }), index = buildIndex(entries);
const ask = (q) => search(index, q);

const YES = [
  ['How far ahead are pots ordered?', /two days ahead/],
  ['How many days ahead do we order pots?', /two days ahead/],
  ['How long ahead are pots ordered?', /two days ahead/],
  ['Are prices shown with tax?', /shown with tax/],
  ['Why are prices shown with tax?', /shown with tax/],
  ['Can you change a price on your own?', /change a price/],
  ['May you write to a customer without asking me?', /write to a customer/],
  ['Are we open on Easter Monday?', /Easter Monday/],
  ['Which pot sizes do we sell online?', /pot sizes/i],
  ['Did the bank refuse the test payment?', /bank/],
  ['Who made the new sign for the shop door?', /door/],
  ['What happened with the new card reader?', /card reader/],
  ['Is there a list of care notes for the pots?', /care notes/],
  ['When is the spring price list printed?', /spring price list/],
  ['How much can we spend on pictures for the newsletter?', /pictures for the newsletter/],
];
for (const [q, want] of YES) test(`answered: ${q}`, () => {
  const r = ask(q), h = r.hits[0];
  assert.ok(h, 'nothing found: ' + JSON.stringify(r.searched.words));
  assert.match(`${h.title} ${entries.find((x) => x.id === h.id).text}`, want);
});
const NONE = ['How far is the shop from the station?', 'How much is a wedding wreath?', 'Who is our compost supplier?', 'How long does the lavender take to root?', 'What is the wifi password?'];
for (const q of NONE) test(`no answer: ${q}`, () => {
  const r = ask(q);
  assert.equal(r.total, 0, r.hits.map((h) => h.title).join('; '));
});

const bin = fileURLToPath(new URL('../skill/office/search.mjs', import.meta.url));
const run = (project, q) => spawnSync(process.execPath, [bin, project], { input: q, encoding: 'utf8', env: { ...process.env, HOME: p.home } });
test('the command reads nothing before the yes on the welcome page', () => {
  const r = run(p.project, 'How far ahead are pots ordered?');
  assert.equal(r.status, 1); assert.doesNotMatch(r.stdout, /two days/); assert.match(r.stdout, /say yes/);
});
test('the command prints the hits, or says not found, and that no answer in words is set up', () => {
  const home = process.env.HOME; process.env.HOME = p.home;
  try { sayYes(p.project); change(p.project, { onboard: { step: 'done', read: true } }); } finally { process.env.HOME = home; }
  let r = run(p.project, 'How far ahead are pots ordered?\n');
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /Pots are ordered two days ahead/); assert.match(r.stdout, /DECISIONS\.md/); assert.match(r.stdout, /No answer in words is set up/);
  r = run(p.project, 'What is the wifi password?\n');
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, /Not found/);
  r = run(p.project, '');
  assert.equal(r.status, 1);
});
test('the skill names the command and may run it', () => {
  const s = fs.readFileSync(new URL('../skill/office/SKILL.md', import.meta.url), 'utf8');
  assert.match(s, /search\.mjs" "<project>"/); assert.match(s, /Bash\(node "\$\{CLAUDE_SKILL_DIR\}\/search\.mjs" \*\)/);
});
