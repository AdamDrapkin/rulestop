// An owner's ordinary question with one word the records do not use: the nearest records are shown, and said to be that.
import test from 'node:test'; import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { smallBusiness, clientList } from './companies.mjs';
import { sayYes } from '../src/yes.mjs';
import { change } from '../src/store.mjs';
import { collect } from '../src/search/collect.mjs';
import { buildIndex, search } from '../src/search/find.mjs';

const p = smallBusiness(); clientList(p);
const index = buildIndex(collect({ project: p.project, home: p.home }));
const got = (q) => { const r = search(index, q); return [...r.hits.slice(0, 3), ...(r.near || [])].map((h) => `${h.title} | ${h.line} | ${h.where.ref}`).join('\n'); };

const ASKED = [
  ['when do I need to set the spring prices', /spring prices/i],
  ['who is making the order page for pots', /order page|order pots/i],
  ['how much notice do customers need to order a pot', /two days ahead/],
  ['did the card machine work', /card reader/i],
  ['did we print the sign for the door', /sign/i],
  ['what did Blake order', /Blake/],
  ['do prices include tax', /with tax/],
  ['can you email customers without asking me', /customer/i],
];
test('at least seven of the eight show the right record among the first three', () => {
  const missed = ASKED.filter(([q, re]) => !re.test(got(q))).map(([q]) => q);
  assert.ok(missed.length <= 1, `missed: ${missed.join('; ')}`);
});
test('a question the records know nothing about still shows nothing', () => {
  for (const q of ['what temperature do we keep the lavender at', 'how much do we owe the compost supplier']) assert.equal(got(q), '', q);
});
test('near records are never counted as results', () => {
  const r = search(index, 'how much notice do customers need to order a pot');
  assert.equal(r.total, 0); assert.equal(r.hits.length, 0); assert.ok(r.near.length >= 1 && r.near.length <= 3);
});
test('the command for a coding tool says they hold only part', () => {
  process.env.HOME = p.home; sayYes(p.project); change(p.project, { onboard: { step: 'done', read: true } });
  const out = spawnSync(process.execPath, [fileURLToPath(new URL('../bin/search.mjs', import.meta.url)), p.project], { input: 'how much notice do customers need to order a pot', encoding: 'utf8', env: process.env }).stdout;
  assert.match(out, /Not found: no record holds every word/); assert.match(out, /hold part of the question/);
});
