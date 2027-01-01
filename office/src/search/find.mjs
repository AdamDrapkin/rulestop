// The search itself: typed words, small spelling mistakes, word endings, days and agent names over the collected entries.
// Every word asked for has to be found, so that a question with no answer in the records finds nothing. No model, no network.
import { dayOf } from '../work/text.mjs';

const STOP = new Set(('a an the is are was were be been am what who whom whose when where which why how did do does done of on in at to for '
  + 'from by with about and or not my our your their me we i you he she it they this that these those there here any some all has have had '
  + 'can could will would should shall may might must please show find tell give get got us them his her its as if so than then up out').split(' '));
// the words that only frame a question are not looked for: "how far", "who made", "what happened". Alone, they are.
const FRAME = /\b(how) (?:far|many|much|long|often|soon|early|late)\b|\b(who) (?:made|makes)\b|\b(what) (?:happened|happens)\b/g;
// words that glue a question together: they do not count when only part of it can be found
const GLUE = new Set(('need needs make makes making set work works much many new due last next week month year day days time '
  + 'today soon still yet ever people anyone someone').split(' '));
const NEAR = 3;
const KIND_WORDS = { agent: 'agent', work: 'work job', planned: 'planned plan', question: 'question', rule: 'rule', decision: 'decision decided', spend: 'spend spending budget usage', refusal: 'refusal refused stopped blocked', record: 'record' };
const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];
const MONTH = '(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)';
const NTH = '(\\d{1,2})(?:st|nd|rd|th)?';
const DATES = [
  [/\b(\d{4})-(\d\d)-(\d\d)\b/, (m) => [+m[1], +m[2], +m[3]]],
  [new RegExp(`\\b${NTH}\\s+(?:of\\s+)?${MONTH}\\b\\.?(?:,?\\s+(\\d{4}))?`), (m) => [+m[3] || 0, month(m[2]), +m[1]]],
  [new RegExp(`\\b${MONTH}\\b\\.?\\s+${NTH}(?![\\d])(?:,?\\s+(\\d{4}))?`), (m) => [+m[3] || 0, month(m[1]), +m[2]]],
];
const month = (s) => MONTHS.findIndex((m) => m.startsWith(s.slice(0, 3))) + 1;
const p2 = (n) => String(n).padStart(2, '0');

