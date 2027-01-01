import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { makeProject, put, run, session, SECRET } from './make.mjs';
import { findAgents } from '../src/finder.mjs';
import { snapshot } from '../src/model.mjs';

const agent = (name, does = 'Reviews code and tests it') => `---\n${name ? `name: ${name}\n` : ''}description: ${does}\n---\n${SECRET}\n`;
const config = (p) => path.join(p.home, '.claude');
const rootOf = (p, name) => path.join(config(p), 'plugins/cache/shop', name, '1.0.0');
function plugin(p, name, files = { 'agents/reviewer.md': agent('reviewer') }, { on = true, scope = 'user', projectPath, installPath, manifest } = {}) {
  const root = rootOf(p, name), id = `${name}@shop`;
  if (manifest !== undefined) put(path.join(root, '.claude-plugin/plugin.json'), typeof manifest === 'string' ? manifest : JSON.stringify(manifest));
  for (const [f, t] of Object.entries(files)) put(path.join(root, f), t);
  const list = path.join(config(p), 'plugins/installed_plugins.json');
  const all = fs.existsSync(list) ? JSON.parse(fs.readFileSync(list, 'utf8')) : { version: 2, plugins: {} };
  all.plugins[id] = [{ scope, installPath: installPath ?? root, ...(projectPath ? { projectPath } : {}) }];
  put(list, JSON.stringify(all));
  if (on !== null) set(path.join(config(p), 'settings.json'), id, on);
  return root;
}
function set(file, id, on) {
  const s = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
  put(file, JSON.stringify({ ...s, enabledPlugins: { ...s.enabledPlugins, [id]: on } }));
}
const names = (p) => findAgents(p.project, p.home).agents.map((a) => a.name);
const look = (p) => snapshot({ project: p.project, home: p.home });

test('an agent of a switched-on plugin is found under the name Claude Code writes, header only', () => {
  const p = makeProject(0); plugin(p, 'kit', { 'agents/reviewer.md': agent('reviewer'), 'agents/review/security.md': agent('security'), 'agents/nameless.md': agent('') });
  assert.deepEqual(names(p), ['kit:nameless', 'kit:review:security', 'kit:reviewer']);
  assert.ok(!JSON.stringify(findAgents(p.project, p.home)).includes(SECRET));
  assert.match(look(p).cards['p:kit:reviewer'], /reviewer \(from kit\)/);
});
test('its records are matched and it sits', () => {
  const p = makeProject(0); plugin(p, 'kit'); session(p); run(p, 'kit:reviewer', { id: 'r1', title: 'checking the sign-up page' });
  const d = look(p), x = d.facts.people.find((q) => q.key === 'kit:reviewer');
  assert.equal(x.state, 'working'); assert.equal(x.room, 'checking');
  assert.equal(d.facts.people.length, 2);
});
test('a long plugin name is still matched', () => {
  const long = 'x'.repeat(50), p = makeProject(0); plugin(p, long); session(p); run(p, long + ':reviewer', { id: 'r1' });
  assert.equal(look(p).facts.people.find((q) => q.key === long + ':reviewer').state, 'working');
});
test('the manifest names the plugin and can list its agent files', () => {
  const p = makeProject(0);
  plugin(p, 'kit', { 'agents/reviewer.md': agent('reviewer'), 'more/writer.md': agent('writer', 'Writes the docs') }, { manifest: { name: 'tools', agents: ['./more/writer.md'] } });
  assert.deepEqual(names(p), ['tools:writer']);
});
test('switched off, never set, or set off for this project: nobody', () => {
  const p = makeProject(0); plugin(p, 'off', undefined, { on: false }); plugin(p, 'unset', undefined, { on: null }); plugin(p, 'kit');
  assert.deepEqual(names(p), ['kit:reviewer']);
  set(path.join(p.project, '.claude/settings.json'), 'kit@shop', false); assert.deepEqual(names(p), []);
  set(path.join(p.project, '.claude/settings.local.json'), 'kit@shop', true); assert.deepEqual(names(p), ['kit:reviewer']);
});
test('a plugin installed for another project gives nobody; for this one it does', () => {
  const p = makeProject(0); plugin(p, 'other', undefined, { scope: 'project', projectPath: '/somewhere/else' }); plugin(p, 'mine', undefined, { scope: 'local', projectPath: p.project });
  assert.deepEqual(names(p), ['mine:reviewer']);
});
test('broken or missing files give nobody and never stop the office', () => {
  const p = makeProject(1);
  plugin(p, 'junk', { 'agents/a.md': 'no header', 'agents/b.md': '---\nname: b\n' });
  plugin(p, 'badmanifest', undefined, { manifest: '{not json' });
  plugin(p, 'gone', {}, { installPath: rootOf(p, 'nothing-here') });
  plugin(p, 'odd', {}, { installPath: 42 });
  plugin(p, 'kit');
  assert.deepEqual(names(p), ['helper-1', 'kit:reviewer']);
  for (const [f, t] of [['plugins/installed_plugins.json', '{'], ['plugins/installed_plugins.json', '{"plugins":{"a@b":null}}'], ['settings.json', 'null']]) {
    put(path.join(config(p), f), t); assert.deepEqual(names(p), ['helper-1']); assert.ok(look(p).slab);
  }
});
test('nothing outside the plugin folder is read', () => {
  const p = makeProject(0), outside = path.join(p.root, 'outside');
  put(path.join(outside, 'agents/stolen.md'), agent('stolen'));
  plugin(p, 'away', {}, { installPath: outside });                                              // the list points elsewhere
  plugin(p, 'up', {}, { installPath: path.join(config(p), 'plugins/cache/../../../../outside') });
  plugin(p, 'root', {}, { installPath: path.join(config(p), 'plugins') });
  const a = plugin(p, 'linkfile', {}); fs.mkdirSync(path.join(a, 'agents'), { recursive: true }); fs.symlinkSync(path.join(outside, 'agents/stolen.md'), path.join(a, 'agents/s.md'));
  const b = plugin(p, 'linkdir', { 'x.txt': 'x' }); fs.symlinkSync(path.join(outside, 'agents'), path.join(b, 'agents'));
  plugin(p, 'listed', {}, { manifest: { name: 'listed', agents: ['../../../../../../outside/agents/stolen.md', path.join(outside, 'agents/stolen.md')] } });
  assert.deepEqual(names(p), []);
});
