import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs'; import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { check } from '../bin/kit-check.mjs';
import { makeProject, put, SECRET } from './make.mjs';
const office = (p, f, text) => put(path.join(p.project, '.office', f), typeof text === 'string' ? text : JSON.stringify(text));
const run = (p, what, more) => check(p.project, what, { home: p.home, ...more });

test('voices: good', async () => {
  const p = makeProject(1);
  office(p, 'voices/lines.json', { main: { needsYou: 'A question for you.' }, 'helper-1': { finished: { say: 'Done.', sound: 'a.mp3' } } }); office(p, 'voices/a.mp3', 'ID3');
  assert.deepEqual((await run(p, 'voices')).wrong, []);
});
test('voices: each wrong thing is a sentence', async () => {
  const p = makeProject(1);
  office(p, 'voices/lines.json', { nobody: { finished: 'Hi.' }, 'helper-1': { finished: 'x'.repeat(121), needsYou: 'Never spoken.' }, main: { finished: 'Never.', needsYou: { say: 'key sk-' + 'EXAMPLEONLY'.repeat(2), sound: 'gone.mp3' } } });
  const w = (await run(p, 'voices')).wrong.join('\n');
  for (const part of [/No agent is called "nobody"/, /121 letters/, /only "main" can need you/, /"main" has no finished/, /no file called "gone.mp3"/i, /looks like a key/]) assert.match(w, part);
  assert.match((await run(makeProject(1), 'voices')).wrong[0], /no lines.json/i);
});
test('music: one file that plays and a note of where it came from', async () => {
  const p = makeProject(0);
  assert.match((await run(p, 'music')).wrong[0], /no music file/i);
  office(p, 'music/calm.ogg', 'OggS');
  assert.match((await run(p, 'music')).wrong[0], /from\.txt/);
  office(p, 'music/from.txt', 'calm.ogg: I recorded it myself.\n');
  assert.deepEqual((await run(p, 'music')).wrong, []);
  office(p, 'music/second.flac', 'x');
  assert.equal((await run(p, 'music')).wrong.length, 1);
});
const reader = (body) => `export const mine = { id: 'mine', label: 'My tool', available: () => true, read: () => { console.log('${SECRET}'); ${body} } };`;
test('reader: counts from the person\'s own records, never their text', async () => {
  const p = makeProject(0), file = path.join(p.root, 'mine.mjs');
  put(file, reader(`return { main: { state: 'working', asks: ['waiting'] }, runs: [{ id: '1', agent: 'a', state: 'finished', title: '${SECRET}', at: 1, ended: true }, { id: '2', agent: 'b', state: 'working', at: 2 }], seen: new Map([['a', 1]]) };`));
  const got = await run(p, 'reader', { file });
  assert.deepEqual(got.wrong, []);
  assert.match(got.shows.join('\n'), /2 runs: 1 finished, 1 working/); assert.match(got.shows.join('\n'), /1 question/);
  const printed = execFileSync(process.execPath, [fileURLToPath(new URL('../bin/kit-check.mjs', import.meta.url)), p.project, 'reader', file], { encoding: 'utf8' });
  assert.match(printed, /pass/); assert.ok(!printed.includes(SECRET));
});
test('reader: wrong answers are named, and an error gives no text away', async () => {
  const p = makeProject(0), file = path.join(p.root, 'bad.mjs');
  put(file, reader(`return { main: { state: 'busy', asks: ['${SECRET} ${SECRET} ${SECRET}'] }, runs: [{ id: 1, agent: '', state: 'done' }], seen: {} };`));
  const w = (await run(p, 'reader', { file })).wrong.join('\n');
  for (const part of [/main session's state/, /run 1/, /"seen" has to be a Map/, /question/]) assert.match(w, part);
  assert.ok(!w.includes(SECRET));
  const boom = path.join(p.root, 'boom.mjs'); put(boom, reader(`throw new Error('${SECRET}');`));
  const b = (await run(p, 'reader', { file: boom })).wrong.join('\n');
  assert.match(b, /stopped with an error/); assert.ok(!b.includes(SECRET));
});
test('trade: a good business file passes, a wrong one is named', async () => {
  const p = makeProject(1);
  assert.match((await run(p, 'trade')).wrong[0], /no business\.json/i);
  office(p, 'business.json', { name: 'Shop', rooms: [{ name: 'Front desk' }], seats: 5 });
  assert.deepEqual((await run(p, 'trade')).wrong, []);
  office(p, 'business.json', { seats: -1, name: 'token ghp_' + 'EXAMPLEONLY'.repeat(3) });
  const w = (await run(p, 'trade')).wrong.join('\n');
  assert.match(w, /seats/); assert.match(w, /looks like a key/);
});
test('reader: one that never answers is stopped with a sentence', async () => {
  const p = makeProject(1);
  for (const body of ["const mine = { id: 'm', label: 'M', available: () => true, read: () => { for (;;) {} } }; export { mine };", 'await new Promise(() => {});']) {
    const file = path.join(p.root, `never-${body.length}.mjs`); put(file, body);
    const from = Date.now(), r = await run(p, 'reader', { file, ms: 1500 });
    assert.match(r.wrong.join(' '), /did not answer|stopped without answering/); assert.ok(Date.now() - from < 8000);
  }
});
