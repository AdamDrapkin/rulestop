// GET /search.json?q=&from= : the server has already checked the key and the welcome yes. The browser gets 20 hits
// at a time and never the whole index.
import os from 'node:os';
import { collect } from './collect.mjs';
import { buildIndex, search } from './find.mjs';
import { likeWords } from './like.mjs';

export const PAGE = 20, MOST_QUERY = 200, KEEP_MS = 4000;
// the page's own two files, beside the others the server serves (paths are from src)
export const SEARCH_FILES = { '/search.js': ['search-view.js', 'text/javascript'], '/search.css': ['search.css', 'text/css'] };

// typing asks often: what was read is kept for a few seconds, per project
const kept = new Map();
function indexFor(project, home, now) {
  const at = project + '\n' + home, was = kept.get(at);
  if (was && now - was.at < KEEP_MS) return was.index;
  const index = Promise.resolve(collect({ project, home, now })).then((entries) => buildIndex(entries, likeWords(project)));
  kept.set(at, { at: now, index });
  index.catch(() => kept.delete(at));
  return index;
}

export function searchRoute(send, { project, home = os.homedir(), url }) {
  const query = (url.searchParams.get('q') || '').slice(0, MOST_QUERY), from = Number(url.searchParams.get('from'));
  const offset = Number.isInteger(from) && from > 0 && from <= 1e5 ? from : 0, now = Date.now();
  // the request is answered later than the server's own catch can see, so its failures are caught here
  Promise.resolve().then(() => indexFor(project, home, now))
    .then((index) => search(index, query, { now, limit: PAGE, offset }))
    .then((got) => send(200, 'application/json', JSON.stringify(got)))
    .catch(() => send(500, 'text/plain', 'The search could not be done.'));
}
