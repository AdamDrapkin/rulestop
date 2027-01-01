// What was done (PROGRESS.md or the log that stands in its place) and the one next step (NEXT.md).
import { first, open, words, dayIn, item, under, nothing, chosen, wrongs } from './text.mjs';
export const FILL = { done: 'Nothing noted as done yet. It shows here once your agent adds a line to PROGRESS.md after each piece of work.', next: 'No next step written down. It shows here once NEXT.md names one.' };
export function progress({ project }) {
  const got = first(project, ['PROGRESS.md', 'WORKLOG.md', 'CHANGELOG.md', 'docs/log.md']), lines = [];
  let under_ = ''; // a heading with a day in it dates the list below it
  if (got && !got.wrong) got.lines.forEach((l, i) => {
    if (/^#/.test(l)) { under_ = dayIn(l); return; }
    const list = /^\s*(?:[-*+]|\d+[.)])\s+/.test(l), text = words(item(l), 400).replace(/^\[[ xX]\]\s*/, ''), own = dayIn(text.slice(0, 14)), day = own || (list ? under_ : '');
    if (!text || /^\s*[-*+]\s+\[ \]/.test(l) || (!own && !list)) return;
    const said = own ? text.replace(/^\W*\d{4}-\d\d-\d\d[\s:,.;-]*/, '') : text;
    if (said) lines.push({ text: words(said), day, file: got.rel, line: i + 1 });
  });
  const name = chosen(project, 'handover', 'notes_file') || 'NEXT.md', n = open(project, name);
  let next = null;
  if (n && !n.wrong) {
    const part = ['The next step', 'Next step', 'Next'].map((t) => under(n, t)).find((x) => x.length) || (name === 'NEXT.md' && !n.lines.some((l) => /^##\s/.test(l)) ? n.lines.map((text, i) => ({ text, line: i + 1 })).filter((x) => x.text.trim() && !/^#|^(?:Read|Example)\b/.test(x.text)) : []);
    const at = part.find((x) => !nothing(item(x.text)));
    if (at) next = { text: words(item(at.text)), file: n.rel, line: at.line };
  }
  return { lines, next, wrong: [...wrongs(got), ...wrongs(n)], empty: { ...(lines.length ? {} : { done: FILL.done }), ...(next ? {} : { next: FILL.next }) } };
}