const fold = (s) => String(s).toLowerCase().normalize('NFKD').replace(/\p{M}/gu, '').replace(/['\u2019]s\b/g, '');
const split = (s) => fold(s).match(/[\p{L}\p{N}]+/gu) || [];
// plural, -ed and -ing off, so that "priced", "prices" and "pricing" are one word
export function stem(w) {
  if (w.length < 4 || /\d/.test(w)) return w;
  let s = w;
  if (/ie[sd]$/.test(s) && s.length > 4) s = s.slice(0, -3) + 'y';
  else if (/(?:ss|x|ch|sh)es$/.test(s)) s = s.slice(0, -2);
  else if (/[^su]s$/.test(s)) s = s.slice(0, -1);
  const m = s.match(/^(.{3,}?)(?:ing|ed)$/);
  if (m && /[aeiouy]/.test(m[1])) s = m[1].replace(/([bdgmnprt])\1$/, '$1');
  return s.length > 3 ? s.replace(/e$/, '') : s;
}

// which letters a word has: two words one edit apart differ in at most two of these, so most are passed over at once
const letters = (w) => { let m = 0; for (let i = 0; i < w.length; i++) m |= 1 << (w.charCodeAt(i) % 31); return m; };
const bits = (n) => { let c = 0; for (; n; n &= n - 1) c++; return c; };

export function buildIndex(entries, like = []) {
  const posts = new Map(), sizes = [], names = new Map(), kinds = new Set();
  const seen = new Map(); // word to stem, worked out once
  entries.forEach((e, doc) => {
    kinds.add(e.kind);
    for (const n of [e.who, e.kind === 'agent' ? e.title : '']) if (n) names.set(split(n).join(' '), n);
    const mine = new Map();
    for (const [field, weight] of [[e.title, 3], [e.who, 2], [e.text, 1], [KIND_WORDS[e.kind] || e.kind, 0.5]]) for (const w of split(field)) {
      let s = seen.get(w);
      if (s === undefined) { seen.set(w, (s = stem(w))); if (w.length < 40 && !/\d/.test(w)) (sizes[w.length] ||= []).push([w, s, letters(w)]); }
      if (!(mine.get(s) >= weight)) mine.set(s, weight);
    }
    for (const [s, weight] of mine) { let l = posts.get(s); if (!l) posts.set(s, (l = [])); l.push(doc, weight); }
  });
  const also = new Map(); // a stem to the stems of its like words
  for (const group of like) { const all = group.flatMap((w) => split(w)).map(stem); for (const s of all) also.set(s, new Set([...(also.get(s) || []), ...all])); }
  return { entries, posts, sizes, names, also, kinds: [...kinds].sort(), days: entries.map((e) => (e.date === null ? '' : dayOf(e.date))) };
}

// no more than `most` letters added, dropped, changed or swapped with the neighbour
function near(a, b, most) {
  if (Math.abs(a.length - b.length) > most) return false;
  let two = [], one = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const row = [i]; let low = i;
    for (let j = 1; j <= b.length; j++) {
      let d = Math.min(one[j] + 1, row[j - 1] + 1, one[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, two[j - 2] + 1);
      row.push(d); if (d < low) low = d;
    }
    if (low > most) return false;
    two = one; one = row;
  }
  return one[b.length] <= most;
}
// the stems of the index that stand for one typed word, each with how good a match it is
function meant(index, word) {
  const s = stem(word);
  const liked = [...(index.also.get(s) || [])].filter((t) => t !== s && index.posts.has(t)).map((t) => [t, 0.8]);
  if (index.posts.has(s) || liked.length) return new Map([...(index.posts.has(s) ? [[s, 1]] : []), ...liked]);
  const most = /\d/.test(word) || word.length < 4 ? 0 : word.length < 8 ? 1 : 2, out = new Map();
  const mask = letters(word);
  // a stem is up to four letters shorter than its word, so words that much longer are looked at too
  if (most) for (let n = word.length - most; n <= word.length + most + 4; n++) for (const [w, t, m] of index.sizes[n] || []) {
    if (bits(mask ^ m) <= 2 * most + 4 && !out.has(t) && (near(word, w, most) || near(s, t, most))) out.set(t, 0.6);
  }
  return out;
}

function dateAsked(q, now) {
  const today = new Date(now);
  const word = q.match(/\b(yesterday|today)\b/);
  if (word) { const d = new Date(now); if (word[1] === 'yesterday') d.setDate(d.getDate() - 1); return { rest: q.replace(word[0], ' '), date: dayOf(d.getTime()) }; }
  for (const [re, read] of DATES) {
    const m = q.match(re);
    if (!m) continue;
    const [y, mo, d] = read(m);
    if (mo < 1 || mo > 12 || d < 1 || d > 31) continue;
    const date = `${y || today.getFullYear()}-${p2(mo)}-${p2(d)}`;
    return { rest: q.replace(m[0], ' '), date, anyYear: !y };
  }
  return { rest: q, date: null };
}

// one line of the text around the first word that matched
function lineAt(e, stems) {
  const lines = e.text.split('\n').filter((l) => l.trim());
  let line = lines[0] || e.title, at = 0;
  find: for (const l of [...lines, e.title]) for (const m of l.matchAll(/[\p{L}\p{M}\p{N}]+/gu)) if (stems.has(stem(fold(m[0])))) { line = l; at = m.index; break find; }
  if (line.length <= 160) return line.trim();
  const from = Math.max(0, Math.min(at - 60, line.length - 160));
  return `${from ? '\u2026' : ''}${line.slice(from, from + 160).trim()}${from + 160 < line.length ? '\u2026' : ''}`;
}

export function search(index, query, { now = Date.now(), limit = 20, offset = 0 } = {}) {
  const { entries } = index;
  const { rest, date, anyYear } = dateAsked(fold(String(query ?? '').slice(0, 500)), now);
  const all = split(rest), framed = split(all.join(' ').replace(FRAME, '$1$2$3')), asked = [...new Set(framed.filter((w) => !STOP.has(w)))].slice(0, 16);
  const phrase = ` ${all.join(' ')} `;
  const name = [...index.names].filter(([k]) => k && phrase.includes(` ${k} `)).sort((a, b) => b[0].length - a[0].length)[0]?.[1] || null;
  const searched = { words: asked, date, name, count: entries.length, kinds: index.kinds };
  if (!asked.length && !date) return { total: 0, hits: [], searched };

  const stems = new Set();
  const terms = asked.map((w) => {
    const scores = new Map(), sure = new Set(); // sure: the word itself or a like word, not a guess at its spelling
    for (const [s, good] of meant(index, w)) {
      stems.add(s);
      const l = index.posts.get(s), rare = Math.log(1 + (2 * entries.length) / l.length);
      for (let i = 0; i < l.length; i += 2) { const v = l[i + 1] * good * rare; if (!(scores.get(l[i]) >= v)) scores.set(l[i], v); if (good >= 0.8) sure.add(l[i]); }
    }
    scores.sure = sure;
    return scores;
  });
  const solid = terms.filter((_, i) => !GLUE.has(asked[i]));
  terms.sort((a, b) => a.size - b.size);

  const onDay = (i) => (anyYear ? index.days[i].slice(5) === date.slice(5) : index.days[i] === date) || entries[i].text.includes(date);
  const found = [];
  const consider = (i) => {
    let score = 0;
    for (const t of terms) { const v = t.get(i); if (v === undefined) return; score += v; }
    if (date && !onDay(i)) return;
    // an agent asked for by name alone comes before what they did
    if (name && entries[i].kind === 'agent' && entries[i].title === name) score += 100;
    found.push({ i, score });
  };
  if (terms.length) for (const i of terms[0].keys()) consider(i); else for (let i = 0; i < entries.length; i++) consider(i);
  found.sort((a, b) => b.score - a.score || (entries[b.i].date || 0) - (entries[a.i].date || 0) || a.i - b.i);

  const show = ({ i }) => {
    const e = entries[i];
    return { id: e.id, kind: e.kind, title: e.title, line: lineAt(e, stems), date: e.date, who: e.who, where: e.where };
  };
  // nothing holds every word of a longer question: the few that hold at least half of it are offered, and called that
  let near = [];
  if (!found.length && asked.length > 2 && solid.length) {
    const least = solid.length > 2 ? Math.max(2, Math.ceil(solid.length / 2)) : 1, close = new Map();
    for (const t of solid) for (const [i, v] of t) { if (!t.sure.has(i)) continue; const c = close.get(i) || { i, n: 0, score: 0 }; c.n++; c.score += v; close.set(i, c); }
    near = [...close.values()].filter((c) => c.n >= least && (!date || onDay(c.i)))
      .sort((a, b) => b.n - a.n || b.score - a.score || (entries[b.i].date || 0) - (entries[a.i].date || 0) || a.i - b.i).slice(0, NEAR);
  }
  return { total: found.length, hits: found.slice(offset, offset + limit).map(show), near: near.map(show), searched };
}
