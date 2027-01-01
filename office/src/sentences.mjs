// Plain sentences made by code from a job's short title and its state. No model call, no message text.
const VERB = { build: 'being built', check: 'being checked', design: 'being designed', review: 'being reviewed', research: 'being looked into', write: 'being written', fix: 'being fixed' };
const ROLE = [[/^design(?:er)?\b(?: decision)?\s*:?\s*(?:of (?:the )?)?/i, 'design'], [/^review(?:er)?\b\s*:?\s*(?:of )?(?:the )?/i, 'review'], [/^build(?:er)?\b\s*:?\s*/i, 'build'], [/^check(?:er)?\b\s*:?\s*/i, 'check'],
  [/^(?:helper|researcher|research|lookups?)\b\s*:?\s*/i, 'research'], [/^writer?\b\s*:?\s*/i, 'write'], [/^fix(?: the)?\b\s*:?\s*/i, 'fix']];
const PATHS = /(?:~|\.{1,2})?\/[\w<>{}.-]+(?:\/[\w<>{}.-]*)+|\b[\w.-]+\/[\w<>.-]+\/[\w<>./-]*|\b[\w./-]+\.(?:md|mjs|js|json|tsv|sh|log|html|py|ts|env)\b/g;
export const plain = (t) => String(t || '').replace(PATHS, '').replace(/[*`|<>]/g, ' ').replace(/\u2014/g, ', ').replace(/\s+([,.;:?])/g, '$1').replace(/([;:,])[;:,]+/g, '$1').replace(/\s+/g, ' ').trim();
export function dropBrackets(t) { let was; do { was = t; t = t.replace(/\s*[([{][^()[\]{}]*[)\]}]/g, ''); } while (t !== was); return t; }
const JARGON = /\b(tickets?|branch(?:es)?|worktrees?|commits?|sessions?|agents?|subagents?)\b|\d|[/\\_]|\(|\b[a-z]+-\d/i;
function thingOf(title) {
  let t = plain(title).replace(/\.$/, ''), kind = '';
  for (const [re, k] of ROLE) if (re.test(t)) { kind = k; t = t.replace(re, ''); break; }
  if (/^(?:organi[sz]e|fix|add|make|write|move|check|clean|remove|update|try|run|set|put|draw|record|read|find|rewrite|repair|decide|prove|test|build|port|finish|close|merge)\b/i.test(t) || /,/.test(t)) return null;
  t = t.replace(/^(the|a|an)\s+/i, '').trim();
  if (!kind || !t || JARGON.test(t) || /\s(in|on|by|from|against|with|into|about|over|under|between|before|after|per|vs|than|and|then|so|if|whether|that)\s|\.\w|^(and|or|out|up)\b/i.test(t) || t.split(/\s+/).length > 9 || t.length < 4) return null;
  return { kind, thing: t };
}
export function titleWords(title) {
  const t = dropBrackets(plain(title)).split(/(?<=[.?!])\s+(?=[A-Z])/)[0].replace(/[\s:;,.]+$/, '');
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : 'A job with no title';
}
export function sentence(title, state = 'running') {
  // it is the job that is stuck, not the thing its title names, so the title is said as it is
  if (state === 'stuck') { const t = titleWords(title); return `Silent: ${/^[A-Z](?![A-Z])/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t}`; }
  const x = thingOf(title); if (!x) return titleWords(title);
  const head = x.thing.split(/\s+(?:with|at|to|for|of)\s+/)[0], are = /[^s]s$/i.test(head) || / and /.test(head) ? 'are' : 'is';
  return `The ${x.thing} ${are} ${VERB[x.kind]}`;
}
// the short words over a desk
export function tagWords(title) {
  const x = thingOf(title), t = x && x.thing.length <= 34 ? x.thing : 'Working';
  return t.charAt(0).toUpperCase() + t.slice(1);
}
// the words of the signs over people's heads: the same as in the lists
export const SIGNS = { need: 'Needs you', error: 'Stopped by an error', stopped: 'Stopped', silent: 'Silent', done: 'Finished' };
// the reason on the card, beside the person
export const WHY = { error: 'An error ended its turn.', stopped: 'You stopped it.', done: 'It finished its job.' };
// the main session's present step, from the tool's name alone
export const STEPS = { Read: 'Reading files', Grep: 'Searching the files', Glob: 'Searching the files', Edit: 'Writing changes', Write: 'Writing changes', NotebookEdit: 'Writing changes', Bash: 'Running a command', Agent: 'Handing out work', Task: 'Handing out work', WebSearch: 'Looking something up', WebFetch: 'Looking something up' };
export const ASKED = { AskUserQuestion: 'Claude Code asked you a question.', ExitPlanMode: 'Claude Code has a plan waiting for your yes.', waiting: 'Claude Code is waiting for you.', 'codex-question': 'Codex asked a question that has no answer on record.' };
// what the checks' log says of another tool: that it was told to ask. Codex cannot ask from a hook and is refused instead
export const askedWords = (tool) => (tool === 'Codex' ? 'Codex was refused until you run the line it names.' : `${tool} was told to ask you.`);
