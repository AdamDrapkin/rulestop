#!/usr/bin/env node
// node bin/office.mjs <project folder> [port]
import path from 'node:path'; import fs from 'node:fs';
import { serve, computerKey } from '../src/server.mjs';
import { asideLine, waiting } from '../src/running.mjs';
const project = path.resolve(process.argv[2] || '.'), port = Number(process.argv[3] || 4173);
if (!fs.statSync(project, { throwIfNoEntry: false })?.isDirectory()) { console.error(`There is no folder at ${project}. Give the path to your project's folder.`); process.exit(1); }
// who holds the port: an older office, left running after an update, would go on being read as this one.
// It sends no mark of its own, so its page and its step to the welcome page tell it too
async function taken() {
  const held = await fetch(`http://127.0.0.1:${port}/`, { redirect: 'manual', signal: AbortSignal.timeout(2000) }).then(async (r) => r.headers.has('x-office') || r.headers.get('location') === '/welcome' || (await r.text()).includes('src="/page.js"'), () => false);
  return held ? `Port ${port} is taken: an office is already open there, perhaps an older one from before an update. The new one did not start. Close it first (Ctrl+C where it was started), then start this again, or give another port after the folder.`
    : `Port ${port} is taken. Give another one after the folder.`;
}
try {
  const srv = await serve({ project, port, welcome: true, ...(process.env.OFFICE_HOME ? { home: process.env.OFFICE_HOME } : {}) });
  const port_ = srv.address().port;
  console.log(`Your office: http://127.0.0.1:${port_}/#k=${computerKey(project)}`);
  // the phone's address holds the phone's key, never the computer's
  if (srv.aside) console.log(asideLine(fs.realpathSync(project), srv.aside.up ? srv.aside.address : '', port_, srv.aside.address));
  for (const line of Object.values(waiting(fs.realpathSync(project)))) console.log(line);
  console.log('Ctrl+C closes it.');
} catch (e) { console.error(e.code === 'EADDRINUSE' ? await taken() : 'The office could not start: ' + e.message); process.exit(1); }
