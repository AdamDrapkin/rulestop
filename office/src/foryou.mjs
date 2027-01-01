// "For you": pages the agents made for the person (a report, questions with pictures, a film), in one plain folder,
// <project>/.office/pages. The office finds them there; nobody keeps a list. A page is not trusted: it is served with a
// sandbox that gives it an origin of its own, so it cannot read the office's key or call the office, and it may reach no
// server. The way back stands outside the page, in a frame of the office's own, whose only script stops it for a device taken out; the file is not changed.
import fs from 'node:fs'; import path from 'node:path';
import { createHmac, timingSafeEqual } from 'node:crypto';

const TYPES = { html: 'text/html; charset=utf-8', htm: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8', js: 'text/javascript; charset=utf-8', txt: 'text/plain; charset=utf-8',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', gif: 'image/gif', webp: 'image/webp', avif: 'image/avif', svg: 'image/svg+xml',
  mp4: 'video/mp4', m4v: 'video/mp4', webm: 'video/webm', mov: 'video/quicktime', mp3: 'audio/mpeg', m4a: 'audio/mp4', wav: 'audio/wav', ogg: 'audio/ogg', vtt: 'text/vtt; charset=utf-8', woff2: 'font/woff2' };
const MOST = 200;
const kind = (name) => path.extname(name).slice(1).toLowerCase();

// the folder, or nothing: neither .office nor pages may be a link to somewhere else
function folder(project) {
  let dir = project;
  for (const part of ['.office', 'pages']) {
    dir = path.join(dir, part);
    try { if (!fs.lstatSync(dir).isDirectory()) return ''; } catch { return ''; }
  }
  return dir;
}

// one file under the folder by its parts: no hidden name, no link of either sort anywhere on the way
function find(project, parts) {
  let at = folder(project);
  if (!at || !parts.length || parts.some((p) => !p || p.startsWith('.') || /[/\\\0]/.test(p)) || !Object.hasOwn(TYPES, kind(parts.at(-1)))) return null;
  let stat;
  for (const [i, part] of parts.entries()) {
    at = path.join(at, part);
    try { stat = fs.lstatSync(at); } catch { return null; }
    if (i < parts.length - 1 ? !stat.isDirectory() : !stat.isFile() || stat.nlink > 1) return null;
  }
  return { file: at, size: stat.size, at: stat.mtimeMs, type: TYPES[kind(at)] };
}

const open = (file) => fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0));

const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
const plain = (s) => s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (all, e) => {
  if (e[0] !== '#') return NAMED[e.toLowerCase()] ?? all;
  const n = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : Number(e.slice(1));
  return n > 31 && n <= 0x10ffff ? String.fromCodePoint(n) : ' ';
}).replace(/\s+/g, ' ').trim();

// the page's own title, as words; a page without one goes by its file's name
function titleOf(got, name) {
  let text = '';
  try {
    const fd = open(got.file), buf = Buffer.alloc(65536);
    try { text = buf.toString('utf8', 0, fs.readSync(fd, buf, 0, buf.length, 0)); } finally { fs.closeSync(fd); }
  } catch {}
  const t = plain(/<title(?:\s[^>]*)?>([\s\S]*?)<\/title/i.exec(text)?.[1] || '');
  return [...(t || name.replace(/(\/index)?\.html?$/i, ''))].slice(0, 120).join('');
}

// The ticket stands in a page's address, since a browser sends no header when it opens a page. It opens the pages and
// nothing else, it is not the key, and it changes each day (yesterday's still opens).
const DAY = 86400e3;
const ticketOf = (key, ago = 0) => createHmac('sha256', key).update('for-you\n' + Math.floor(Date.now() / DAY - ago)).digest('hex').slice(0, 32);
const holds = (key, given) => [0, 1].some((ago) => { const a = Buffer.from(ticketOf(key, ago)), b = Buffer.from(given); return a.length === b.length && timingSafeEqual(a, b); });

const address = (name) => name.split('/').map(encodeURIComponent).join('/');

