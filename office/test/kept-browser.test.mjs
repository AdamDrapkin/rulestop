// The office as an app, and opening without a connection. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
// Nothing is kept on the computer's own address, so these go in as a phone does: under the phone's name, through a
// relay standing where Tailscale stands.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import http from 'node:http';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
const NAME = 'mac.tail1.ts.net', PHONE = `http://${NAME}`;
const COPY = /No connection to your computer\. This is a copy, as it was at \d{1,2}:\d\d( [AP]M)?\./;
const NEEDS = /open the office with the address that has the key/;
const at = { port: 0, instead: null };
let browser, relay;
test.after(async () => { await browser?.close(); relay?.closeAllConnections(); relay?.close(); });
async function start() {
  if (browser) return;
  relay = http.createServer((q, r) => {
    if (at.instead && at.instead(q, r) !== false) return;
    const on = http.request({ host: '127.0.0.1', port: at.port, path: q.url, method: q.method, agent: false,
      headers: { ...q.headers, 'x-forwarded-proto': 'https', 'x-forwarded-for': '100.64.0.2' } }, (a) => { r.writeHead(a.statusCode, a.headers); a.pipe(r); });
    on.on('error', () => r.socket.destroy());
    q.pipe(on);
  });
  await new Promise((done) => relay.listen(0, '127.0.0.1', done));
  // a browser that does not start closes the relay: the next test makes another, and one left listening keeps this file open
  browser = await (await import(lib)).default.chromium.launch({ channel: 'chromium', args: [
    `--host-resolver-rules=MAP ${NAME}:80 127.0.0.1:${relay.address().port}`, `--unsafely-treat-insecure-origin-as-secure=${PHONE}`, '--no-proxy-server'] }).catch((e) => { relay.closeAllConnections(); relay.close(); throw e; });
}

async function office(t, p, port = 0) {
  const srv = await serve({ project: p.project, home: p.home, port });
  const stop = () => new Promise((done) => { srv.closeAllConnections(); srv.close(() => done()); });
  t.after(() => stop().catch(() => {}));
  return { port: srv.address().port, stop };
}
async function setup(t, { app = false, keep = true, local = false } = {}) {
  await start();
  const p = makeProject(1); session(p); mainLog(p);
  execFileSync(process.execPath, [fileURLToPath(new URL('../bin/set.mjs', import.meta.url)), p.project, 'phone', NAME], { stdio: 'pipe' });
  const o = await office(t, p), key = keyOf(p.project), origin = local ? `http://127.0.0.1:${o.port}` : PHONE;
  at.port = o.port; at.instead = null;
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  t.after(() => context.close());
  if (app) await context.addInitScript(() => { Object.defineProperty(navigator, 'standalone', { value: true, configurable: true }); });
  const page = await context.newPage(); page.setDefaultTimeout(20000);
  await page.goto(`${origin}/#k=${key}`);
  await page.waitForFunction(() => document.querySelector('#floor svg'));
  if (keep && !app && !local) await page.click('#kept-wipe');
  // the office gone: the relay answers nothing
  const gone = async () => { await o.stop(); };
  return { p, o, origin, key, context, page, gone };
}
const kept = (page) => page.evaluate(async () => { const out = {}; for (const n of await caches.keys()) { const c = await caches.open(n);
  for (const q of await c.keys()) out[new URL(q.url).pathname] = await (await c.match(q)).text(); } return out; });
const ready = async (page) => { for (let i = 0; i < 100; i++) { const k = await kept(page); if (k['/kept-state'] && k['/'] && k['/page.js'] && k['/kept.js']) return k; await page.waitForTimeout(200); } throw new Error('nothing kept: ' + Object.keys(await kept(page))); };
// waitForFunction takes a promise for yes, so what is read from the caches is asked for here
const emptied = async (page) => { for (let i = 0; i < 100; i++) { if (!(await page.evaluate(() => caches.keys())).length) return; await page.waitForTimeout(200); } assert.fail('still kept: ' + Object.keys(await kept(page))); };
const says = (page, re) => page.waitForFunction((s) => new RegExp(s).test(document.body.innerText), re.source);
const text = (page) => page.evaluate(() => document.body.innerText);
const stored = (page) => page.evaluate(() => localStorage.getItem('office-app-key'));
const marked = (code) => (q, r) => (q.url === '/state.json' ? void r.writeHead(code, { 'x-office': '1', 'content-type': 'text/plain' }).end('no') : false);

