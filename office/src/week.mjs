// The week's and the 5-hour limit, as the person's status line wrote them with their yes (bin/week.mjs). Without that
// file, or once a window has started again, nothing is said.
import path from 'node:path';
import { readPlain } from './store.mjs';
import { claudeHome } from './reads.mjs';

export const weekFile = (home) => path.join(claudeHome(home), 'rulestop', 'week', 'week.json');
const ago = (age) => (age < 1 ? 'just now' : age < 90 ? `${age} min ago` : age < 2880 ? `${Math.round(age / 60)} h ago` : `${Math.round(age / 1440)} days ago`);
export function weekWords(home, now = Date.now()) {
  let kept;
  try { kept = JSON.parse(readPlain(weekFile(home), 4096)); } catch { return ''; }
  const said = [["seven_day", "the week's limit"], ['five_hour', 'the 5-hour limit']].map(([key, of]) => {
    const w = kept?.[key], used = w?.used_percentage, age = Math.max(0, Math.round((now - w?.at) / 60000));
    return Number.isFinite(used) && used >= 0 && used <= 100 && w.resets_at * 1000 > now && age < 7 * 1440 ? { used: `${Math.floor(used)}%`, of, when: ago(age) } : null;
  }).filter(Boolean);
  if (!said.length) return '';
  // each figure keeps its own time: said once where the two are the same
  const one = said.every((s) => s.when === said[0].when);
  const words = said.map((s, i) => `${s.used} of ${s.of}${i ? '' : ' used'}${one ? '' : `, reported ${s.when}`}`);
  return one ? `${words.join(', ')}, reported ${said[0].when}` : words.join('; ');
}
