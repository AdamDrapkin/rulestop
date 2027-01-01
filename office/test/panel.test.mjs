import test from 'node:test'; import assert from 'node:assert';
import { snapshot } from '../src/model.mjs';
import { SILENT } from '../src/work/spend.mjs';
import { smallBusiness, note } from './companies.mjs';
import { makeProject, mainLog, run, session } from './make.mjs';
const part = (d, k) => d.slab.split(`data-p="${k}"`)[1]?.split('</section>')[0] || '';

test('planned and in progress: a count for each kind and how the order was decided; stuck says why', () => {
  const d = snapshot(smallBusiness());
  assert.match(part(d, 'plan'), /class="chip">[^<]+ \d/); assert.match(part(d, 'plan'), /late ones first, then by ticket number/);
  assert.match(part(d, 'w-stuck'), /Failed: The bank refused/); assert.match(d.strip, /Next up/); assert.match(d.strip, /Write the spring newsletter/); assert.doesNotMatch(d.strip, /Set the prices for spring/);
});
test('a ticket that says nothing is said to say nothing, and its words are escaped', () => {
  const p = makeProject(0); note(p, 'tickets/01-a.md', '# <b>bold</b>\nStatus: open\n');
  const d = snapshot(p), card = Object.values(d.cards).find((c) => c.includes('01-a.md'));
  assert.match(card, /it has no Goal section/); assert.match(card, /it has no &quot;Done looks like&quot; section/);
  assert.ok(!(d.slab + d.strip + card).includes('<b>bold'));
  assert.match(part(d, 'w-doing'), /No ticket is in progress/); assert.match(part(d, 'w-finished'), /class="meta"/);
});
test('spend is what a tool records, and no figure is made where it records none', () => {
  const p = makeProject(1); mainLog(p);
  assert.ok(!snapshot(p).slab.includes('Spend'));
  const spend = { look: () => ({ tools: [], reading: false }) };
  assert.match(part(snapshot({ ...p, spend }), 'spend'), new RegExp(SILENT));
});
test('a claimed ticket whose helper is at work is in progress in the panel', () => {
  const p = makeProject(1); session(p); mainLog(p); run(p, 'helper-1', { title: 'Mend the gate' });
  note(p, 'tickets/01-gate.md', 'Status: claimed\nOwner: helper-1\n\n## Goal\nMend the gate\n');
  const d = snapshot(p);
  assert.match(part(d, 'w-doing'), /Mend the gate/); assert.doesNotMatch(part(d, 'w-doing'), /No ticket is in progress/);
  assert.match(part(d, 'plan'), /class="big">1</);
});
