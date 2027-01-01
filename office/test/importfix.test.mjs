// The import round's four faults.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path'; import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
import { findOthers } from '../src/others.mjs';
import { snapshot } from '../src/model.mjs';
import { sourceList } from '../src/sources.mjs';
import { page } from '../src/page.mjs';
import { makeProject, put, run, mainLog, session } from './make.mjs';

const md = (name, description) => `---\nname: ${name}\ndescription: ${description}\n---\nbody\n`;

test('a folder with more than 200 agent files says how many were not read', () => {
  const p = makeProject(0);
  for (let i = 0; i < 230; i++) put(path.join(p.project, '.opencode/agents', `a-${String(i).padStart(3, '0')}.md`), md(`a-${i}`, 'x'));
  put(path.join(p.project, '.opencode/agents/0-notes.txt'), 'not an agent file, and it does not count');
  assert.equal(findOthers(p.project, p.home).agents.length, 200);
  assert.match(snapshot(p).cards.sources, /this project: \.opencode\/agents holds 30 more files than were read\. Only the first 200 of a folder are read\./);
});

test('a person nobody can see working has a sign of their own; a Claude Code office with records has none', () => {
  const p = makeProject(2); session(p); mainLog(p); run(p, 'helper-1');
  assert.ok(!/unsure/.test(JSON.stringify(snapshot(p))));
  put(path.join(p.project, '.cursor/agents/v.md'), md('v', 'Checks work'));
  const all = JSON.stringify(snapshot(p));
  assert.equal(all.split('class=\\"unsure\\"').length - 1, 1); // on the one desk
  assert.match(all, /class=\\"unsure\\" role=\\"img\\" aria-label=\\"Can't tell right now\\"/);
  assert.match(all, /class=\\"s unsure\\" role=\\"img\\" aria-label=\\"Can't tell right now\\">\?<\/span>/); // and on the tag
});

test('the list: empty sources on one line, five wrong files and the number of the rest, Close held in view', () => {
  const theirs = { agents: [], cut: [], broken: Array.from({ length: 8 }, (_, i) => ({ tool: 'cursor', file: `f${i}.md`, why: 'no header at the top' })) };
  const html = sourceList({ found: { agents: [{}], broken: [] }, theirs, others: [], hidden: new Set(['gemini']) });
  assert.deepEqual([...html.matchAll(/data-src="(\w+)"/g)].map((m) => m[1]), ['claude', 'cursor', 'gemini']);
  assert.match(html, /<p class="also">Also looked for: Codex, GitHub Copilot, OpenCode, agents added by you\.<\/p><\/div>$/);
  assert.equal(html.split('Left out, ').length - 1, 5);
  assert.match(html, /And 3 more files left out\./);
  assert.match(page, /#pop>div:has\(\.src\)\{[^}]*flex-direction:column/);
});

// the finder runs in its own process with a time limit: opening a pipe would wait for ever
const finder = (p) => JSON.parse(execFileSync(process.execPath, ['--input-type=module', '-e', `import { findAgents } from ${JSON.stringify(new URL('../src/finder.mjs', import.meta.url).href)};
process.stdout.write(JSON.stringify(findAgents(...process.argv.slice(1)).broken));`, p.project, p.home], { timeout: 5000 }));

test('the reason given is the true one, and a README is left out quietly', () => {
  const p = makeProject(0), dir = path.join(p.project, '.cursor/agents');
  put(path.join(dir, 'README.md'), '# How to write these\n'); put(path.join(p.project, '.claude/agents/readme.md'), '# Notes\n');
  // Windows has no pipe that is a file in a folder: there a link to a folder stands for "not a file" (a junction needs no
  // right there; elsewhere the third word is not read). A folder of that name would not do: it is looked into, not reported
  const pipes = [path.join(dir, 'pipe.md'), path.join(p.project, '.claude/agents/pipe.md')];
  const standIn = (f) => { const held = path.join(path.dirname(f), 'held'); fs.mkdirSync(held, { recursive: true }); fs.symlinkSync(held, f, 'junction'); };
  if (process.platform === 'win32') pipes.forEach(standIn); else execFileSync('mkfifo', pipes);
  fs.symlinkSync(path.join(dir, 'gone'), path.join(dir, 'dead.md'));
  assert.deepEqual(findOthers(p.project, p.home).broken.map((b) => [b.file, b.why]), [['this project: dead.md', 'a link that points at nothing'], ['this project: pipe.md', 'not a file']]);
  assert.deepEqual(finder(p), [{ file: 'project: pipe.md', why: 'not a file' }]);
});
