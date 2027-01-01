// Three set-ups run from start to end in throwaway projects: none of ours, only ours, and five of theirs with three of ours.
// Set-up is the real setup.py; the office is read and, when OFFICE_PLAYWRIGHT names a Playwright, drawn at two widths.
// OFFICE_SHOTS: a folder for the pictures. No coding tool and no model is started.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { snapshot } from '../src/model.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject, put, mainLog, session, run } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, shots = process.env.OFFICE_SHOTS;
const SETUP = fileURLToPath(new URL('../../scripts/setup.py', import.meta.url));
const OURS = ['auditor', 'builder', 'checker', 'lead', 'money-keeper', 'researcher', 'writer'];
const md = (name, does) => `---\nname: ${name}\ndescription: ${does}\n---\nTheirs.\n`;
const THEIRS = {
  '.claude/agents/pipe-fitter.md': md('pipe-fitter', 'Fixes and builds the pipe orders'),
  '.claude/agents/scribe.md': md('scribe', 'Writes the quotes and emails'),
  '.claude/agents/bean.md': md('bean', 'Keeps the invoices and the budget'),
  '.cursor/agents/painter.md': md('painter', 'Designs the signs'),
  '.codex/agents/runner.toml': 'name = "runner"\ndescription = "Does odd things"\n',
};
const SETUPS = {
  'none-of-ours': { theirs: ['.claude/agents/pipe-fitter.md', '.claude/agents/scribe.md', '.claude/agents/bean.md'], order: ['keep'], added: [] },
  'only-ours': { theirs: [], order: ['ours', '--yes'], added: OURS },
  'five-and-three': { theirs: Object.keys(THEIRS), order: ['mix', 'auditor', 'checker', 'lead', '--yes'], added: ['auditor', 'checker', 'lead'] },
};
function start(name) {
  const s = SETUPS[name], p = makeProject(0); session(p); mainLog(p);
  for (const rel of s.theirs) put(path.join(p.project, rel), THEIRS[rel]);
  const env = { ...process.env, HOME: p.home, USERPROFILE: p.home, CLAUDE_CONFIG_DIR: path.join(p.home, '.claude'), CLAUDE_PROJECT_DIR: p.project };
  const out = execFileSync(process.platform === 'win32' ? 'python' : 'python3', ['-B', SETUP, '--agents', ...s.order], { cwd: p.project, env, encoding: 'utf8' });
  change(p.project, { onboard: { step: 'done', read: true } });
  if (s.theirs.includes('.claude/agents/scribe.md')) run(p, 'scribe');
  return { p, s, out };
}

for (const name of Object.keys(SETUPS)) {
  test(`${name}: theirs are untouched, ours are those asked for, and every room on the floor has someone`, () => {
    const { p, s } = start(name), agents = path.join(p.project, '.claude/agents');
    for (const rel of s.theirs) assert.equal(fs.readFileSync(path.join(p.project, rel), 'utf8'), THEIRS[rel]);
    const added = fs.existsSync(agents) ? fs.readdirSync(agents).map((f) => f.slice(0, -3)).filter((n) => OURS.includes(n)).sort() : [];
    assert.deepEqual(added, [...s.added].sort());
    const seen = snapshot({ project: p.project, home: p.home });
    assert.equal(seen.facts.found, s.theirs.length + s.added.length);
    assert.ok(seen.facts.rooms.every((r) => r.members.length), 'an empty room');
    // nothing but what the people of theirs and ours need, and the lead's room, where the person's own session sits
    assert.deepEqual(seen.facts.rooms.map((r) => r.id).sort(), [...new Set(seen.facts.people.map((x) => x.room))].sort());
    assert.equal(/New here/.test(seen.slab), s.theirs.length > 0, 'theirs are asked about, ours are not');
  });

  test(`${name}: drawn at 1440 and 390`, { skip: !lib, timeout: 90e3 }, async (t) => {
    const { p } = start(name), srv = await serve({ project: p.project, home: p.home, port: 0 });
    t.after(() => { srv.close(); srv.closeAllConnections(); });
    const chrome = await (await import(lib)).default.chromium.launch();
    t.after(() => chrome.close());
    for (const [width, height] of [[1440, 900], [390, 844]]) {
      const page = await chrome.newPage({ viewport: { width, height } }), broke = []; page.setDefaultTimeout(8000);
      page.on('pageerror', (e) => broke.push(e.message));
      await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
      await page.waitForSelector('#slab h2');
      await page.addStyleTag({ content: '*{animation:none!important;transition:none!important}' });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'wider than the screen');
      assert.deepEqual(broke, []);
      if (shots) await page.screenshot({ path: path.join(shots, `${name}-${width}.png`), fullPage: true });
      await page.close();
    }
  });
}
