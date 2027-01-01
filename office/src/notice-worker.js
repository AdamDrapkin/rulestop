// The office's own service worker. A mobile browser refuses `new Notification` from a page, so the page shows its notice
// through this. So that the office opens with no connection, it also keeps the page's own files, once the page asks it to:
// only answers the office marked, each up to a fixed size, never what the office knows about you. A kept file is handed out
// only when nothing answers; whatever does answer, another program too, is shown as it is. It takes no push.
// On the computer's own address it keeps nothing and answers no request.
const SHELL = 'office-shell-2', COPY = 'office-kept-2', MOST = 1000000, WAIT = 5000;
const FILE = /^\/$|^\/[\w.-]+\.(js|mjs|css|woff2)$/;
const LOCAL = /^(127(\.\d+){3}|localhost|\[::1\])$/.test(self.location.hostname);
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(Promise.all(['office-shell', 'office-kept', ...(LOCAL ? [SHELL, COPY] : [])]
  .map((n) => caches.delete(n))).then(() => self.clients.claim())));
// once nothing has answered, the kept files are handed out at once for a while: a page is many of them
let silent = 0;
// whatever answers, whole; nothing for silence: no answer, a cut or hanging one, a relay that reaches nothing, a network sign-in
async function ask(what) {
  const stop = new AbortController(), t = setTimeout(() => stop.abort(), WAIT);
  try {
    const r = await fetch(what, { cache: 'no-store', signal: stop.signal });
    if (r.type === 'opaqueredirect') return r;
    if (r.headers.get('x-office') !== '1' && [502, 504, 511].includes(r.status)) return null;
    const body = await r.arrayBuffer();
    return new Response([204, 205, 304].includes(r.status) ? null : body, { status: r.status, headers: r.headers });
  } catch { return null; } finally { clearTimeout(t); }
}
async function keep(path, r) {
  if (r.status !== 200 || r.headers.get('x-office') !== '1') return;
  if ((await r.clone().arrayBuffer()).byteLength <= MOST) await (await caches.open(SHELL)).put(path, r.clone());
}
self.addEventListener('message', (e) => {
  const files = LOCAL ? [] : [].concat(e.data?.keep || []).filter((f) => FILE.test(f)).slice(0, 60);
  e.waitUntil(Promise.all(files.map(async (f) => { const r = await ask(f); if (r) await keep(f, r); })));
});
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (LOCAL || e.request.method !== 'GET' || u.origin !== self.location.origin || !FILE.test(u.pathname) || u.search === '?now') return;
  e.respondWith((async () => {
    const had = await caches.match(u.pathname, { cacheName: SHELL });
    if (!had) return fetch(e.request);
    if (u.pathname !== '/' && Date.now() < silent) return had;
    const r = await ask(e.request);
    silent = r ? 0 : Date.now() + 10000;
    if (!r) return had;
    // the office refuses this phone: what was kept for it goes. A link with a wrong key has a query, and takes nothing
    if (r.status === 403 && !u.search && r.headers.get('x-office') === '1') await Promise.all([caches.delete(SHELL), caches.delete(COPY)]);
    // only a page that is already kept is refreshed here: whether to keep at all is the person's choice, made in the page
    await keep(u.pathname, r);
    return r;
  })());
});
// a press on a notice brings an open office to the front; it opens no window, which would lack the key
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((all) => all[0] && all[0].focus()));
});
