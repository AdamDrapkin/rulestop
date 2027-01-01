#!/usr/bin/env node
// node examples/company-measure.mjs [sizes, such as 1,10,25,60,120] [kind]
// Opens the office on simulated companies and measures it: the time to make the page's data, its size, and who is left
// out. Each size is a program of its own, one after another, so that nothing is warm from the one before. Every company is
// made in a temporary folder and removed. The office has no search, so what is timed is only the least one would cost:
// looking for a name through all the text the page and the dashboard are sent.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { serve, computerKey } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { make, wake } from './company.mjs';

const TIMES = 15, r1 = (n) => Math.round(n * 10) / 10, kb = (n) => Math.round(n / 1024);
const middle = (l) => [...l].sort((a, b) => a - b)[l.length >> 1], most = (l) => Math.max(...l);
async function one(agents, kind) {
  delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'office-measure-')));
  try {
    let at = performance.now();
    const p = make({ agents, kind, seed: 1, out: path.join(root, 'company') }), out = { agents, made: r1(performance.now() - at) }; wake(p);
    const srv = await serve({ project: p.project, home: p.home, port: 0 }), headers = { 'x-office-key': computerKey(p.project) };
    const ask = async (what) => { const t = performance.now(), r = await fetch(`http://127.0.0.1:${srv.address().port}${what}`, { headers }), text = await r.text(); if (!r.ok) throw new Error(`${what}: ${r.status}`); return { ms: performance.now() - t, text }; };
    const many = async (what) => { const l = []; for (let i = 0; i < TIMES; i++) l.push((await ask(what)).ms); return { middle: r1(middle(l)), most: r1(most(l)) }; };
    const c = p.company, silent = c.jobs.find((j) => j.end === 'silent')?.agent, working = new Set(c.jobs.filter((j) => j.end === 'working').map((j) => j.agent));
    out.first = r1((await ask('/state.json')).ms); out.firstWork = r1((await ask('/work.json')).ms);
    // past jobs are read between the first answers; what is measured next is the office when that is over
    for (let i = 0; i < 200 && JSON.parse((await ask('/work.json')).text).reading; i++) await new Promise((r) => setTimeout(r, 10));
    const seen = async () => {
      const page = (await ask('/state.json')).text, s = JSON.parse(page), rooms = new Set(s.facts.people.map((x) => x.room)), at_ = new Set(s.facts.people.map((x) => x.key.split('#')[0]));
      return { page: await many('/state.json'), kb: kb(page.length), floorKb: kb(JSON.stringify(s.floor).length), cardsKb: kb(JSON.stringify([s.cards, s.desks]).length), seated: s.facts.seated, listed: s.facts.listed.length, rooms: rooms.size, workingShown: [...working].filter((n) => at_.has(n)).length, working: working.size, silentShown: silent ? s.lists.stuck.some((x) => x.who.startsWith(silent)) : null, missing: ['lead', 'head', 'desk', 'money', 'auditor'].filter((r) => c.team.some((a) => a.role === r) && !c.team.some((a) => a.role === r && at_.has(a.name))) };
    };
    out.asItComes = await seen();
    const work = (await ask('/work.json')).text, W = JSON.parse(work);
    out.work = { ...await many('/work.json'), kb: kb(work.length), tickets: W.tickets, cut: ['needs', 'planned', 'doing', 'stuck', 'finished', 'helpers', 'progress'].filter((k) => W[k].total > W[k].lines.length) };
    const all = (await ask('/state.json')).text + work, name = c.team.at(-1).name, scans = [];
    for (let i = 0; i < 50; i++) { at = performance.now(); let n = 0; for (let k = all.indexOf(name); k >= 0; k = all.indexOf(name, k + 1)) n++; scans.push(performance.now() - at); }
    out.scan = Math.round(middle(scans) * 1000) / 1000;
    change(p.project, { seatAll: true }); out.everyone = await seen();
    srv.close(); srv.closeAllConnections();
    return out;
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
}
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [sizes = '1,10,25,60,120', kind = 'plumber', flag] = process.argv.slice(2);
  if (flag === 'one') console.log(JSON.stringify(await one(Number(sizes), kind)));
  else for (const n of sizes.split(',')) {
    const r = spawnSync(process.execPath, [fileURLToPath(import.meta.url), n, kind, 'one'], { encoding: 'utf8' });
    if (r.status) { console.error(r.stderr); process.exit(1); }
    console.log(r.stdout.trim());
  }
}
