// The like words of one project: .office/like-words.json, groups of words that stand for each other in the search.
import path from 'node:path';
import { own } from '../shape.mjs';
import { officeDir, write } from '../store.mjs';

const FILE = 'like-words.json', GROUPS = 200, WORDS = 8;
const WORD = /^\p{L}[\p{L}\p{N}-]{1,29}$/u;
const clean = (g) => [...new Set((Array.isArray(g) ? g : []).filter((w) => typeof w === 'string' && WORD.test(w)).map((w) => w.toLowerCase()))].slice(0, WORDS);

export function likeWords(project) {
  try {
    const list = JSON.parse(own(project, FILE, 64 << 10) || '[]');
    return (Array.isArray(list) ? list : []).slice(0, GROUPS).map(clean).filter((g) => g.length > 1);
  } catch { return []; }
}

// one group a line, words separated by commas; gives the groups added, or null when a line is not that
export function addLike(project, text) {
  const lines = String(text).split('\n').map((l) => l.split(',').map((w) => w.trim()).filter(Boolean)).filter((l) => l.length);
  if (!lines.length || lines.some((l) => l.length < 2 || l.length > WORDS || !l.every((w) => WORD.test(w)))) return null;
  let all = likeWords(project);
  for (const line of lines.map(clean)) {
    const same = all.filter((g) => g.some((w) => line.includes(w)));
    all = [...all.filter((g) => !same.includes(g)), clean([...same.flat(), ...line])];
  }
  write(path.join(officeDir(project), FILE), JSON.stringify(all.slice(-GROUPS)));
  return lines;
}
