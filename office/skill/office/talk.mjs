#!/usr/bin/env node
// The session's side of the welcome page.
//   node talk.mjs wait <project>              prints the next request from the page as one line of JSON, and ends
//   node talk.mjs say <project> <id> < file   posts the answer, read from standard input, never from the command line
import fs from 'node:fs'; import path from 'node:path'; import http from 'node:http';
import { find } from '../../src/running.mjs';
import { talkKey } from '../../src/onboarding.mjs';

const [what, folder = '.', id] = process.argv.slice(2);
const line = (o) => console.log(JSON.stringify(o));
const project = fs.realpathSync(path.resolve(folder));
const [port] = await find(project);
if (!port || !['wait', 'say'].includes(what)) { line({ closed: true }); process.exit(0); }
// http.request, not fetch: fetch gives up after five minutes without a reply
const call = (method, url, body) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, method, agent: false, headers: { 'x-talk-key': talkKey(project) } }, (res) => {
    let t = ''; res.on('data', (d) => { t += d; }); res.on('end', () => ok({ code: res.statusCode, text: t })); res.on('error', no);
  });
  r.on('error', no); r.end(body);
});
if (what === 'say') {
  let text = ''; process.stdin.setEncoding('utf8');
  for await (const d of process.stdin) text += d;
  const r = await call('POST', '/talk/answer', JSON.stringify({ id: Number(id), text: text.trim() }));
  console.log(r.text); process.exit(r.code === 200 ? 0 : 1);
}
// ends by itself at nine minutes, under the ten-minute limit of a command
setTimeout(() => { line({ again: true }); process.exit(0); }, Number(process.env.OFFICE_WAIT_MS) || 540000);
const got = await call('GET', '/talk/wait').then((r) => JSON.parse(r.text), () => ({ closed: true }));
line(got);
process.exit(0);