// newest first: every page at the top of the folder, and the index page of a folder inside it
export function pages(project, key) {
  const dir = folder(project);
  let entries = [];
  try { entries = dir ? fs.readdirSync(dir, { withFileTypes: true }) : []; } catch {}
  const found = [];
  for (const e of entries) {
    const name = e.isDirectory() ? e.name + '/index.html' : e.name;
    if (!/\.html?$/i.test(name)) continue;
    const got = find(project, name.split('/'));
    if (got) found.push({ name, got });
  }
  const t = ticketOf(key);
  return found.sort((a, b) => b.got.at - a.got.at).slice(0, MOST)
    .map(({ name, got }) => ({ name, title: titleOf(got, name), at: got.at, url: `/for-you-view/${t}/${address(name)}` }));
}

const safe = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const shell = (title, src) => `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex,nofollow"><title>${safe(title)}</title>
<style>html,body{height:100%;margin:0}body{display:flex;flex-direction:column;height:100dvh;background:#FFFDF8;font:600 15px/20px system-ui,sans-serif}
nav{display:flex;flex-wrap:wrap;gap:8px;padding:calc(8px + env(safe-area-inset-top)) 12px 8px;border-bottom:1px solid #e5dccb}
a{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border-radius:12px;border:1px solid #1E1B16;color:#1E1B16;text-decoration:none}a:first-child{background:#1E1B16;color:#FFFDF8}
iframe{flex:1;min-height:0;width:100%;border:0;background:#fff}</style></head>
<body><script src="/key.js"></script><script src="/foryou-out.js"></script><nav aria-label="Office"><a href="/">Back to the office</a><a href="/#for-you">All pages for you</a></nav>
<iframe sandbox="allow-scripts" allowfullscreen title="${safe(title)}" src="${safe(src)}"></iframe></body></html>`;

const RAW = "sandbox allow-scripts; default-src 'none'; img-src 'self' data:; media-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src 'none'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'";
const SHELL = "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";

export const isPagePath = (pathname) => /^\/for-you(-view)?\//.test(pathname);

// one file of the folder, whole or the piece a film asks for
function give(req, res, got) {
  const head = { 'content-type': got.type, 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer', 'content-security-policy': RAW,
    // the page's own origin is none of the office's, so its pictures must be allowed to it; the address is not guessable
    'cross-origin-resource-policy': 'cross-origin', 'accept-ranges': 'bytes' };
  const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || '');
  let from = 0, to = got.size - 1, code = 200;
  if (range && (range[1] || range[2])) {
    if (range[1]) { from = Number(range[1]); if (range[2]) to = Math.min(to, Number(range[2])); } else from = Math.max(0, got.size - Number(range[2]));
    if (from > to || from >= got.size) { res.writeHead(416, { ...head, 'content-range': `bytes */${got.size}`, 'content-length': 0 }); return res.end(); }
    code = 206; head['content-range'] = `bytes ${from}-${to}/${got.size}`;
  }
  head['content-length'] = Math.max(0, to - from + 1);
  if (!got.size) { res.writeHead(code, head); return res.end(); }
  const stream = fs.createReadStream(null, { fd: open(got.file), start: from, end: to });
  stream.on('error', () => res.destroy());
  res.on('close', () => stream.destroy());
  res.writeHead(code, head);
  stream.pipe(res);
}

// both addresses of a page: /for-you-view/<ticket>/<name> with the way back, /for-you/<ticket>/<name> the file itself
export function pageRoute(req, res, send, { project, key, pathname }) {
  const [, way, ticket, ...rest] = pathname.split('/');
  const no = () => send(404, 'text/plain', 'Not here.');
  if (![key].flat().some((k) => holds(k, ticket || ''))) return send(403, 'text/plain', 'This link to a page is old. Open the page again from "For you" in your office.');
  let parts;
  try { parts = rest.map(decodeURIComponent); } catch { return no(); }
  const got = find(project, parts);
  if (!got) return no();
  if (way === 'for-you') return give(req, res, got);
  if (!/^text\/html/.test(got.type)) return no();
  return send(200, 'text/html', shell(titleOf(got, parts.join('/')), `/for-you/${ticket}/${address(parts.join('/'))}`), { 'content-security-policy': SHELL });
}
