#!/usr/bin/env node
// node bin/demo.mjs [port]   an office of made-up agents that goes through every state in about 30 seconds, then again.
// For trying the office before installing it, and for filming. It reads nothing of yours: the project, the home folder
// and every record are made up in a temporary folder, which is removed when you close it with Ctrl+C.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { serve, computerKey } from '../src/server.mjs';
import { slug } from '../src/readers/claude-code.mjs';
import { note } from '../src/cloudfile.mjs';

delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
const STEP = Number(process.env.OFFICE_DEMO_STEP) || 4000;
const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'office-demo-')));
// one level down: a memory folder is taken only from outside the folder the project lies in (src/yes.mjs)
const project = path.join(root, 'work', 'Made-up studio'), home = path.join(root, 'home');
process.env.RULESTOP_MEMORY = path.join(root, 'rulestop'); // the made-up office leaves nothing in yours
const records = path.join(home, '.claude/projects', slug(project)), jobs = path.join(records, 'demo/subagents');
const put = (file, text) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); };
fs.mkdirSync(project, { recursive: true });

const TEAM = [['planner', 'Plans the roadmap', 'plan the spring release'], ['builder', 'Builds the features', 'build the booking form'], ['reviewer', 'Reviews code and tests it', 'check the sign-up page'],
  ['writer', 'Writes the docs', 'write the help page'], ['designer', 'Designs the screens', 'design the price table'], ['bookkeeper', 'Keeps the budget and invoices', 'check the invoices']];
for (const [name, does] of TEAM) put(path.join(project, '.claude/agents', name + '.md'), `---\nname: ${name}\ndescription: ${does}\n---\n`);

const entry = (type, more) => JSON.stringify({ type, timestamp: new Date().toISOString(), message: { role: type, content: [], ...more } }) + '\n';
const busy = entry.bind(null, 'assistant', { stop_reason: 'tool_use' });
const log = (name) => path.join(jobs, `agent-${name}.jsonl`);
function work(name, title) {
  put(path.join(jobs, `agent-${name}.meta.json`), JSON.stringify({ agentType: name, description: title }));
  put(log(name), busy());
}
const main = (text) => put(path.join(records, 'demo.jsonl'), text);
put(path.join(home, '.claude/sessions/demo.json'), JSON.stringify({ cwd: project, pid: process.pid, status: 'busy', sessionId: 'demo' }));

// one more thing happens at each step, so that by the sixth every sign is up together
const STEPS = [
  () => { for (const [name, , title] of TEAM) work(name, title); main(busy()); },
  () => { const then = new Date(Date.now() - 25 * 60e3); fs.utimesSync(log('writer'), then, then); },
  () => main(entry('assistant', { stop_reason: 'tool_use', content: [{ type: 'tool_use', name: 'AskUserQuestion', input: {} }] })),
  () => fs.appendFileSync(log('builder'), JSON.stringify({ type: 'assistant', isApiErrorMessage: true, message: { role: 'assistant', content: [] } }) + '\n'),
  () => fs.appendFileSync(log('designer'), entry('user', { content: [{ type: 'text', text: '[Request interrupted by user]' }] })),
  () => fs.appendFileSync(log('reviewer'), entry('assistant', { stop_reason: 'end_turn' })),
  () => {},
  () => {},
];
// four cloud sessions, as whoever started them would write them down: two project leads and a builder under each
const CLOUD = [
  { name: 'Pip', role: 'project lead', senior: true, job: 'plan the booking pages', lead: 'your main assistant', room: 'planning' },
  { name: 'Rook', role: 'project lead', job: 'look over the price list', lead: 'Pip', room: 'money' },
  { name: 'Moss', role: 'builder', job: 'build the booking form', lead: 'Pip' },
  { name: 'Fern', role: 'builder', job: 'build the price page', lead: 'Rook' },
];
for (const c of CLOUD) note(project, 'start', c);
let at = 0;
const step = () => STEPS[at++ % STEPS.length]();
step();
const timer = setInterval(() => {
  step();
  if (at % STEPS.length === 1) for (const { name } of CLOUD) note(project, 'news', { name });
  // those still at work go on writing, so that a long demo does not turn them silent
  if (at % STEPS.length > 1) for (const name of ['planner', 'bookkeeper']) fs.appendFileSync(log(name), busy());
}, STEP);

const srv = await serve({ project, home, port: Number(process.argv[2]) || 0 });
function close() { clearInterval(timer); srv.close(); srv.closeAllConnections(); fs.rmSync(root, { recursive: true, force: true }); process.exit(0); }
process.on('SIGINT', close); process.on('SIGTERM', close);
console.log(`A made-up office: http://127.0.0.1:${srv.address().port}/#k=${computerKey(project)}\nNothing of yours is read. Ctrl+C closes it.`);
