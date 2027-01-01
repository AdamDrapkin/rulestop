#!/usr/bin/env node
// node bin/set.mjs <project> name "My office" | room <agent> <room> | seat all|recent | phone <name>.ts.net|off | private <address>|off | write on|off
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { findAgents } from '../src/finder.mjs';
import { ROOMS } from '../src/rooms.mjs';
import { change, settings, takeBack } from '../src/store.mjs';
import { business } from '../src/business.mjs';
import { phoneName, privateName, phoneOf, privateOf } from '../src/phone.mjs';
import { keyOf } from '../src/server.mjs';
import { agree, disagree, agreed, besideRecord } from '../src/yes.mjs';
const { forgetPrivate, privatePhones, forgetAll } = await import('../src/push.mjs').catch((e) => { if (e.code !== 'ERR_MODULE_NOT_FOUND') throw e; return {}; });
import { waiting } from '../src/running.mjs';
import { switchWrite } from '../src/notes.mjs';
const [project, what, a, given] = process.argv.slice(2);
let b = given;
const stop = (why) => { console.error('Not saved: ' + why); process.exit(1); };
if (!project || !what || !a) stop('use: node bin/set.mjs <project folder> name "My office" | room <agent> <room> | seat all|recent | phone <name>.ts.net|off | private <address>|off | write on|off');
const root = path.resolve(project);
if (!fs.statSync(root, { throwIfNoEntry: false })?.isDirectory()) stop(`There is no folder at ${root}.`);
const biz = business(root);
const theirs = (k) => stop(`.office/business.json sets ${k}, and it wins. Change it there.`);
// without push.mjs there are no alerts, and only a list from before to remove
const forgetList = forgetAll || ((file) => { try { fs.rmSync(file, { force: true }); return true; } catch { return false; } });
// A way in taken back. The door is shut first: in .office, and in the yes kept outside the project, so that either one is
// enough. Then the phones kept for alerts are forgotten. What could not be done is said after, and the exit code is 1
function off(kind) {
  const real = fs.realpathSync(root), is = kind === 'phone' ? phoneOf : privateOf, list = () => besideRecord(real, '.push.json');
  const tried = (work) => { try { work(); return ''; } catch (e) { return e.code || e.message; } };
  // counted before the setting changes, since the running office may take them as soon as it does
  let n = 0; tried(() => { if (kind === 'private') n = privatePhones?.(list()) ?? (privatePhones ? null : 0); });
  const settingsWhy = tried(() => takeBack(root, { [kind]: '' })), noteWhy = tried(() => disagree(real, kind));
  const still = is(root), shut = !still || !agreed(real, kind);
  const left = [];
  if (kind === 'phone') { let gone = false; tried(() => { gone = forgetList(list()); }); if (!gone) left.push('The phones kept for alerts could not be forgotten: the list could not be written. ' + (shut ? 'Press Turn off under Alerts once it can be.' : 'After the next start, press Turn off under Alerts.')); }
  else {
    let now = 0; const why = tried(() => { now = forgetPrivate?.(list()); });
    if (why && privatePhones(list()) !== 0) left.push(`${n || 'The'} phone${n === 1 ? '' : 's'} for alerts could not be forgotten: the list could not be written (${why}). Run this again once it can be.`);
    else if (now === null || n === null) left.push('The list of phones for alerts could not be read, so none was forgotten: run this again, or press Turn off under Alerts.');
    else n = Math.max(n, now || 0);
  }
  const name = kind === 'phone' ? 'the phone' : 'that network';
  if (!shut) stop([`NOT turned off: neither .office/settings.json nor Rulestop's own folder could be written (${settingsWhy}). The office still takes ${name}. Close the office now (Ctrl+C where it runs), make room on the disk or allow writing, and run this again.`, ...left].join('\n'));
  if (settingsWhy) left.unshift(`.office/settings.json could not be written (${settingsWhy}), so it still names it; the yes to it was taken back instead. Run this again once the file can be written.`);
  if (noteWhy) left.push(`The note in Rulestop's own folder could not be changed (${noteWhy}).`);
  const done = kind === 'phone' ? 'To stop Tailscale sharing too: tailscale serve --https=443 off' : left.length ? '' : `Phones forgotten for alerts: ${n}.`;
  if (!left.length) { console.log(`Saved. The office refuses ${name} now. ${done}`); process.exit(0); }
  console.error([`The office refuses ${name} now, but not everything was tidied up.`, ...left, done].filter(Boolean).join('\n'));
  process.exit(1);
}
if ((what === 'phone' || what === 'private') && a === 'off') off(what);
if (what === 'name' && biz.name) theirs('the office name');
if (what === 'room' && biz.agents.has(a)) theirs('the room of ' + a);
if (what === 'name') change(root, { name: a.replace(/[\u0000-\u001f]/g, '').slice(0, 60) });
else if (what === 'seat' && ['all', 'recent'].includes(a)) change(root, { seatAll: a === 'all' });
else if (what === 'room') {
  if (!findAgents(root, os.homedir()).agents.some((x) => x.name === a)) stop('no agent with that name');
  if (biz.rooms) { b = biz.rooms.find((r) => r.name.toLowerCase() === String(b).toLowerCase())?.name || stop('rooms: ' + biz.rooms.map((r) => r.name).join(', ')); }
  else if (!Object.hasOwn(ROOMS, b)) stop('rooms: ' + Object.keys(ROOMS).join(', '));
  change(root, { rooms: { ...settings(root).rooms, [a]: b } });
} else if (what === 'phone') {
  if (!phoneName(a)) stop('give the name Tailscale printed, like my-computer.tail1234.ts.net, or off');
  change(root, { phone: phoneName(a) });
  agree(fs.realpathSync(root), 'phone');
  const later = waiting(fs.realpathSync(root)).phone;
  if (later) console.log(later);
  console.log(`Saved. The address for your phone${later ? ', once it is in use' : ''} (it holds your key, so keep it to yourself):\nhttps://${phoneName(a)}/#k=${keyOf(fs.realpathSync(root))}`);
  process.exit(0);
} else if (what === 'private') {
  if (!privateName(a)) stop('give the address this computer has in your private network, in numbers, like 10.1.2.3 or 192.168.195.4, or off');
  change(root, { private: privateName(a) });
  agree(fs.realpathSync(root), 'private');
  const later = waiting(fs.realpathSync(root)).private;
  console.log(later ? `Saved. ${later} Open the office again after that: it then shows the address for your phone.` : 'Saved. Close the office and open it again: it then shows the address for your phone.');
  const on = Object.entries(os.networkInterfaces()).find(([, all]) => all.some((x) => x.address === privateName(a)))?.[0];
  if (!on) console.log('This computer does not have that address now. Turn the private network on before you open the office.');
  else if (/^(en\d|eth\d|wl|Wi-Fi|Ethernet)/.test(on)) console.log(`Look again: that address is on "${on}", which is usually your ordinary Wi-Fi or cable network. There, anyone who reads the traffic gets your key. Use the address the private network gave this computer.`);
  process.exit(0);
} else if (what === 'write') {
  // writing from the office page to the person's Claude. Turning it on takes a person at a terminal typing yes
  if (a !== 'on' && a !== 'off') stop('write on, or write off');
  const at = fs.realpathSync(root);
  if (a === 'on') {
    if (!process.stdin.isTTY) stop('switching writing on takes a terminal, where you type yes yourself.');
    console.log('With writing on, whoever can open your office, your phone too, can send notes to your Claude and answer its Yes or No questions.');
    const ask = (await import('node:readline/promises')).createInterface({ input: process.stdin, output: process.stdout });
    const said = await ask.question('Type yes to switch it on: ');
    ask.close();
    if (said.trim().toLowerCase() !== 'yes') stop('you did not type yes.');
  }
  try { switchWrite(at, a === 'on'); } catch (e) { stop(e.message); }
  console.log(a === 'on' ? `Saved. To take it back: node bin/set.mjs <project> write off` : 'Saved. The office takes no more notes or answers.');
  process.exit(0);
} else stop('not known');
console.log('Saved.');
