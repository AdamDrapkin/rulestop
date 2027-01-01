import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
// Made-up projects for the tests. No real data.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { slug } from '../src/readers/claude-code.mjs';
// the tests look only at made-up homes, whatever the person running them has set
delete process.env.CODEX_HOME; delete process.env.CLAUDE_CONFIG_DIR;
export const SECRET = 'MARIGOLD-SECRET-93';
export function put(file, text) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); }
export const DOES = ['Reviews code and tests it', 'Writes the docs', 'Builds the features', 'Plans the roadmap', 'Researches the market', 'Designs the screens', 'Keeps the budget and invoices', 'Audits security', 'Coordinates the team'];
// every folder a test makes comes from here, and goes when its process ends, also after a failed test. Only the exact
// paths handed back by this process are removed, never anything found by its name.
const made = [];
process.on('exit', () => { for (const dir of made) try { fs.rmSync(dir, { recursive: true, force: true, maxRetries: 3 }); } catch {} });
export function temp(prefix) { const dir = fs.mkdtempSync(path.join(os.tmpdir(), prefix)); made.push(dir); return dir; }
// nothing of the running person's own Rulestop folder is read or written by a test
process.env.RULESTOP_MEMORY = temp('oo-memory-');
export function makeProject(n = 1, does = (i) => DOES[(i - 1) % 2]) {
  const root = fs.realpathSync(temp('oo-'));
  const project = path.join(root, 'proj'), home = path.join(root, 'home');
  fs.mkdirSync(project); fs.mkdirSync(home);
  for (let i = 1; i <= n; i++) put(path.join(project, '.claude/agents', `helper-${i}.md`),
    `---\nname: helper-${i}\ndescription: ${does(i)}\ntools: Read\n---\nYou are helper ${i}. ${SECRET}\n`);
  const records = path.join(home, '.claude/projects', slug(project));
  return { root, project, home, records };
}
const line = (type, stop) => JSON.stringify({ type, timestamp: new Date().toISOString(), message: { role: type, stop_reason: stop ?? null, content: [{ type: 'text', text: SECRET }] } }) + '\n';
export function run(p, agent, { id = agent, sess = 'sess1', finished, title = 'checking the sign-up page', ageSec = 0, last = ['assistant', 'tool_use'] } = {}) {
  const base = path.join(p.records, sess, 'subagents', `agent-${id}`);
  put(base + '.meta.json', JSON.stringify({ agentType: agent, description: title, ...(finished ? { finished: true } : {}), toolUseId: 'x' }));
  put(base + '.jsonl', line(...last));
  const t = new Date(Date.now() - ageSec * 1000); fs.utimesSync(base + '.jsonl', t, t);
}
export function mainLog(p, { ageSec = 0, last = ['assistant', 'end_turn'] } = {}) {
  const f = path.join(p.records, 'sess1.jsonl'); put(f, line(...last) + JSON.stringify({ type: 'last-prompt', lastPrompt: SECRET }) + '\n');
  const t = new Date(Date.now() - ageSec * 1000); fs.utimesSync(f, t, t);
}
export function session(p, { id = 'sess1', status = 'busy', pid = process.pid } = {}) {
  put(path.join(p.home, '.claude/sessions', id + '.json'), JSON.stringify({ cwd: p.project, pid, status, sessionId: id }));
}
export function asked(p, tool = 'AskUserQuestion', id = 'sess1') {
  put(path.join(p.records, id + '.jsonl'), JSON.stringify({ type: 'assistant', message: { role: 'assistant', stop_reason: 'tool_use', content: [{ type: 'tool_use', name: tool, input: { question: SECRET } }] } }) + '\n');
}
// a finished job whose record holds one pause of the given length, days ago
export function past(p, agent, i, { pauseMin = 1, daysAgo = 2, end = true } = {}) {
  const base = path.join(p.records, 'old', 'subagents', `agent-${agent}-${i}`), t = Date.now() - daysAgo * 864e5;
  const row = (ms, stop) => JSON.stringify({ type: 'assistant', timestamp: new Date(ms).toISOString(), message: { stop_reason: stop, content: [] } });
  put(base + '.meta.json', JSON.stringify({ agentType: agent, description: 'an old job', ...(end ? { finished: true } : {}) }));
  put(base + '.jsonl', row(t, 'tool_use') + '\n' + row(t + pauseMin * 60e3, end ? 'end_turn' : 'tool_use') + '\n');
  const then = new Date(t + pauseMin * 60e3); fs.utimesSync(base + '.jsonl', then, then);
}
// how a job ends: by an error, by the person, or finished
const add = (p, id, entry) => fs.appendFileSync(path.join(p.records, 'sess1/subagents', `agent-${id}.jsonl`), JSON.stringify(entry) + '\n');
export const fail = (p, id) => add(p, id, { type: 'assistant', isApiErrorMessage: true, message: { role: 'assistant', content: [] } });
export const halt = (p, id) => add(p, id, { type: 'user', message: { role: 'user', content: [{ type: 'text', text: '[Request interrupted by user]' }] } });
export const end = (p, id) => add(p, id, { type: 'assistant', message: { role: 'assistant', stop_reason: 'end_turn', content: [] } });

// A check of the person's own that was seen to stop: written into the made-up project, then really run once by the
// plugin's guard on a command it is against. Only the guard writes the record the office reads "held" from.
export function seenToStop(project, name) {
  const word = 'seen-to-stop-' + name, dir = path.join(project, '.rulestop');
  put(path.join(dir, 'enforcement.json'), '{}\n');
  put(path.join(dir, 'checks.json'), JSON.stringify([{ name, match: word, mode: 'block', reason: 'Made up for a test.', fix: 'Nothing to do.' }]) + '\n');
  const guard = fileURLToPath(new URL('../../scripts/guard.py', import.meta.url));
  execFileSync(process.platform === 'win32' ? 'python' : 'python3', ['-BEsS', guard], { cwd: project, env: { ...process.env, CLAUDE_PROJECT_DIR: project }, stdio: ['pipe', 'ignore', 'ignore'],
    input: JSON.stringify({ session_id: 'made-up', cwd: project, hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command: 'echo ' + word } }) });
}
