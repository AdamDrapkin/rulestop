// What leaves for the page: whatever looks like a key or a password is blanked, and a home folder is written ~.
// Only for what is shown: nothing masked is ever written back into the person's files.
export const BLANK = '[hidden]';
// Each pattern that opens with a run of letters is tried only where such a run starts, so that one very long line takes
// time by its length and not by its length squared.
// shapes recognised on their own. 48 hex letters is the office's own key; 40 is a commit id and stays
const KEYS = [
  /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)/g,
  /\b(?:sk|rk|pk)[-_](?=[A-Za-z_-]*\d)[A-Za-z0-9_-]{16,}/g, /\bgh[pousr]_[A-Za-z0-9]{16,}/g, /\bgithub_pat_\w{20,}/g, /\bAKIA[0-9A-Z]{16}\b/g,
  /\bAIza[\w-]{30,}/g, /\bxox[abprs]-[\w-]{10,}/g, /(?<![\w-])eyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]+/g, /\b[0-9a-f]{48}\b/g,
  /(?<![A-Za-z0-9+=])(?=[A-Za-z0-9+=]*\d)(?=[A-Za-z0-9+=]*[a-z])(?=[A-Za-z0-9+=]*[A-Z])[A-Za-z0-9+=]{32,}/g,
];
// what is written after a word that says it is one: after "=" anything, otherwise only what has a figure or a sign in it
const WORD = '(?<![A-Za-z])((?:password|passwd|passcode|pwd|secret|token|api[ _-]?key|access[ _-]?key|private[ _-]?key|key)["\'`]?';
const SET = new RegExp(`${WORD}=)(?!\\[hidden\\])["'\`]?[^\\s"'\`,;&]{4,}["'\`]?`, 'gi');
const SAID = new RegExp(`${WORD}\\s*(?:[:=]|\\bis\\b)\\s*|bearer\\s+)(?!\\[hidden\\])["'\`]?(?=[^\\s"'\`,;]*[\\d!@#$%^&*])(?!\\d{1,3}(?:,\\d{3})+\\b)[^\\s"'\`,;]{6,}["'\`]?`, 'gi');
const URL_PASS = /((?<![a-z0-9+.-])[a-z][a-z0-9+.-]*:\/\/[^\s/:@]*:)[^\s/]+@/gi;
// not inside a web address: the character before is no part of a name
const HOME = /(?<![\w.~-])(?:\/home\/|\/Users\/|[A-Za-z]:\\Users\\)[^\\/\s"'<>:]+/g;
// a tool's folder of records is named after the project's whole path, the person's name in it
const SLUG = /(\.claude[\\/]projects[\\/])-[^\\/\s"'<>]+/g;

export function mask(v) {
  if (typeof v !== 'string') return v;
  return KEYS.reduce((s, re) => s.replace(re, BLANK), v).replace(URL_PASS, `$1${BLANK}@`).replace(SET, `$1${BLANK}`).replace(SAID, `$1${BLANK}`)
    .replace(HOME, '~').replace(SLUG, '$1…');
}
// every string in an answer; names of fields are left
export function maskDeep(v) {
  if (Array.isArray(v)) return v.map(maskDeep);
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, maskDeep(x)]));
  return mask(v);
}