test('an icon and a name of its own for the home screen; an iPhone is told to draw the strip behind the clock itself', async (t) => {
  const p = makeProject(1), o = await office(t, p), get = (u) => fetch(`http://127.0.0.1:${o.port}${u}`);
  const page = await (await get('/')).text(), csp = (await get('/')).headers.get('content-security-policy');
  assert.match(page, /rel="manifest" href="\/app\.webmanifest"/);
  assert.match(page, /rel="apple-touch-icon" href="\/icon-180\.png"/);
  assert.match(page, /name="apple-mobile-web-app-status-bar-style" content="black-translucent"/);
  assert.doesNotMatch(page, /name="theme-color"/);
  assert.match(csp, /manifest-src 'self'/);
  const m = await (await get('/app.webmanifest')).json();
  assert.equal(m.name, 'Rulestop Office'); assert.equal(m.display, 'standalone'); assert.equal(m.theme_color, undefined);
  assert.equal(m.start_url, undefined, 'a start address would replace the one holding the key');
  for (const i of [{ src: '/icon-180.png' }, ...m.icons]) assert.equal((await get(i.src)).headers.get('content-type'), 'image/png');
});

test('on the computer\'s own address nothing is kept, no button is shown and the worker answers no request', skip, async (t) => {
  const s = await setup(t, { local: true, app: true });
  assert.equal(await s.page.$('#kept-wipe'), null); assert.equal(await s.page.$('#kept-home'), null);
  assert.equal(await stored(s.page), null);
  // the worker is there for notices; what an earlier version kept goes
  await s.page.evaluate(async () => { await (await caches.open('office-shell')).put('/', new Response('<p>old office', { headers: { 'content-type': 'text/html' } }));
    await (await caches.open('office-kept')).put('/kept-state', new Response('{}')); localStorage.setItem('office-app-key', 'ab');
    await navigator.serviceWorker.register('/notice-worker.js'); await navigator.serviceWorker.ready; });
  await s.page.reload(); await s.page.waitForFunction(() => document.querySelector('#floor svg')); await emptied(s.page);
  assert.equal(await stored(s.page), null);
  await s.page.evaluate(async () => { await (await caches.open('office-shell-2')).put('/', new Response('<p>old office', { headers: { 'content-type': 'text/html' } })); });
  await s.gone();
  const other = http.createServer((q, r) => r.writeHead(200, { 'content-type': 'text/html' }).end('<h1>Another program</h1>'));
  await new Promise((done) => other.listen(s.o.port, '127.0.0.1', done));
  t.after(() => { other.closeAllConnections(); other.close(); });
  await s.page.goto(`${s.origin}/`);
  assert.equal(await text(s.page), 'Another program');
});

test('another program answering on the same address is never covered', skip, async (t) => {
  const s = await setup(t); await ready(s.page);
  at.instead = (q, r) => void r.writeHead(q.url === '/' ? 200 : 404, { 'content-type': 'text/html' }).end('<h1>Another program</h1>');
  await says(s.page, /answers, but not as your office/);
  await s.page.reload();
  assert.equal(await text(s.page), 'Another program');
});

test('in a browser tab nothing is kept until "Keep a copy on this phone" is pressed; what an earlier version kept goes', skip, async (t) => {
  const s = await setup(t, { keep: false });
  assert.equal(await s.page.textContent('#kept-wipe'), 'Keep a copy on this phone');
  await s.page.evaluate(async () => { await (await caches.open('office-kept')).put('/kept-state', new Response('{}')); await caches.open('office-shell'); });
  await s.page.reload(); await s.page.waitForFunction(() => document.querySelector('#floor svg')); await s.page.waitForTimeout(2500);
  assert.deepEqual(await kept(s.page), {});
  assert.deepEqual(await s.page.evaluate(() => caches.keys()), []);
  assert.equal(await stored(s.page), null);
  await s.page.click('#kept-wipe'); await ready(s.page);
  assert.equal(await s.page.textContent('#kept-wipe'), 'Wipe the copy kept here');
  assert.equal(await stored(s.page), null, 'a browser tab stores no key');
});

test('what is kept holds no key; the office gone, it opens as a copy with a way to look again; back, it goes on', skip, async (t) => {
  const s = await setup(t);
  const k = await ready(s.page);
  assert.ok(!Object.values(k).join('').includes(s.key), 'the key is in the kept copy');
  assert.ok(Object.values(k).join('').length < 4e6);
  await s.gone();
  await s.page.reload(); await s.page.waitForFunction(() => document.querySelector('#floor svg'));
  await says(s.page, COPY);
  assert.match(await text(s.page), /Stopped updating at/);
  await s.page.waitForTimeout(4000);
  assert.match(await text(s.page), COPY, 'a later look still says it is a copy');
  assert.equal(await s.page.getAttribute('#kept-line a', 'href'), '/?now');
  assert.ok((await s.page.locator('#kept-line').boundingBox()).y < 200, 'the line is at the top');
  await s.page.evaluate(() => { window.__same = 1; });
  at.port = (await office(t, s.p)).port;
  await s.page.waitForFunction(() => document.querySelector('#kept-line').hidden);
  assert.equal(await s.page.evaluate(() => window.__same), 1, 'the page was loaded again');
});

