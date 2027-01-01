// Rules: the rows of RULES.md, and what holds each. The word is scripts/holds.py's; none is made here.
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { open, words, wrongs } from './text.mjs';
export const FILL = 'No rules written down yet. They show here once RULES.md has them, one row for each thing your agents must keep to.';
const HOLDS = fileURLToPath(new URL('../../../scripts/holds.py', import.meta.url));
function asked(project) {
  try {
    return JSON.parse(execFileSync(process.platform === 'win32' ? 'python' : 'python3', [HOLDS, '--json'], { cwd: project, env: { ...process.env, CLAUDE_PROJECT_DIR: project }, timeout: 10000, stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true }));
  } catch { return null; }
}
export function rules({ project }) {
  const got = open(project, 'RULES.md'), lines = [];
  if (got && !got.wrong) {
    // The rows are the ones holds.py lists. When it cannot be asked, the rows are still shown, as NOT KNOWN.
    const mine = got.lines.flatMap((l, i) => {
      if (!/^\s*\|\s*[A-Za-z]{1,8}-\d+\s*\|/.test(l)) return [];
      const c = l.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((x) => x.replace(/\\\|/g, '|').trim());
      return c[1] ? [{ id: c[0], text: c[1], check: c[6] || '', line: i + 1 }] : [];
    });
    for (const r of (mine.length ? asked(project) : null) ?? mine) {
      lines.push({ id: words(r.id), text: words(r.text.replace(/\\\|/g, '|')), held: r.word === 'HELD', word: r.word || 'NOT KNOWN', note: r.note || '', check: words(r.check), file: got.rel, line: r.line });
    }
  }
  return { lines, wrong: wrongs(got), ...(lines.length ? {} : { empty: FILL }) };
}
