#!/usr/bin/env node
// Uses the office the way a demanding owner does:  OFFICE_PLAYWRIGHT=<path> node use/owner.mjs [picture folder]
// Runs every use/part-*.mjs, several side by side and ends with 1 if one of them found something wrong.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const here = fileURLToPath(new URL('.', import.meta.url)), out = path.resolve(process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), 'owner-walk-')));
fs.mkdirSync(out, { recursive: true });
const run = (name) => new Promise((ok) => {
  const at = Date.now(), child = spawn(process.execPath, [path.join(here, name)], { env: { ...process.env, OWNER_OUT: out } });
  let text = '';
  child.stdout.on('data', (d) => { text += d; }); child.stderr.on('data', (d) => { text += d; });
  const cut = setTimeout(() => { text += 'WRONG: this part did not end in 110 seconds\n'; child.kill(); }, 110e3);
  child.on('close', (code) => { clearTimeout(cut); ok({ name, code, text, secs: Math.round((Date.now() - at) / 1000) }); });
});
// no more at once than leaves each a core: on a crowded machine frames come late and the walk sees faults that are not there
const parts = fs.readdirSync(here).filter((f) => /^part-.*\.mjs$/.test(f)).sort(), done = [];
let next = 0;
await Promise.all(Array.from({ length: Math.max(1, Math.min(parts.length, os.availableParallelism() - 1)) }, async () => { while (next < parts.length) { const i = next++; done[i] = await run(parts[i]); } }));
for (const d of done) console.log(`== ${d.name} (${d.secs} s, ${d.code === 0 ? 'nothing wrong' : 'wrong'})\n${d.text.trim()}`);
console.log(`Pictures: ${out}`);
process.exit(done.every((d) => d.code === 0) ? 0 : 1);
