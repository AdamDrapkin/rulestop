// "Where your agents come from": each source, how many were found, what is read of it, whether its work can be seen, and
// a switch to hide it.
import { mask } from './mask.mjs';
const FILE = 'Of each agent file, its name and description.';
const NOT = 'No. Its records are not read, so its people are "Can\'t tell right now".';
export const SOURCES = {
  claude: { label: 'Claude Code', reads: `${FILE} Its records for this project.`, seen: 'Yes. A desk lights while the agent works.' },
  codex: { label: 'Codex', reads: `${FILE} Its records for this project.`, seen: 'Yes, for a helper whose role is the agent\'s name.' },
  cursor: { label: 'Cursor', reads: FILE, seen: NOT },
  gemini: { label: 'Gemini command', reads: FILE, seen: NOT },
  copilot: { label: 'GitHub Copilot', reads: FILE, seen: NOT },
  opencode: { label: 'OpenCode', reads: FILE, seen: NOT },
  others: { label: 'Added by you', reads: 'What you wrote under "others" in .office/business.json.', seen: 'No. They run elsewhere, and this office cannot see them working.' },
};
const esc = (s) => mask(String(s ?? '')).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
export function sourceList({ found, theirs, others, hidden }) {
  const also = [];
  const rows = Object.entries(SOURCES).map(([id, s]) => {
    const n = id === 'claude' ? found.agents.length : id === 'others' ? others.length : theirs.agents.filter((a) => a.tool === id).length;
    const wrong = id === 'claude' ? found.broken : theirs.broken.filter((b) => b.tool === id);
    const off = hidden.has(id);
    const cut = (theirs.cut || []).filter((c) => c.tool === id).map((c) => `<p class="wrong">Not all read, ${esc(c.file)} holds ${c.more} more ${c.more === 1 ? 'file' : 'files'} than were read. Only the first 200 of a folder are read.</p>`).join('');
    // none found and nothing wrong: one line for all of these, at the end
    if (!n && !off && !wrong.length && !cut) { also.push(id === 'others' ? 'agents added by you' : s.label); return ''; }
    const rest = wrong.length - 5, left = wrong.slice(0, 5).map((w) => `<p class="wrong">Left out, ${esc(w.file)}: ${esc(w.why)}</p>`).join('') + (rest > 0 ? `<p class="wrong">And ${rest} more ${rest === 1 ? 'file' : 'files'} left out.</p>` : '');
    const flip = n || off ? `<button type="button" class="flip" data-source="${id}" aria-pressed="${off}" aria-label="${off ? 'Show' : 'Hide'} ${s.label}">${off ? 'Show' : 'Hide'}</button>` : '';
    return `<section class="src${off ? ' off' : ''}" data-src="${id}"><h4>${s.label}</h4><p>${n} found${off ? ', hidden' : ''}</p>${flip}<dl><dt>Read</dt><dd>${esc(s.reads)}</dd><dt>Work seen</dt><dd>${esc(s.seen)}</dd></dl>${cut}${left}</section>`;
  });
  return `<div class="pop-in"><h3>Where your agents come from</h3>${rows.join('')}${also.length ? `<p class="also">Also looked for: ${also.join(', ')}.</p>` : ''}</div>`;
}
