// The page claims only what the record shows: an ended job is "finished", never "ready"; a refusal is told, a failed command is not one.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { makeProject, put, run, SECRET } from './make.mjs';
import { snapshot } from '../src/model.mjs';

const say = (type, content, stop = null, more = {}) => JSON.stringify({ type, ...more, message: { role: type, stop_reason: stop, content } });
const step = (result) => [say('assistant', [{ type: 'tool_use', name: 'Bash', input: { command: SECRET } }], 'tool_use'),
  say('user', [{ type: 'tool_result', is_error: !!result.error, content: result.text || SECRET }], null, result.kind ? { toolDenialKind: result.kind } : {})];
function job(steps, title = 'Build the booking form') {
  const p = makeProject(1); run(p, 'helper-1', { title });
  put(path.join(p.records, 'sess1/subagents/agent-helper-1.jsonl'), [...steps.flatMap(step), say('assistant', [{ type: 'text', text: SECRET }], 'end_turn')].join('\n') + '\n');
  return snapshot({ project: p.project, home: p.home });
}
const worked = {}, exit = { error: true, text: 'Exit code 1\nPermission denied ' + SECRET };
const rule = { error: true, kind: 'permission-rule', text: SECRET }, person = { error: true, kind: 'user-rejected', text: SECRET };
const line = (d) => d.lists.done.map((x) => x.what);
const all = (d) => JSON.stringify([d.slab, d.strip, d.cards, d.lists, d.floor, d.facts]);

test('A: a command that ended with an error is not told as a refused or failed job', () => {
  for (const steps of [[worked, exit], [exit]]) {
    const d = job(steps);
    assert.deepEqual(line(d), ['Build the booking form: finished']);
    assert.equal(d.lists.stuck.length, 0); assert.ok(!/refused|did not go through/.test(all(d)));
  }
});
test('B: a refused step is told, also when later steps worked', () => {
  for (const [steps, words] of [[[rule, worked, worked], 'one step was refused'], [[person], 'one step was refused'], [[rule, worked, person], '2 steps were refused']]) {
    const d = job(steps);
    assert.deepEqual(line(d), ['Build the booking form: finished, ' + words]);
    assert.match(d.cards['p:helper-1'], new RegExp('finished, ' + words)); assert.match(d.strip, new RegExp(words));
    assert.ok(!all(d).includes(SECRET));
  }
});
test('B: records without the refusal mark are read by the first words only', () => {
  for (const text of ["The user doesn't want to proceed with this tool use.", 'Permission to use Bash with command ls has been denied.', 'PreToolUse:Bash hook error: [x]: no']) assert.match(line(job([{ error: true, text }]))[0], /one step was refused/, text);
});
test('B: a cancelled step is not a refusal', () => {
  assert.deepEqual(line(job([{ error: true, kind: 'cancelled', text: "The user doesn't want to proceed with this tool use." }])), ['Build the booking form: finished']);
});
test('B: a refusal far back in a long record is still found', () => {
  const p = makeProject(1); run(p, 'helper-1', { title: 'Build the booking form' });
  put(path.join(p.records, 'sess1/subagents/agent-helper-1.jsonl'), [...step(rule), ...Array.from({ length: 4000 }, () => step(worked)).flat(), say('assistant', [{ type: 'text', text: 'x' }], 'end_turn')].join('\n') + '\n');
  assert.match(snapshot({ project: p.project, home: p.home }).lists.done[0].what, /one step was refused/);
});
test('nothing is called ready', () => {
  for (const f of ['src/sentences.mjs', 'src/model.mjs', 'src/page-script.js', 'README.md']) assert.ok(!/\bready\b/i.test(fs.readFileSync(new URL('../' + f, import.meta.url), 'utf8')), f);
});
