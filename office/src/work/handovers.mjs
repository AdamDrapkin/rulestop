// Handover files: where unfinished work stands, for whoever goes on with it. HANDOVER.md, and one in handovers/ for each
// named piece of work. One that was closed is left out. And the questions kept for the person in QUESTIONS.md.
import { open, names, first, words, nothing, item, under, chosen, wrongs } from './text.mjs';
export const FILL = { handovers: 'No handover here. When your agent stops with work half done it writes HANDOVER.md, and that shows here.', questions: 'No question is written down for you. Your agent keeps them in QUESTIONS.md, under "Open".' };
const PARTS = { asked: 'Asked', left: 'Not done', waits: 'Waiting on the person', next: 'Next step' };
export function handovers({ project }) {
  const list = [], wrong = [];
  const main = first(project, [chosen(project, 'handover', 'handover_file'), 'HANDOVER.md', 'HANDOFF.md'].filter(Boolean));
  const all = [main, ...names(project, 'handovers').filter((n) => /^[\w][\w-]*\.md$/.test(n)).slice(0, 200).map((n) => open(project, `handovers/${n}`))];
  for (const got of all) {
    if (!got) continue;
    if (got.wrong) { wrong.push(got.wrong); continue; }
    if (got.raw.includes('<!-- rulestop handover closed -->')) continue;
    const h = { file: got.rel, name: got === main ? '' : got.rel.replace(/^.*\/|\.md$/g, '').replace(/[-_]+/g, ' '), at: got.at, line: 1 };
    for (const [k, title] of Object.entries(PARTS)) h[k] = under(got, title).map((x) => ({ text: words(item(x.text)), line: x.line, file: got.rel })).filter((x) => !nothing(x.text));
    if (Object.keys(PARTS).some((k) => h[k].length)) { h.line = (h.next[0] || h.left[0] || h.waits[0] || h.asked[0]).line; list.push(h); }
  }
  return { list, wrong, ...(list.length ? {} : { empty: FILL.handovers }) };
}
export function questions({ project }) {
  const got = open(project, chosen(project, 'door', 'questions_file') || 'QUESTIONS.md'), seen = new Set();
  const lines = !got || got.wrong ? [] : under(got, 'Open').filter((x) => !/^\s*(?:[-*+]|\d+[.)])?\s*\[[xX]\]/.test(x.text)).map((x) => ({ text: words(item(x.text).replace(/^\[ ?\]\s*/, '')), file: got.rel, line: x.line })).filter((x) => !nothing(x.text) && !seen.has(x.text) && seen.add(x.text));
  return { lines, wrong: wrongs(got), ...(lines.length ? {} : { empty: FILL.questions }) };
}
