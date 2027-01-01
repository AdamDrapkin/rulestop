// The page, served to this computer, and to the person's own phone if they turned that on; in both cases to whoever holds the
// address with its key. It listens on this computer only, and on one private address if the person named one (phone.mjs). It sends nothing anywhere, with two exceptions that are off until the
// person turns them on: the weather, which sends their rounded place to the US National Weather Service (sky.mjs), and alerts
// while the page is closed, which go encrypted through the push service of the phone's maker or browser (push.mjs).
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { timingSafeEqual, createHmac, createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { snapshot, MAIN } from './model.mjs';
import { pastOf } from './past.mjs';
import { workNow } from './work/now.mjs';
import { spendOf } from './work/spend.mjs';
import { page } from './page.mjs';
import { officeDir, change, write, leadsOut } from './store.mjs';
import { keptKey, saidYes, agree, agreed } from './yes.mjs';
import { shuffle, undo, ownerAt, ownerLook } from './looks.mjs';
import { ownerFrom } from './towers.mjs';
import { SOURCES } from './sources.mjs';
import { settings } from './store.mjs';
import { welcome as onboard, welcomePage, state as onboarding, talkKey } from './onboarding.mjs';
import { CANT } from './missed.mjs';
import { phoneOf, carried, namesPhone, privateOf, atComputer, phoneName as phoneWord, privateName } from './phone.mjs';
import { skyOf } from './sky.mjs';
// without the file the office starts, only without alerts to a phone
const { closedAlerts } = await import('./push.mjs').catch((e) => { if (e.code !== 'ERR_MODULE_NOT_FOUND') throw e; return {}; });
import * as records from './records.mjs';
import { brandOf, brandAct } from './brand.mjs';
import { suggest, trades } from './suggest.mjs';
import { soundState, soundFile, wanted, TYPES } from './sound.mjs';
import { searchRoute, SEARCH_FILES } from './search/route.mjs';
// letting a device in by a code is a part the office opens without: where it is missing or broken, no such device gets in
const { devicesOf } = await import('./devices.mjs').catch(() => ({ devicesOf: () => ({ door: (req, res, send) => send(404, 'text/plain', 'Not here.'), holder: () => null, view: () => null, act: () => ({ why: 'This part of the office is missing.' }), keys: () => [], proving: () => [] }) }));
import { pages, pageRoute, isPagePath } from './foryou.mjs';
import * as inbox from './notes.mjs';

const FILES = { '/kept.js': ['kept.js', 'text/javascript'], '/app.webmanifest': ['app.webmanifest', 'application/manifest+json'], '/icon-180.png': ['../assets/icon-180.png', 'image/png'], '/icon-192.png': ['../assets/icon-192.png', 'image/png'], '/icon-512.png': ['../assets/icon-512.png', 'image/png'], '/key.js': ['key.js', 'text/javascript'], '/look.css': ['../assets/look.css', 'text/css'], '/archivo-var-latin.woff2': ['../assets/archivo-var-latin.woff2', 'font/woff2'], '/page.js': ['page-script.js', 'text/javascript'], '/planes.js': ['planes.js', 'text/javascript'], '/notice-worker.js': ['notice-worker.js', 'text/javascript'], '/sound.js': ['sound.js', 'text/javascript'], '/light.js': ['light.js', 'text/javascript'], '/sky.js': ['sky.js', 'text/javascript'], '/sky-ask.js': ['sky-ask.js', 'text/javascript'], '/sky-draw.js': ['sky-draw.js', 'text/javascript'], '/sky-moon.js': ['sky-moon.js', 'text/javascript'], '/welcome.js': ['welcome-script.js', 'text/javascript'], '/welcome-sky.js': ['welcome-sky.js', 'text/javascript'], '/records.js': ['records-view.js', 'text/javascript'], '/records.css': ['records.css', 'text/css'], '/brand.js': ['brand.js', 'text/javascript'], '/panel.css': ['panel.css', 'text/css'], '/alerts.js': ['alerts.js', 'text/javascript'], '/alerts.css': ['alerts.css', 'text/css'], '/walk.js': ['walk.js', 'text/javascript'], '/daylight.js': ['daylight.js', 'text/javascript'], '/tour.js': ['tour.js', 'text/javascript'], '/tour.css': ['tour.css', 'text/css'], '/tower-room.mjs': ['tower-room.mjs', 'text/javascript'], '/people.mjs': ['people.mjs', 'text/javascript'], '/towers-client.js': ['towers-client.js', 'text/javascript'], '/tower-inside.mjs': ['tower-inside.mjs', 'text/javascript'], '/tower.mjs': ['tower.mjs', 'text/javascript'], '/owner-figure.mjs': ['owner-figure.mjs', 'text/javascript'], '/towers-ride.js': ['towers-ride.js', 'text/javascript'], '/lifts.mjs': ['lifts.mjs', 'text/javascript'], '/lifts-client.js': ['lifts-client.js', 'text/javascript'], '/foryou.js': ['foryou.js', 'text/javascript'], '/foryou.css': ['foryou.css', 'text/css'] };
Object.assign(FILES, SEARCH_FILES, { '/join.js': ['join.js', 'text/javascript'], '/foryou-out.js': ['foryou-out.js', 'text/javascript'], '/devices.js': ['devices.js', 'text/javascript'], '/devices.css': ['devices.css', 'text/css'], '/notes.js': ['notes-view.js', 'text/javascript'], '/notes.css': ['notes.css', 'text/css'], '/closed-alerts.js': ['closed-alerts.js', 'text/javascript'], '/push-worker.js': ['push-worker.js', 'text/javascript'] });
const TAG = '<script src="/page.js"></script>';
const here = new URL('.', import.meta.url);
// what a person sees in place of a bare line: why, and where to go when somewhere works. Holds nothing of the request.
const refusal = (why, link) => `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Not opened</title><body style="font:18px/1.5 system-ui,sans-serif;max-width:34em;margin:3em auto;padding:0 1em"><h1>Not opened</h1><p>${why}</p>${link ? `<p><a href="${link}">Go to your office</a></p><p>The link works in a tab that has had your office open. In a new tab, use the whole address shown where the office was started, or type /office in Claude Code.</p>` : ''}</body></html>`;
// a key that was not made on this computer is replaced (yes.mjs)
// which office this is: what the page is made of, read once as the server starts. After an update it is another word
const MADE = (() => {
  const h = createHash('sha1'), at = fileURLToPath(new URL('..', import.meta.url));
  for (const d of ['src', 'assets']) for (const f of fs.readdirSync(path.join(at, d), { recursive: true }).sort()) try { h.update(f).update(fs.readFileSync(path.join(at, d, f))); } catch { /* a folder: its name is enough */ }
  return h.digest('hex').slice(0, 12);
})();
export const keyOf = (project, name = 'key') => keptKey(project, name);
// The second key: only in the address this computer opens or prints for itself, never in a phone's address or code. A tunnel
// or a cable brings a phone in under this computer's own name with no mark, so the name alone does not give the computer's rights.
export const computerKey = (project) => keyOf(project, 'computer-key');
const COMPUTER_ONLY = 'Only the computer that runs the office may do that.';
const WHOLE = 'This address does not close the office or change the sky. For that, open the whole address shown where the office was started, or type /office in Claude Code.';
// shows that the answerer holds this project's key without telling it, and names the port that answers, so that another
// program cannot pass the question on and pass for the office. Without a port: the form of an office from before.
export const proofOf = (key, project, n, port) => createHmac('sha256', key).update([project, port, n].filter(Boolean).join('\n')).digest('hex');
// the same for the page, which knows no project path: bound to the host it asked, port and all. Its words cannot pass for proofOf's
export const pageProofOf = (key, host, n) => createHmac('sha256', key).update(['page', host, n].join('\n')).digest('hex');
const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(String(b)); return x.length === y.length && timingSafeEqual(x, y); }; // by bytes
const ownPost = (req, scheme) => req.headers.origin === scheme + '://' + req.headers.host && req.headers['content-type'] === 'application/json';
// a short JSON body, handed on; anything else is refused
function take(req, most, send, then) {
  let body = '';
  req.on('data', (d) => { body += d; if (body.length > most) req.destroy(); });
  // a device may be taken out while its words are still on the way
  req.on('end', () => { if (req.gone?.()) return send(403, 'text/plain', 'This device was taken out of the office.'); try { then(JSON.parse(body)); } catch { send(400, 'text/plain', 'That could not be done.'); } });
}
// welcome: the first opening goes to /welcome, and until the person says yes there nothing about the project is read, and no
// way in that .office turns on (phone, private network, weather) is on. Without welcome the caller answers for the project.
// this computer's two first; the others in the order of their proofs, which says nothing of which are made up
const proofsOf = (ours, more, host, n) => [...ours.map((k) => pageProofOf(k, host, n)), ...more.map((k) => pageProofOf(k, host, n)).sort()];
export function serve({ project, home = os.homedir(), port = 4173, welcome = false, sky: skyWith = {}, clock = Date.now, push: pushWith = {} }) {
  project = fs.realpathSync(project);
  ownerAt(path.join(project, '.office'));
  ownerFrom(ownerLook);
  const key = keyOf(project), own = computerKey(project), past = pastOf({ project, home }), spend = spendOf({ project, home });
  const trusted = () => !welcome || saidYes(project);
  const phoneName = () => (!welcome || agreed(project, 'phone') ? phoneOf(project) : ''), atPrivate = () => (!welcome || agreed(project, 'private') ? privateOf(project) : '');
  const devices = devicesOf({ project, clock, leaves: (id) => {
    // notes busy or unwritable: what it left is still neither handed on nor counted
    try { inbox.drop(project, id); } catch {}
    return push ? push.drop(id) : true;
  } });
  const sky = skyOf({ project, may: () => !welcome || agreed(project, 'weather'), ...skyWith });
  const push = closedAlerts?.({ project, ways: (s = settings(project)) => ({ phone: phoneWord(s.phone), private: privateName(s.private), key: createHash('sha256').update(key).digest('hex').slice(0, 16) }), may: () => trusted() && (!welcome || onboarding(project).read), events: () => look().events, ...pushWith });
  // what the person should know of this office, said under the panels
  const PHONE = 'A phone that has your phone key can read all your records and work, search them and play your own sounds; change records, the office name and logo, which sources are shown, who is seated and how agents look; and answer the welcome page, which can send words to a waiting Claude session; and, once you switched on alerts while the page is closed, add itself for them and take phones off. It cannot close the office or change the sky.';
  const notes = () => [...leadsOut(project).map((name) => `${name} in .office is a link that leads out of this project, so it is not read.`), ...(phoneName() || atPrivate() ? [PHONE + (inbox.writeOn(project) ? ' Writing is on, so it can also send notes to your Claude and answer its Yes or No questions.' : '')] : [])].map((t) => `<p class="meta">${t}</p>`).join('');
  const look = () => { const seen = snapshot({ project, home, past, spend }); return { ...seen, slab: seen.slab + notes() }; };
  const guide = welcome && onboard({ project, home, look: () => snapshot({ project, home, past, everyoneIn: true }), past: () => past.look(settings(project).hidden) });
  const mayRead = () => !welcome || onboarding(project).read;
  // one change can be taken back, the last one
  let lastChange = null;
  const recordsView = () => ({ ...records.list(project), kinds: records.KINDS, trades: trades(), removed: records.removed(project), canUndo: !!lastChange });
  function recordsAct(b) {
    if (b.a === 'add') lastChange = records.addEntry(project, b.part, { text: b.text, date: b.date, state: b.state });
    else if (b.a === 'change') lastChange = records.changeEntry(project, b.part, b.entry, { text: b.text, date: b.date, state: b.state });
    else if (b.a === 'out') lastChange = records.takeOut(project, b.part, b.entry);
    else if (b.a === 'cards') { records.addCards(project, b.cards); lastChange = null; }
    else if (b.a === 'card') lastChange = records.addPart(project, b.name, b.kind);
    else if (b.a === 'drop') lastChange = records.dropPart(project, b.part);
    else if (b.a === 'restore') { records.restorePart(project, b.part); lastChange = null; }
    else if (b.a === 'back') lastChange = records.putBack(project, b.part, b.entry);
    else if (b.a === 'undo' && lastChange) { const was = lastChange; lastChange = null; records.takeBack(was); }
    else throw new records.No(b.a === 'undo' ? 'There is nothing to take back.' : 'That could not be done.');
  }
  // The page's frame and files hold nothing about the project. Everything that does asks for the key in a header.
  // No cookie: a cookie on 127.0.0.1 goes to every port of this computer, so any other local program would get it.
  // via: the private address this came in on, or nothing for this computer's own listener. It is the listener that says so.
  function answer(req, res, send, via) {
    const port_ = srv.address().port;
    // only this computer's own names, or the one phone name: stops another website from reaching the page through a renamed address.
    // Whatever was carried in from another device is judged as the phone, whatever name it claims to have asked for.
    const host = req.headers.host || '', mine = [`127.0.0.1:${port_}`, `localhost:${port_}`].includes(host);
    const away = !via && carried(req), phone = away ? phoneName() : '';
    if (req.headers['tailscale-funnel-request'] !== undefined) return send(403, 'text/plain', 'This office is never opened to the public internet. On the computer that runs the office, turn it off: follow "Turn it off" under "On your phone, only for you" in the README.');
    if (away && !phone) return send(403, 'text/plain', 'Opening this office from another device is not turned on. To turn it on, on the computer that runs the office, follow "On your phone, only for you" in the README.');
    if (via && atPrivate() !== via) return send(403, 'text/plain', 'Opening this office over the private network is turned off. It is turned on at the computer that runs the office.');
    if (via && host !== `${via}:${port_}`) return send(403, 'text/plain', 'This office opens there only at the address the computer that runs it shows.');
    const fromPhone = via ? true : away && host.toLowerCase() === phone && req.headers['x-forwarded-proto'] === 'https';
    // the page's own origin is https behind Tailscale, and plain http on this computer and inside the private network
    const scheme = fromPhone && !via ? 'https' : 'http';
    if (away && !fromPhone && host.toLowerCase() === phone) return send(403, 'text/plain', 'This office opens on a phone only at an address that starts with https. The computer that runs the office shows that address.');
    // says the two names differ and where each is found on the computer; the saved one is never told to the asker
    if (away && !fromPhone) return send(403, 'text/plain', 'The name your phone asked for is not the one saved for this office. On the computer that runs the office, type tailscale serve status in a terminal to see the name to use. The saved name is on the "phone" line of the file .office/settings.json in your project folder. To change it, follow "On your phone, only for you" in the README.');
    if (!via && !away && !mine) return send(403, 'text/plain', 'This office is for this computer only.');
    const url = new URL(req.url, 'http://' + req.headers.host);
    // one address: a page asked for as localhost is sent to 127.0.0.1 before it can be clicked, or its posts come from another site
    if (req.method === 'GET' && ['/', '/welcome'].includes(url.pathname) && req.headers.host === `localhost:${port_}`) return send(302, 'text/plain', '', { location: `http://127.0.0.1:${port_}${url.pathname}${url.search}` });
    // a phone by the way it came in, or by what its browser calls itself
    const onPhone = fromPhone || namesPhone(req);
    if (onPhone && (url.pathname.startsWith('/talk/') || ['/stop', '/who'].includes(url.pathname))) return send(403, 'text/plain', COMPUTER_ONLY);
    // the session's own script, with the second key, which the page never has. A browser names itself, and is refused.
    if (guide && url.pathname.startsWith('/talk/')) {
      if (req.headers.origin || req.headers['sec-fetch-site'] || !same(req.headers['x-talk-key'] || '', talkKey(project))) return send(403, 'text/plain', 'Not from here.');
      if (req.method === 'GET' && url.pathname === '/talk/wait') return guide.wait((o) => send(200, 'application/json', JSON.stringify(o)), (f) => res.on('close', f));
      if (req.method === 'POST' && url.pathname === '/talk/answer') return take(req, 4000, send, (b) => (guide.answer(b.id, String(b.text)) ? send(200, 'text/plain', 'posted') : send(409, 'text/plain', 'Nothing is waiting for that answer.')));
      return send(404, 'text/plain', 'Not here.');
    }
    if (req.method === 'GET') {
      if (url.pathname === '/' && url.searchParams.has('k')) {
        const k = url.searchParams.get('k');
        if (!same(k, key) && !same(k, own)) return send(403, 'text/plain', 'That key is not the one for this office.');
        return send(302, 'text/plain', '', { location: '/#k=' + k });
      }
      // a page an agent made: a browser sends no header for it, so its address carries a ticket made from the key (foryou.mjs)
      if (isPagePath(url.pathname)) return mayRead() ? pageRoute(req, res, send, { project, key: [key, ...devices.keys()], pathname: url.pathname }) : send(409, 'text/plain', 'Nothing has been read yet. Say yes on the welcome page first.');
      if (guide && url.pathname === '/welcome') return send(200, 'text/html', welcomePage.replace('<script', '<script src="/key.js"></script><script'));
      if (guide && url.pathname === '/' && onboarding(project).step !== 'done') return send(302, 'text/plain', '', { location: '/welcome' });
      if (url.pathname === '/') return send(200, 'text/html', wanted(project) ? page.replace(TAG, TAG + '<script src="/sound.js"></script>') : page);
      if (url.pathname === '/who' && /^[0-9a-f]{32}$/.test(url.searchParams.get('n') || '')) return send(200, 'application/json', JSON.stringify({ proof: proofOf(key, project, url.searchParams.get('n'), port_), aside: srv.aside?.up ? srv.aside.address : '' }));
      // a tab holds either key, so there is a proof for each
      // open to a phone too: its open tab has to know who answers before it sends the key
      if (url.pathname === '/here' && /^[0-9a-f]{32}$/.test(url.searchParams.get('n') || '')) return send(200, 'application/json', JSON.stringify({ proofs: proofsOf([key, own], devices.proving(own), host.toLowerCase(), url.searchParams.get('n')) }));
      if (Object.hasOwn(FILES, url.pathname)) {
        let file; try { file = fs.readFileSync(new URL(FILES[url.pathname][0], here)); } catch { return send(404, 'text/plain', 'Not here.'); }
        return send(200, FILES[url.pathname][1], file);
      }
    }
    // a new device asks for a code (devices.mjs): the one thing answered without a key. It holds nothing of the office
    if (url.pathname === '/join' || url.pathname.startsWith('/join/')) {
      // who asks: the address the carrier names last, else the one on the line
      const source = (away && String(req.headers['x-forwarded-for'] || '').split(',').pop().trim()) || req.socket.remoteAddress || '';
      const ours = ownPost(req, scheme) && [undefined, 'same-origin'].includes(req.headers['sec-fetch-site']);
      return devices.door(req, res, send, { pathname: url.pathname, source, ours, open: mayRead(), take });
    }
    const given = req.headers['x-office-key'] || '', computers = same(given, own);
    // a device that was let in by a code has a key of its own, with the rights of the phone's key and no more
    const device = !computers && !same(given, key) ? devices.holder(given) : null;
    const byCode = device?.id; // which device let in by a code this is, for what it leaves behind
    if (byCode) req.gone = () => !devices.holder(given)?.in;
    if (device?.out) return send(403, 'text/plain', 'This device was taken out of the office.', { 'x-office-out': '1', 'clear-site-data': '"cache", "storage"' });
    if (!computers && !same(given, key) && !device) return send(403, 'text/plain', 'Open the office with the address shown where it was started.');
    // what only the computer may do: close the office, and change what it sends out
    const full = computers && !onPhone, notFull = onPhone ? COMPUTER_ONLY : WHOLE;
    // who asks to connect and which devices are in: said and seen at the computer itself, never from another device
    if (url.pathname === '/devices.json' || url.pathname === '/devices') {
      // any other page with a key is told only that this is not the place, and nothing else: no error in its browser
      if (!atComputer(full, via, away) || !devices.view()) return req.method === 'GET' ? send(200, 'application/json', '{"here":false}') : send(403, 'text/plain', COMPUTER_ONLY);
      if (req.method === 'GET' && url.pathname === '/devices.json') return send(200, 'application/json', JSON.stringify(devices.view()));
      if (req.method !== 'POST' || url.pathname !== '/devices' || !ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
      return take(req, 500, send, (b) => { const { why, did } = devices.act(b); if (why) return send(409, 'text/plain', why); send(200, 'application/json', JSON.stringify({ ...devices.view(), did })); });
    }
    if (guide && url.pathname.startsWith('/welcome/')) {
      if (req.headers['sec-fetch-site'] && req.headers['sec-fetch-site'] !== 'same-origin') return send(403, 'text/plain', 'Only the welcome page may do that.');
      if (req.method === 'GET' && url.pathname === '/welcome/state') return send(200, 'application/json', JSON.stringify(guide.view()));
      if (req.method !== 'POST' || url.pathname !== '/welcome/do') return send(404, 'text/plain', 'Not here.');
      if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the welcome page may do that.');
      return take(req, 4000, send, (b) => {
        const before = trusted(), got = guide.act(b);
        if (got === false) return send(400, 'text/plain', 'That could not be done.');
        // the yes turns on what was waiting for it
        if (!before && trusted()) { beside(); sky.tick(); }
        send(200, 'application/json', JSON.stringify({ ...got, view: guide.view() }));
      });
    }
    // the sky reads nothing of the project; the phone is shown it and may change none of it
    if (req.method === 'GET' && url.pathname === '/sky.json') return send(200, 'application/json', JSON.stringify({ ...sky.view(), can: full, ...(full || onPhone ? {} : { how: WHOLE }) }));
    if (req.method === 'POST' && url.pathname === '/sky') {
      if (!full) return send(403, 'text/plain', notFull);
      if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
      return take(req, 500, send, (b) => {
        const had = agreed(project, 'weather');
        if (!sky.act(b)) return send(400, 'text/plain', 'That could not be done.');
        // the person's own press in the office: the weather switch, or a new place for weather already agreed
        if (b.on === 'weather' || (b.yes && had)) { agree(project, 'weather'); sky.tick(); }
        send(200, 'application/json', JSON.stringify({ ...sky.view(), can: true }));
      });
    }
    if (!mayRead() && url.pathname !== '/stop') return send(409, 'text/plain', 'Nothing has been read yet. Say yes on the welcome page first.');
    // notes to the person's Claude and answers to its questions (notes.mjs). Nothing here switches it on, asks a question
    // or approves anything: the page can send words and a Yes or No, and that is all
    if (url.pathname === '/notes.json' && req.method === 'GET') return send(200, 'application/json', JSON.stringify(inbox.view(project)));
    if (url.pathname === '/notes' && req.method === 'POST') {
      if (!ownPost(req, scheme) || (req.headers['sec-fetch-site'] && req.headers['sec-fetch-site'] !== 'same-origin')) return send(403, 'text/plain', 'Only the office page may send that.');
      const device = onPhone ? 'phone' : computers ? 'computer' : '';
      return take(req, 1 << 16, send, (b) => {
        try {
          if (b.a === 'say') inbox.say(project, b.text, device, b.press, byCode);
          else if (b.a === 'answer') inbox.answer(project, b, device, byCode);
          else return send(400, 'text/plain', 'That could not be done.');
          send(200, 'application/json', JSON.stringify(inbox.view(project)));
        } catch (e) { send(e instanceof inbox.No ? e.code : 400, 'text/plain', e instanceof inbox.No ? e.message : 'That could not be done.'); }
      });
    }
    // alerts while the page is closed (push.mjs): the switch is the computer's; a phone adds or takes off a phone
    const closed = () => JSON.stringify({ ...push.view(), can: full, phone: onPhone });
    if (req.method === 'GET' && url.pathname === '/closed-alerts.json' && push) return send(200, 'application/json', closed());
    if (req.method === 'POST' && url.pathname === '/closed-alerts' && push) {
      if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
      return take(req, 2000, send, (b) => {
        if ('on' in b || 'more' in b) { if (!full) return send(403, 'text/plain', notFull); push.set(b); }
        else if (typeof b.take === 'string') push.take(b.take);
        else if (!push.add(b.subscription, via ? 'private' : 'other', byCode)) return send(400, 'text/plain', 'That could not be done.');
        send(200, 'application/json', closed());
      });
    }
    // the person's own name and logo, from and to their project's .office folder
    if (req.method === 'GET' && url.pathname === '/brand.json') return send(200, 'application/json', JSON.stringify(brandOf(project, url.searchParams.get('v') || '')));
    if (req.method === 'POST' && url.pathname === '/brand') {
      if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
      // room for a file of a little over 1 MB, so that one too large is told why
      return take(req, 4 << 20, send, (b) => { const why = brandAct(project, b); if (why) return send(400, 'text/plain', why); send(200, 'application/json', JSON.stringify(brandOf(project))); });
    }
    if (req.method === 'GET' && url.pathname === '/records.json') return send(200, 'application/json', JSON.stringify(recordsView()));
    if (req.method === 'GET' && url.pathname === '/pages.json') return send(200, 'application/json', JSON.stringify({ pages: pages(project, device ? given : key) }));
    if (req.method === 'GET' && url.pathname === '/search.json') return searchRoute(send, { project, home, url });
    // what the project's notes and the tools' records say of the work: read only, for whoever may see the office, also a phone
    if (req.method === 'GET' && url.pathname === '/work.json') return send(200, 'application/json', JSON.stringify(((v, w) => {
      // the office's own look reads more than the lists do (the cloud file, the agent files): where it was not whole, nor are they
      if (v.blind) { w.unread = true; for (const x of Object.values(w)) if (x && x.empty) x.empty = CANT; }
      return { ...w, atWork: v.blind && !v.lists.running.length ? undefined : v.lists.running.length };
    })(look(), workNow({ project, home, past, spend }))));
    if (req.method === 'POST' && url.pathname === '/records') {
      if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
      return take(req, 4000, send, (b) => {
        try { if (b.a === 'suggest') return send(200, 'application/json', JSON.stringify(suggest(b))); recordsAct(b); send(200, 'application/json', JSON.stringify(recordsView())); }
        catch (e) { send(400, 'text/plain', e instanceof records.No ? e.message : 'That could not be done.'); }
      });
    }
    // the person's own sounds: only the two folders, only with the key, and only when there are any
    if (req.method === 'GET' && url.pathname === '/sound.json' && wanted(project)) return send(200, 'application/json', JSON.stringify(soundState({ project, home })));
    const snd = req.method === 'GET' && url.pathname.match(/^\/sound\/(voices|music)\/([^/]+)$/);
    if (snd) {
      const name = decodeURIComponent(snd[2]), got = soundFile(project, snd[1], name);
      return got.file ? send(200, TYPES[path.extname(name).slice(1).toLowerCase()], fs.readFileSync(got.file)) : send(404, 'text/plain', 'Not here.');
    }
    if (req.method === 'GET') return url.pathname === '/state.json' ? send(200, 'application/json', JSON.stringify({ ...look(), made: MADE })) : send(404, 'text/plain', 'Not here.');
    if (req.method !== 'POST' || !['/look', '/seat', '/source', '/stop'].includes(url.pathname)) return send(404, 'text/plain', 'Not here.');
    if (!ownPost(req, scheme)) return send(403, 'text/plain', 'Only the office page may change the office.');
    if (url.pathname === '/stop' && !full) return send(403, 'text/plain', notFull);
    if (url.pathname === '/stop') { res.on('finish', () => { srv.close(); srv.closeAllConnections(); }); return send(200, 'text/plain', 'Closed.'); }
    let body = '';
    req.on('data', (d) => { body += d; if (body.length > 2000) req.destroy(); });
    req.on('end', () => {
      if (req.gone?.()) return send(403, 'text/plain', 'This device was taken out of the office.');
      try {
        const b = JSON.parse(body);
        if (url.pathname === '/seat') change(project, { seatAll: b.all === true });
        else if (url.pathname === '/source') {
          if (!Object.hasOwn(SOURCES, b.source)) return send(400, 'text/plain', 'No source by that name.');
          const hidden = new Set([settings(project).hidden].flat().filter((id) => Object.hasOwn(SOURCES, id)));
          hidden[b.hide === true ? 'add' : 'delete'](b.source);
          change(project, { hidden: [...hidden] });
        } else {
          const people = look().facts.people.map((p) => p.key.split('#')[0]);
          if (typeof b.agent !== 'string' || !(b.agent === MAIN || people.includes(b.agent)) || !['shuffle', 'undo'].includes(b.action)) return send(400, 'text/plain', 'Nobody by that name.');
          (b.action === 'shuffle' ? shuffle : undo)(officeDir(project), b.agent);
        }
        send(200, 'application/json', JSON.stringify(look()));
      } catch { send(400, 'text/plain', 'That could not be done.'); }
    });
  }
  const handle = (via) => (req, res) => {
    const send = (code, type, body, more = {}) => { if (res.headersSent) return;
      // a browser showing the answer as a page asks for html; the page's own calls and the session's script do not
      if (code >= 400 && req.method === 'GET' && /text\/html/.test(req.headers.accept || '')) {
        const own = `127.0.0.1:${srv.address().port}`, away = !via && carried(req);
        // another device cannot use this computer's own address, and a link is given only where it opens: under the phone's name, over https, not Funnel
        const link = via ? (req.headers.host === `${via}:${srv.address().port}` ? '/' : '')
          : !away ? ([own, `localhost:${srv.address().port}`].includes(req.headers.host) ? '/' : `http://${own}/`)
          : String(req.headers.host).toLowerCase() === phoneName() && req.headers['x-forwarded-proto'] === 'https' && req.headers['tailscale-funnel-request'] === undefined ? '/' : '';
        type = 'text/html'; body = refusal(body, link);
      }
      res.writeHead(code, { 'content-type': type + (/^(font|audio|image)/.test(type) ? '' : '; charset=utf-8'), 'x-office': '1', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer',
      // default-src leaves out base-uri and form-action, so both are named. The resource policy keeps another site's page from loading these files.
      'content-security-policy': "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; img-src 'self' data:; manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'", 'cross-origin-resource-policy': 'same-origin', ...more }).end(body); };
    req.on('error', () => {});
    // whatever goes wrong with one request is that request refused, never the program ended
    try { answer(req, res, send, via); } catch { send(400, 'text/plain', 'That could not be done.'); }
  };
  const srv = http.createServer(handle(''));
  // the second listener, only for a named private address. Where that cannot be listened on, the office opens on this computer
  // and srv.aside says so
  let second = null;
  const beside = () => {
    const at = atPrivate();
    if (!at || second) return Promise.resolve();
    second = http.createServer(handle(at));
    return new Promise((ok) => {
      const done = (up) => { srv.aside = { address: at, up }; ok(); };
      second.once('error', () => done(false));
      second.listen(srv.address().port, at, () => done(true));
    });
  };
  srv.on('close', () => { past.stop(); spend.stop(); sky.stop(); push?.stop(); if (second?.listening) { second.close(); second.closeAllConnections(); } });
  // reading starts as the office opens, not when the page first asks
  return new Promise((ok, no) => { srv.once('error', no); srv.listen(port, '127.0.0.1', () => beside().then(() => { sky.start(); try { if (mayRead()) past.look(settings(project).hidden); } catch {} ok(srv); })); });
}
