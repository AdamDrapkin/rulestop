// What cannot be read is never shown as empty: not as nobody at work, none yet or 0.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { began } from '../src/full.mjs';
import { missed } from '../src/missed.mjs';
import { snapshot } from '../src/model.mjs';
import { note } from '../src/cloudfile.mjs';
import { makeProject, put, run, mainLog } from './make.mjs';

// an EACCES for chosen paths, which also works for root
function deny(t, is) {
  for (const name of ['readdirSync', 'openSync', 'readFileSync']) {
    const real = fs[name];
    t.mock.method(fs, name, (f, ...rest) => {
      if (typeof f === 'string' && is(f)) throw Object.assign(new Error('EACCES: ' + f), { code: 'EACCES' });
      return real(f, ...rest);
    });
  }
}

test('Claude Code records that cannot be listed: not "No agents working"', (t) => {
  const p = makeProject(1); mainLog(p); run(p, 'helper-1');
  deny(t, (f) => f.endsWith('subagents'));
  const s = snapshot(p);
  assert.doesNotMatch(s.said, /No agents working/);
  assert.doesNotMatch(s.slab, /No agent is working right now/);
  assert.doesNotMatch(s.strip, /agent jobs finished yet today/);
});

test('a cloud file that cannot be read is said, and nobody is not claimed', (t) => {
  const p = makeProject(1); mainLog(p);
  note(p.project, 'start', { name: 'Cloud Ann', job: 'mend the door' });
  deny(t, (f) => f.endsWith('cloud.jsonl'));
  const s = snapshot(p);
  assert.match(s.slab, /cloud sessions[^<]*cannot be read/i);
  assert.doesNotMatch(s.said, /No agents working/);
});

test('an agent folder that cannot be read is not "None yet"', (t) => {
  const p = makeProject(1); mainLog(p);
  deny(t, (f) => f.endsWith(path.join('.claude', 'agents')));
  const s = snapshot(p);
  assert.doesNotMatch(s.slab, /No agent files in this project/);
  assert.match(s.slab, /agent files cannot be read/i);
});

test('a rules log that cannot be read is not "none stopped today"', (t) => {
  const p = makeProject(1); mainLog(p);
  const d = new Date(), two = (n) => String(n).padStart(2, '0');
  const log = path.join(p.project, '.rulestop', 'log', `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}.jsonl`);
  put(log, JSON.stringify({ result: 'block', why: 'no', ms: Date.now() }) + '\n');
  assert.match(snapshot(p).strip, /stopped by a rule today/);
  deny(t, (f) => f === log);
  assert.doesNotMatch(snapshot(p).strip, /stopped by a rule today/);
});

test('a tickets folder that cannot be read is not "No tickets yet"', (t) => {
  const p = makeProject(1); mainLog(p);
  fs.mkdirSync(path.join(p.project, 'tickets'));
  deny(t, (f) => f === path.join(p.project, 'tickets'));
  const s = snapshot(p);
  assert.doesNotMatch(s.slab, /No tickets yet/);
  assert.match(s.slab, /tickets cannot be read/i);
});

test('a cloud note cut off half way and closed by a later note: the file is named, with the way out', () => {
  const p = makeProject(1); mainLog(p);
  note(p.project, 'start', { name: 'Nora', job: 'build the form' });
  fs.appendFileSync(path.join(p.project, '.office', 'cloud.jsonl'), '{"event":"ne');
  note(p.project, 'news', { name: 'Nora' });
  const all = JSON.stringify(snapshot(p));
  assert.match(all, /\.office\/cloud\.jsonl is damaged[^<]*Remove the file to start it anew/);
  assert.doesNotMatch(all, /file of cloud sessions cannot be read right now/);
});

test('a process query that hangs keeps its answer for 30 s and counts as missed', (t) => {
  if (process.platform === 'win32') return t.skip('Windows asks PowerShell and not ps');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ps-')), old = process.env.PATH;
  fs.writeFileSync(path.join(dir, 'ps'), '#!/bin/sh\nexec sleep 20\n', { mode: 0o755 });
  process.env.PATH = dir + path.delimiter + old;
  t.after(() => { process.env.PATH = old; fs.rmSync(dir, { recursive: true, force: true }); });
  let n = missed(); began(999999); assert.ok(missed() > n);
  n = missed(); const at = Date.now(); began(999999);
  assert.ok(Date.now() - at < 1000); assert.ok(missed() > n);
});

test('a project with no records: the panel is headed "No records yet"', () => {
  const all = JSON.stringify(snapshot(makeProject(1)));
  assert.match(all, /<h2>No records yet<\/h2>/); assert.doesNotMatch(all, /<h2>Can't tell right now<\/h2>/);
});

test('only a cloud worker runs: the sentence counts it', () => {
  const p = makeProject(1);
  note(p.project, 'start', { name: 'Nora', job: 'build the form' });
  assert.match(snapshot(p).said, /1 agent working\./);
});
