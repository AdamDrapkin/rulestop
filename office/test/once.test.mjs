import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { gather } from '../src/work/index.mjs';

test('a ticket and the run that did it are one piece of work', () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'once-')), project = path.join(home, 'p');
  const dir = path.join(project, '.scratch', 'shop', 'issues'); fs.mkdirSync(dir, { recursive: true });
  const ticket = (n, title, status) => fs.writeFileSync(path.join(dir, `0${n}-t.md`), `# ${title}\n\nStatus: ${status}\nOwner: builder\n`);
  ticket(1, 'Mend the order form', 'resolved'); ticket(2, 'Write the menu', 'claimed'); ticket(3, 'Draw the sign', 'claimed');
  const now = Date.now();
  const run = (n, title, state, extra = {}) => ({ id: 'r' + n, agent: 'builder', title, state, born: now - 60e3, at: now - 1e3, quietMin: 40, file: '/x/r' + n + '.jsonl', line: 'last entry', tool: 'Claude Code', ...extra });
  const state = { main: { asks: [] }, runs: [run(1, 'Mend the order form', 'finished', { ended: true }), run(2, 'write the menu.', 'working'), run(3, 'Draw the sign', 'stuck')], seen: new Map(), tools: [] };
  const w = gather({ project, home, now, state });
  const all = ['doing', 'stuck', 'planned', 'finished'].flatMap((k) => w[k].lines.map((l) => [k, l.text.toLowerCase().replace(/\.$/, '')]));
  for (const t of ['mend the order form', 'write the menu', 'draw the sign']) assert.equal(all.filter((x) => x[1] === t).length, 1, `${t}: ${JSON.stringify(all)}`);
  assert.equal(all.find((x) => x[1] === 'draw the sign')[0], 'stuck', 'a silent run is not hidden behind its ticket');
  fs.rmSync(home, { recursive: true, force: true });
});
