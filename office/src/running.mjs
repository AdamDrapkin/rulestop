// Finds, opens and closes the office of one project. Nothing is written down about what is running: the address holds the
// key, so it is never saved. A running office is found by asking the ports it may use to prove it knows this project's key.
import fs from 'node:fs'; import path from 'node:path'; import net from 'node:net'; import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { keyOf, computerKey, proofOf } from './server.mjs';
import { officeDir, readPlain } from './store.mjs';
import { record, forgetOld, saidYes, agreed } from './yes.mjs';
import { privateOf, phoneOf } from './phone.mjs';

const FIRST = Number(process.env.OFFICE_PORT) || 4173, PORTS = Array.from({ length: 20 }, (_, i) => FIRST + i);
const BIN = fileURLToPath(new URL('../bin/office.mjs', import.meta.url));
const hasKey = (project) => { try { return /^[0-9a-f]{48}$/.test(readPlain(path.join(project, '.office', 'key'), 1024).toString('utf8').trim()); } catch { return false; } };
const call = (port, url, options = {}) => new Promise((ok) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, agent: false, timeout: 1500, ...options }, (res) => {
    let t = ''; res.on('data', (d) => { t += d; if (t.length > 2000) r.destroy(); }); res.on('end', () => ok({ code: res.statusCode, text: t }));
  });
  r.on('timeout', () => r.destroy()); r.on('error', () => ok(null)); r.on('close', () => ok(null)); r.end();
});
// is it this project's office on that port? The key is not sent to ask. older: an office from before the proof named the port
async function ours(port, project, key, older) {
  const n = randomBytes(16).toString('hex'), got = await call(port, '/who?n=' + n);
  try { return JSON.parse(got.text).proof === proofOf(key, project, n, older ? '' : port); } catch { return false; }
}
// the ports where such an older office answers. Asked only in order to close it: a new office never answers in that form
async function olderOnes(project, key) {
  const yes = await Promise.all(PORTS.map((p) => ours(p, project, key, true)));
  return PORTS.filter((_, i) => yes[i]);
}
export async function find(project) {
  if (!hasKey(project)) return [];
  const key = keyOf(project), yes = await Promise.all(PORTS.map((p) => ours(p, project, key)));
  return PORTS.filter((_, i) => yes[i]);
}
// what to say of the private address: the phone's address when the office listens there (up), or that it does not
export const asideLine = (project, up, port, named = privateOf(project)) => (up
  ? `For your phone, inside your private network (it holds the key to your office, so keep it to yourself): http://${up}:${port}/#k=${keyOf(project)}`
  : `The office is not listening on your private address ${named}, so it is open on this computer only. Check that the network is on and has that address, then close the office and open it again.`);
