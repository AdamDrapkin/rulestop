// Agents that come from Claude Code plugins. Reads the installed list, the switched-on setting, each plugin's manifest
// and the header of its agent files. Every path from the list is untrusted: nothing outside the plugin's own folder is read.
import fs from 'node:fs'; import path from 'node:path';
import { claudeHome, pluginList, settingsFiles } from './reads.mjs';

const MOST = 200; // agent files of one plugin
const object = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
const real = (f) => { try { return fs.realpathSync(f); } catch { return null; } };
const inside = (root, f) => f === root || f.startsWith(root + path.sep);
// a file that resolves inside `root`, is a plain file and is small
function within(root, f) {
  const r = real(f);
  try { return r && inside(root, r) && fs.statSync(r).isFile() ? r : null; } catch { return null; }
}
function json(f) { try { const s = fs.statSync(f); return s.isFile() && s.size < 1 << 20 ? object(JSON.parse(fs.readFileSync(f, 'utf8'))) : null; } catch { return null; } }
const usable = (n) => typeof n === 'string' && /^[^\s@:/\\<>"'\u0000-\u001f]{1,64}$/.test(n);

function walk(root, dir, parts, out) {
  let list; try { const r = real(dir); if (!r || !inside(root, r)) return; list = fs.readdirSync(r, { withFileTypes: true }); } catch { return; }
  for (const e of list.sort((a, b) => a.name.localeCompare(b.name))) {
    if (out.length >= MOST) return;
    const f = path.join(dir, e.name);
    if (e.name.endsWith('.md')) { const r = within(root, f); if (r) out.push({ file: r, parts, stem: e.name.slice(0, -3) }); }
    else if (e.isDirectory() && parts.length < 3) walk(root, f, [...parts, e.name], out);
  }
}
// [{ plugin, files: [{ file, parts (subfolders), stem }] }] for the plugins installed and switched on for this project
export function pluginFiles(project, home) {
  const config = claudeHome(home);
  const installed = object(json(pluginList(home))?.plugins);
  // with no plugin installed the settings files are not opened at all
  if (!Object.keys(installed).length) return [];
  // lowest first; a later file wins for the plugins it names
  const on = Object.assign({}, ...settingsFiles(project, home)
    .map((f) => object(json(f)?.enabledPlugins)));
  const plugins = real(path.join(config, 'plugins')), out = [], taken = new Set();
  if (!plugins) return out;
  for (const [id, entries] of Object.entries(installed).sort((a, b) => a[0].localeCompare(b[0]))) {
    if (on[id] !== true || !Array.isArray(entries)) continue;
    const here = entries.find((e) => e?.projectPath && real(String(e.projectPath)) === project) || entries.find((e) => e && !e.projectPath && ['user', 'managed'].includes(e.scope));
    if (!here || typeof here.installPath !== 'string') continue;
    const root = real(here.installPath);
    // the folder has to lie at least one step under Claude Code's plugins folder
    if (!root || root === plugins || !inside(plugins, root)) continue;
    const manifestFile = path.join(root, '.claude-plugin', 'plugin.json');
    let manifest = {};
    if (fs.existsSync(manifestFile)) { const r = within(root, manifestFile); manifest = r && json(r); if (!manifest) continue; }
    const plugin = manifest.name ?? id.split('@')[0];
    if (!usable(plugin) || taken.has(plugin)) continue;
    taken.add(plugin);
    const files = [];
    if (manifest.agents !== undefined) {
      // a list in the manifest replaces the agents folder
      for (const a of [manifest.agents].flat().slice(0, MOST)) {
        if (typeof a !== 'string' || !a.startsWith('./') || !a.endsWith('.md')) continue;
        const r = within(root, path.join(root, a));
        if (r) { const parts = path.normalize(a).split(path.sep).slice(0, -1); files.push({ file: r, parts: parts[0] === 'agents' ? parts.slice(1) : [], stem: path.basename(a, '.md') }); }
      }
    } else walk(root, path.join(root, 'agents'), [], files);
    if (files.length) out.push({ plugin, files });
  }
  return out;
}
