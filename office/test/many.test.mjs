// Many agent files, broken ones too: a file is read again only when it changed, and a link that leads out of the
// project is said on the page. All projects here are made up.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { makeProject, put, temp } from './make.mjs';

const OPEN = '---\nname: x\ndescription: never closed\n' + 'a line that goes on\n'.repeat(2000); // well past the limit
const agent = (name, does) => `---\nname: ${name}\ndescription: ${does}\n---\nbody\n`;
const look = (p) => JSON.stringify(snapshot({ project: p.project, home: p.home }));
const at = (p, name) => path.join(p.project, '.claude/agents', name);
// which files a refresh opens, and how many bytes it takes from them
function reading(run) {
  const { openSync, readSync, closeSync } = fs, opened = [], mine = new Map();
  fs.openSync = (f, ...more) => { const fd = openSync(f, ...more); if (/\.(md|toml)$/.test(String(f)) && /agents/.test(String(f))) { opened.push(String(f)); mine.set(fd, String(f)); } return fd; };
  const bytes = new Map();
  fs.readSync = (fd, ...more) => { const n = readSync(fd, ...more); if (mine.has(fd)) bytes.set(mine.get(fd), (bytes.get(mine.get(fd)) || 0) + n); return n; };
  fs.closeSync = (fd) => { mine.delete(fd); return closeSync(fd); };
  try { run(); } finally { Object.assign(fs, { openSync, readSync, closeSync }); }
  return { opened, bytes };
}

test('an unchanged agent file is not opened again, whether it is whole or broken, of any tool', () => {
  const p = makeProject(3);
  put(at(p, 'open.md'), OPEN);
  put(path.join(p.project, '.codex/agents/c.toml'), 'name = "c"\n' + '# nothing else\n'.repeat(50));
  put(path.join(p.project, '.cursor/agents/k.md'), agent('k', 'Draws'));
  const first = reading(() => look(p));
  assert.equal(first.opened.filter((f) => f.endsWith('open.md')).length, 1, 'read once, however often the refresh asks');
  for (const [f, n] of first.bytes) assert.ok(n <= (f.endsWith('.toml') ? 65536 : 16384), `${path.basename(f)}: ${n} bytes`);
  assert.deepEqual(reading(() => look(p)).opened, []);
});

test('a changed, deleted or replaced file is seen at the next refresh', () => {
  const p = makeProject(0), file = at(p, 'a.md');
  put(file, agent('amber', 'Writes the docs'));
  assert.match(look(p), /amber/);
  put(file, agent('birch', 'Writes the docs'));                  // the same size
  assert.match(look(p), /birch/);
  const other = path.join(p.root, 'other.md'), was = fs.statSync(file);
  put(other, agent('cedar', 'Writes the docs'));
  fs.utimesSync(other, was.atime, was.mtime); fs.renameSync(other, file); // the same size and time, another file
  assert.match(look(p), /cedar/);
  fs.rmSync(file);
  assert.doesNotMatch(look(p), /cedar/);
  put(file, OPEN); assert.match(look(p), /1 agent file has no readable header/);
  put(file, agent('dune', 'Writes the docs')); assert.match(look(p), /dune/);
});

const LINE = /Read through a link that leads out of this project: (.*?)\.<\/p>/;
const said = (p) => (look(p).match(LINE) || [])[1];
const posix = process.platform !== 'win32';

test('no link, or a link that stays inside the project: nothing is said', { skip: !posix }, () => {
  const p = makeProject(2);
  put(path.join(p.project, 'shared/e.md'), agent('elm', 'Plans'));
  fs.symlinkSync(path.join(p.project, 'shared/e.md'), at(p, 'e.md'));
  fs.mkdirSync(path.join(p.project, 'kept'), { recursive: true });
  fs.symlinkSync(path.join(p.project, 'kept'), path.join(p.project, '.rulestop'));
  assert.equal(said(p), undefined);
});

test('an agent file, the agent folder or .rulestop as a link out of the project is still read, and said in one line', { skip: !posix }, () => {
  const p = makeProject(1), away = temp('oo-away-');
  put(path.join(away, 'f.md'), agent('fern', 'Plans'));
  fs.symlinkSync(path.join(away, 'f.md'), at(p, 'f.md'));
  assert.match(look(p), /fern/);
  assert.equal(said(p), '1 agent file');
  fs.mkdirSync(path.join(away, 'rules'));
  fs.symlinkSync(path.join(away, 'rules'), path.join(p.project, '.rulestop'));
  assert.equal(said(p), '1 agent file and the .rulestop folder');

  const q = makeProject(0), folder = temp('oo-away-');
  put(path.join(folder, 'g.md'), agent('gorse', 'Plans')); put(path.join(folder, 'h.md'), agent('hazel', 'Plans'));
  fs.mkdirSync(path.join(q.project, '.claude'), { recursive: true });
  fs.symlinkSync(folder, path.join(q.project, '.claude/agents'));
  assert.match(look(q), /gorse/);
  assert.equal(said(q), '2 agent files');
});