const SET = fileURLToPath(new URL('../bin/set.mjs', import.meta.url));
// the ways in that .office names and that are not on: by name, what to say of each, so that none is left to fail in silence
export function waiting(project) {
  const said = {};
  for (const [name, what, value] of [['private', 'private address', privateOf(project)], ['phone', 'phone name', phoneOf(project)]]) {
    if (!value || agreed(project, name)) continue;
    said[name] = `Your ${what} ${value} is not in use yet: ` + (saidYes(project)
      ? `it was written into .office and not set by you on this computer. If you want it, type: node "${SET}" "${project}" ${name} ${value}`
      : 'nobody has said yes to this office on this computer. Open the office and say yes on its welcome page; it is used from then on.');
  }
  return said;
}
// the private address the office on that port listens on, as it says itself: asked only after it proved it is this project's
export async function aside(port) { try { return JSON.parse((await call(port, '/who?n=' + '0'.repeat(32))).text).aside || ''; } catch { return ''; } }
export const address = (project, port) => `http://127.0.0.1:${port}/#k=${computerKey(project)}`;
const free = (port) => new Promise((ok) => { const s = net.createServer().once('error', () => ok(false)).listen(port, '127.0.0.1', () => s.close(() => ok(true))); });
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
// what a program that died said of itself: the line that names the error, or else its last
function lastWords(file) {
  let t = ''; try { t = readPlain(file, 1 << 20).toString('utf8'); } catch {}
  const lines = t.split('\n').map((l) => l.trim()).filter((l) => l && !/^Node\.js v/.test(l));
  return (lines.find((l) => /^\w*Error\b/.test(l)) || lines.at(-1) || '').replace(/^The office could not start: /, '').slice(0, 300);
}
// one opening at a time for a project: whoever makes this file goes first, the others wait and then find the office
async function alone(project, work) {
  const lock = path.join(officeDir(project), 'starting.lock');
  for (let i = 0; i < 600; i++) {
    try { fs.writeFileSync(lock, '', { flag: 'wx' }); } catch (e) {
      if (e.code !== 'EEXIST') throw e;
      // left behind by an opening that was cut off; or a pipe or the like, which no opening makes
      try { const s = fs.lstatSync(lock); if (!s.isFile() || Date.now() - s.mtimeMs > 30e3) fs.unlinkSync(lock); } catch {}
      await wait(100); continue;
    }
    try { return await work(); } finally { try { fs.unlinkSync(lock); } catch {} }
  }
  throw new Error('Another opening of this office did not finish. Try again.');
}
export const start = (project) => alone(project, () => open(project));
async function open(project) {
  keyOf(project);
  await retire(project);
  const running = await find(project);
  if (running.length) return { port: running[0], already: true };
  const key = keyOf(project);
  const errors = path.join(officeDir(project), 'starting.txt'), clear = () => { try { fs.unlinkSync(errors); } catch {} };
  for (const port of PORTS) {
    if (!(await free(port))) continue;
    // its own process, so it stays up after the session that started it. What goes wrong is written to a file made anew,
    // not to a pipe, which would break when this program ends
    clear();
    const to = fs.openSync(errors, 'wx', 0o600);
    const child = spawn(process.execPath, [BIN, project, String(port)], { detached: true, stdio: ['ignore', 'ignore', to] });
    fs.closeSync(to);
    child.unref();
    const gone = () => child.exitCode !== null || child.signalCode !== null;
    try {
      for (let i = 0; i < 50 && !gone(); i++) { if (await ours(port, project, key)) return { port, already: false }; await wait(100); }
      if (!gone()) { child.kill(); throw new Error('It was started and did not answer. Try again.'); }
      const said = lastWords(errors);
      if (/^Port \d+ is taken/.test(said)) continue; // another program got there first
      throw new Error(`It stopped as it was opening. It said: ${said || 'nothing, and ended with ' + (child.exitCode ?? child.signalCode)}`);
    } finally { clear(); }
  }
  throw new Error(`No port from ${PORTS[0]} to ${PORTS.at(-1)} is free.`);
}
// an office still running with a key this computer no longer takes is closed, so that there is one office and it is ours
async function retire(project) {
  if (!record(project).old?.key) return 0;
  computerKey(project); // sets the old second key aside too
  const old = record(project).old, ports = await olderOnes(project, old.key);
  for (const port of ports) if ((await close(port, old['computer-key'] || old.key))?.code === 403) await close(port, old.key);
  forgetOld(project);
  return ports.length;
}
const close = (port, k) => call(port, '/stop', { method: 'POST', headers: { origin: `http://127.0.0.1:${port}`, 'content-type': 'application/json', 'x-office-key': k } });
export async function stop(project) {
  if (hasKey(project)) keyOf(project); // a key not made here is set aside first
  const before = await retire(project);
  const ports = [...await find(project), ...hasKey(project) ? await olderOnes(project, keyOf(project)) : []];
  // an office still running from before the second key knows only the first
  for (const port of ports) if ((await close(port, computerKey(project)))?.code === 403) await close(port, keyOf(project));
  return before + ports.length;
}
// OFFICE_OPENER names a program to hand the address to, in place of the browser
export function openInBrowser(url) {
  const [bin, args] = process.env.OFFICE_OPENER ? [process.env.OFFICE_OPENER, [url]]
    : process.platform === 'darwin' ? ['open', [url]] : process.platform === 'win32' ? ['cmd', ['/c', 'start', '', url]] : ['xdg-open', [url]];
  // some programs that cannot be started are refused at once and not by an event: the office is open either way
  return new Promise((ok) => { try { const c = spawn(bin, args, { stdio: 'ignore' }); c.on('error', () => ok(false)); c.on('close', (code) => ok(code === 0)); } catch { ok(false); } });
}
