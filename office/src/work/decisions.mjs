// Decisions: DECISIONS.md (one line each: day, what, who said it, why), or a folder with one file for each.
import { first, names, open, words, dayIn, item, wrongs } from './text.mjs';
const NAMES = ['', 'docs/'].flatMap((d) => ['DECISIONS.md', 'decisions.md', 'Decisions.md', 'DECISION-LOG.md', 'decision-log.md', 'DECISIONS.txt', 'decisions.txt'].map((n) => d + n));
const FOLDERS = ['', 'docs/'].flatMap((d) => ['decisions', 'adr', 'adrs'].map((n) => d + n));
export const FILL = 'No decisions written down yet. They show here once your agent keeps them in DECISIONS.md, one line each with the day.';
export function decisions({ project }) {
  const got = first(project, NAMES), lines = [];
  if (got && !got.wrong) got.lines.forEach((l, i) => {
    // a line of the file's own explanation is neither in a list nor begins with a day
    const list = /^\s*(?:[-*+]|\d+[.)])\s+/.test(l), text = words(item(l), 400), day = dayIn(text.slice(0, 14));
    if (!day && !list || !text) return;
    const said = text.match(/(?:Said|Decided) by:?\s+([^.]{1,80})/i), why = text.match(/(?:Reason|Why):\s*([^.]{1,200})/i);
    lines.push({ text: words((day ? text.replace(/^\W*\d{4}-\d\d-\d\d\W*/, '') : text).replace(/\s*(?:Reason: not given|Said by: [^.]{1,80})\.?/gi, '')), day, by: said ? words(said[1], 80) : '', why: why && !/^not given/i.test(why[1]) ? words(why[1]) : '', file: got.rel, line: i + 1 });
  });
  else for (const dir of FOLDERS) {
    for (const n of names(project, dir).filter((x) => /^[^.].*\.md$/i.test(x) && !/^(readme|index|template)/i.test(x)).slice(0, 500)) {
      const f = open(project, `${dir}/${n}`), at = f && !f.wrong ? f.lines.findIndex((l) => /^#\s+\S/.test(l)) : -1;
      if (at >= 0) lines.push({ text: words(f.lines[at].slice(1)), day: dayIn(f.lines.slice(0, 20).join('\n')) || dayIn(n), by: '', why: '', file: f.rel, line: at + 1 });
    }
    if (lines.length) break;
  }
  return { lines, wrong: wrongs(got), ...(lines.length ? {} : { empty: FILL }) };
}