const silent = {
  hang: () => {},
  cut: (q, r) => { r.writeHead(200, { 'x-office': '1', 'content-type': 'text/html', 'content-length': '100000' }); r.write('<!doctype html><p>half'); setTimeout(() => r.destroy(), 20); },
  'network sign-in': (q, r) => void r.writeHead(511, { 'content-type': 'text/html' }).end('<h1>Sign in to this network</h1>'),
  'nothing behind the relay': (q, r) => void r.writeHead(502).end(),
};
for (const [kind, answer] of Object.entries(silent)) test(`opens as a copy when in the office's place there is: ${kind}`, skip, async (t) => {
  const s = await setup(t); await ready(s.page); await s.gone();
  at.instead = answer;
  await s.page.reload(); await says(s.page, COPY);
  assert.doesNotMatch(Object.values(await ready(s.page)).join(''), /Sign in to this network|<p>half/);
  // "look again" goes past the copy
  if (kind !== 'network sign-in') return;
  await s.page.click('#kept-line a');
  assert.equal(await text(s.page), 'Sign in to this network');
});

test('without the key the copy does not open: the page asks for the address with the key and shows nobody', skip, async (t) => {
  const s = await setup(t); await ready(s.page); await s.gone();
  for (const hash of ['', '#k=' + 'ab'.repeat(16)]) {
    const page = await s.context.newPage(); page.setDefaultTimeout(20000);
    await page.goto(`${s.origin}/${hash}`); await says(page, NEEDS);
    assert.equal(await page.$('#floor svg'), null); assert.doesNotMatch(await text(page), /This is a copy/);
    await page.close();
  }
  const page = await s.context.newPage();
  await page.goto(`${s.origin}/#k=${s.key}`); await says(page, COPY);
});

test('a key taken back wipes the copy', skip, async (t) => {
  const s = await setup(t); await ready(s.page); await s.gone();
  fs.rmSync(`${s.p.project}/.office/key`);
  at.port = (await office(t, s.p)).port;
  await says(s.page, /Open the office with the address shown/);
  await emptied(s.page);
});

test('reading withdrawn wipes the copy, and an office that answers is not called "No connection"', skip, async (t) => {
  const s = await setup(t, { app: true }); await ready(s.page);
  at.instead = marked(409);
  await emptied(s.page);
  assert.doesNotMatch(await text(s.page), /No connection/);
  assert.equal(await stored(s.page), null);
});

for (const code of [500, 400]) test(`an office that answers ${code} is called "not right", not "No connection"`, skip, async (t) => {
  const s = await setup(t); await ready(s.page);
  at.instead = marked(code);
  await says(s.page, /Your computer answers, but not right/);
  assert.doesNotMatch(await text(s.page), /No connection/);
  assert.ok((await kept(s.page))['/kept-state']);
});

test('a link with a wrong key wipes nothing', skip, async (t) => {
  const s = await setup(t, { app: true }); await ready(s.page);
  const link = await s.context.newPage();
  await link.goto(`${s.origin}/?k=${'ab'.repeat(16)}`);
  assert.match(await text(link), /not the one for this office/);
  await link.goto(`${s.origin}/#k=${'cd'.repeat(16)}`);
  await says(link, /Open the office with the address shown/);
  await link.waitForTimeout(1500);
  assert.ok((await kept(s.page))['/kept-state']);
  assert.equal(await stored(s.page), s.key);
});

test('a copy from another day says the day', skip, async (t) => {
  const s = await setup(t); await ready(s.page); await s.gone();
  await s.page.evaluate(async () => { const c = await caches.open('office-kept-2'), r = await c.match('/kept-state'), h = new Headers(r.headers);
    h.set('x-kept-at', String(Date.UTC(2026, 0, 3, 12))); await c.put('/kept-state', new Response(await r.text(), { headers: h })); });
  await s.page.reload(); await says(s.page, /as it was at \d{1,2}:\d\d( [AP]M)? on 3 January\./);
});

test('one press wipes everything, the copies and the stored key, and it stays wiped', skip, async (t) => {
  const s = await setup(t, { app: true }); await ready(s.page);
  assert.equal(await stored(s.page), s.key);
  await s.page.click('#kept-wipe');
  await s.page.waitForTimeout(2500);
  assert.deepEqual(await kept(s.page), {}); assert.equal(await stored(s.page), null);
  await s.page.reload(); await s.page.waitForTimeout(2500);
  assert.deepEqual(await kept(s.page), {}); assert.equal(await stored(s.page), null);
});

