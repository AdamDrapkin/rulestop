import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { check } from '../bin/kit-check.mjs';
import { makeProject, put } from './make.mjs';
const PAGES = ['my-voices', 'my-music', 'a-reader', 'my-trade'];
const page = (n) => fs.readFileSync(new URL(`../kit/${n}.md`, import.meta.url), 'utf8');
const part = (n, title) => page(n).split(`## ${title}\n`)[1]?.split('\n## ')[0] || '';
const example = (n, lang) => part(n, 'The materials').match(new RegExp('```' + lang + '\\n([\\s\\S]*?)```'))[1];

test('four pages, each with the same five parts', () => {
  for (const n of PAGES) for (const t of ['What it is and where it goes', 'Read first', 'The prompt to paste', 'The materials', 'The check']) assert.ok(part(n, t).trim(), `${n}: ${t}`);
});
test('each filled example passes its own check', async () => {
  const p = makeProject(0), office = (f, t) => put(path.join(p.project, '.office', f), t);
  put(path.join(p.project, '.claude/agents/bookkeeper.md'), '---\nname: bookkeeper\ndescription: Keeps the books\n---\n');
  office('voices/lines.json', example('my-voices', 'json'));
  office('music/calm.mp3', 'ID3'); office('music/from.txt', example('my-music', 'text'));
  office('business.json', example('my-trade', 'json'));
  const file = path.join(p.root, 'mine.mjs'); put(file, example('a-reader', 'js'));
  put(path.join(p.home, '.mytool/jobs/1.json'), JSON.stringify({ folder: p.project, agent: 'sorter', status: 'done', updated: Date.now() }));
  for (const what of ['voices', 'music', 'trade', 'reader']) assert.deepEqual((await check(p.project, what, { home: p.home, file })).wrong, [], what);
});
test('no page brings a sound file, a key or one of the maker\'s own names', () => {
  assert.deepEqual(fs.readdirSync(new URL('../', import.meta.url), { recursive: true }).filter((f) => /\.(mp3|wav|ogg|m4a|flac)$/i.test(f)), []);
  for (const n of PAGES) assert.ok(!/\/Users\/|sk-[A-Za-z0-9]{8}/i.test(page(n)), n);
});
