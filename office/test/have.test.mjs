// What a project has of the five parts (clients, money, an auditor, rules, decisions), read from its own files.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { have } from '../src/work/have.mjs';
import { gather } from '../src/work/index.mjs';
import { snapshot } from '../src/model.mjs';
import { allFive, florist, cobbler, note, clientList, auditor, RULES } from './companies.mjs';
import { put } from './make.mjs';

const rm = (p, f) => fs.rmSync(path.join(p.project, f));
const five = (p, o) => have({ project: p.project, home: p.home, ...o });
const all = (v) => ({ clients: v, money: v, auditor: v, rules: v, decisions: v });

test('a company with all five, one with three and one with none', () => {
  assert.deepEqual(five(allFive()), all(true));
  assert.deepEqual(five(florist()), { clients: true, money: false, auditor: true, rules: true, decisions: false });
  assert.deepEqual(five(cobbler()), all(false));
});
test('each part comes and goes with the thing in the files', () => {
  const p = cobbler(), has = (k) => five(p)[k];
  clientList(p); assert.equal(has('clients'), true); note(p, 'orders.csv', 'Item,Count\nSage,2\n'); assert.equal(has('clients'), false);
  put(path.join(p.project, '.rulestop/budget.json'), '[{"id":"J-1","for":"signs","dollars":5}]'); assert.equal(has('money'), true); rm(p, '.rulestop/budget.json'); assert.equal(has('money'), false);
  auditor(p, 'Keeps the books and sends invoices'); assert.equal(has('money'), true); rm(p, '.claude/agents/second-look.md'); assert.equal(has('money'), false);
  auditor(p); assert.equal(has('auditor'), true); rm(p, '.claude/agents/second-look.md'); assert.equal(has('auditor'), false);
  note(p, 'TEAM.md', '| name | what it does | works as | reports to |\n|---|---|---|---|\n| builder | pages | Auditor | lead |\n'); assert.equal(has('auditor'), true); rm(p, 'TEAM.md'); assert.equal(has('auditor'), false);
  note(p, 'RULES.md', RULES); assert.equal(has('rules'), true); rm(p, 'RULES.md'); assert.equal(has('rules'), false);
  fs.mkdirSync(path.join(p.project, '.rulestop/log'), { recursive: true }); assert.equal(has('rules'), true); fs.rmdirSync(path.join(p.project, '.rulestop/log')); assert.equal(has('rules'), false);
  note(p, 'DECISIONS.md', '- 2026-12-01: Open on Saturdays.\n'); assert.equal(has('decisions'), true); note(p, 'DECISIONS.md', '# Decisions\n\nOne line each.\n'); assert.equal(has('decisions'), false);
});
test('nothing is guessed from a name, and only the project\'s own files count', () => {
  const p = cobbler();
  auditor(p, 'Reviews the security of the site'); // its file does not say it audits
  put(path.join(p.project, '.claude/agents/auditor-money.md'), '---\nname: auditor-money\ndescription: Builds the pages\n---\n');
  put(path.join(p.home, '.claude/agents/books.md'), '---\nname: books\ndescription: Audits the invoices\n---\n');
  put(path.join(p.project, '.office/records/c.json'), JSON.stringify({ name: 'Clients and money', kind: 'list', entries: [] }));
  note(p, 'clients.csv', 'Customer\nAvery\n'); // a file no card shows is not read
  assert.deepEqual(five(p), all(false));
});
test('the one answer goes with the work, so every place that draws a part has it', () => {
  const p = florist();
  assert.deepEqual(gather({ project: p.project, home: p.home }).have, five(p));
});
test('stopped-by-a-rule stands in the strip only where there are rules', () => {
  const p = cobbler();
  assert.ok(!snapshot(p).strip.includes('stopped by a rule'));
  fs.mkdirSync(path.join(p.project, '.rulestop/log'), { recursive: true });
  assert.match(snapshot(p).strip, /stopped by a rule/);
});