// Android gives a browser tab and the home screen app one storage
test('a tab beside the app says "Wipe" while the app\'s copy is there, and one press wipes it for both', skip, async (t) => {
  const s = await setup(t, { app: true }); await ready(s.page);
  const beside = await s.context.newPage(); beside.setDefaultTimeout(20000);
  await beside.addInitScript(() => { Object.defineProperty(navigator, 'standalone', { value: false }); });
  await beside.goto(`${s.origin}/#k=${s.key}`); await beside.waitForFunction(() => document.querySelector('#floor svg'));
  assert.equal(await beside.evaluate(() => navigator.standalone), false, 'the second page is a tab');
  assert.equal(await beside.textContent('#kept-wipe'), 'Wipe the copy kept here');
  await beside.click('#kept-wipe'); await emptied(beside);
  assert.equal(await stored(beside), null);
  assert.equal(await beside.textContent('#kept-wipe'), 'Keep a copy on this phone');
  // the app is still open and still asks: it keeps nothing again
  await s.page.waitForTimeout(4000);
  assert.deepEqual(await kept(s.page), {}); assert.equal(await stored(s.page), null);
  await s.page.reload(); await s.page.waitForTimeout(2500);
  assert.deepEqual(await kept(s.page), {});
});

test('on a home screen the key is still there when the app is opened without it in the address', skip, async (t) => {
  const s = await setup(t, { app: true }); await ready(s.page);
  const again = await s.context.newPage(); await again.goto(`${s.origin}/`);
  await again.waitForFunction(() => document.querySelector('#floor svg'));
});

test('in a phone browser a button puts the key back in the address for the home screen', skip, async (t) => {
  const s = await setup(t);
  await s.page.click('#kept-home');
  assert.equal(await s.page.evaluate(() => location.hash), '#k=' + s.key);
});

// seen on the iPhone simulator, iOS 27.2: held from the first moment, a touch landed the height of the clock strip too low
test('as a home screen app the page is measured anew once it is drawn; a tab is left as it is', skip, async (t) => {
  for (const app of [true, false]) {
    const s = await setup(t, { app, keep: false });
    await s.page.addInitScript(() => { window.__ports = []; new MutationObserver((all) => all.forEach((m) => { if (m.type === 'attributes' && m.target.name === 'viewport') window.__ports.push(m.target.content); }))
      .observe(document, { subtree: true, childList: true, attributes: true, attributeFilter: ['content'] }); });
    await s.page.reload(); await s.page.waitForFunction(() => document.querySelector('#floor svg')); await s.page.waitForTimeout(500);
    const ports = await s.page.evaluate(() => window.__ports), now = await s.page.getAttribute('meta[name=viewport]', 'content');
    assert.match(now, /viewport-fit=cover$/);
    assert.equal(ports.length, app ? 2 : 0, JSON.stringify(ports));
  }
});

// what stands at the top edge, with the clock strip 59 high
const top = async (page) => {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: 59 } });
  await page.waitForTimeout(300);
  return page.evaluate(() => {
    const layer = getComputedStyle(document.documentElement, '::after'), line = getComputedStyle(document.body, '::before');
    return { bar: document.querySelector('#top').getBoundingClientRect().top, line: line.content, opacity: layer.opacity, blur: layer.backdropFilter, position: layer.position,
      edge: layer.top, height: parseFloat(layer.height), through: layer.pointerEvents, above: Number(layer.zIndex) };
  });
};
test('as a home screen app, upright, the top edge is left to the iPhone and the bars stand below the clock; a tab is unchanged', skip, async (t) => {
  const app = await setup(t, { app: true }), a = await top(app.page);
  assert.equal(a.bar, 12 + 59); assert.equal(a.line, 'none');
  await app.page.evaluate(() => { location.hash = '#floor'; }); await app.page.waitForTimeout(800);
  assert.equal(await app.page.isVisible('#kept-wipe'), false, 'the floor has no button under the clock');
  await app.page.evaluate(() => { location.hash = ''; });
  assert.deepEqual([a.position, a.opacity, a.edge, a.through], ['fixed', '0', '0px', 'none']);
  assert.match(a.blur, /blur/); assert.ok(a.height >= 1 && a.above > 1e6);
  await app.page.setViewportSize({ width: 844, height: 390 });
  assert.equal((await top(app.page)).position, 'static', 'sideways has no layer');
  const tab = await setup(t, { keep: false }), b = await top(tab.page);
  assert.equal(b.bar, 12 + 59); assert.notEqual(b.line, 'none'); assert.notEqual(b.position, 'fixed');
});
