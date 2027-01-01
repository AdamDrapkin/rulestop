// The one list of what this office opens outside its own program. The readers take their places from here, the welcome's
// card and "Show me the files first" are written from it, and a test fails when a file is opened that it does not cover.
import fs from 'node:fs'; import path from 'node:path';
import { TOOLS } from './others.mjs';
import { chosen } from './work/text.mjs';

export const claudeHome = (home) => process.env.CLAUDE_CONFIG_DIR || path.join(home, '.claude');
export const claudeAgents = (root) => path.join(root, '.claude', 'agents');
export const slug = (dir) => dir.replace(/[^a-zA-Z0-9]/g, '-');
export const recordsDir = (project, home) => path.join(claudeHome(home), 'projects', slug(project));
export const sessionsDir = (home) => path.join(claudeHome(home), 'sessions');
export const pluginList = (home) => path.join(claudeHome(home), 'plugins', 'installed_plugins.json');
// lowest first
export const settingsFiles = (project, home) => [path.join(claudeHome(home), 'settings.json'), path.join(project, '.claude', 'settings.json'), path.join(project, '.claude', 'settings.local.json')];
export const codexSessions = (home) => path.join(process.env.CODEX_HOME || path.join(home, '.codex'), 'sessions');
export const sessionRecord = (project) => path.join(project, '.rulestop', 'state', 'session-record.jsonl');
export const rulesLog = (project) => path.join(project, '.rulestop', 'log');

// the person's own notes, kept by them and their agents: the readers in work/ open these and nothing else of the project
const NOTES = /^(?:(?:RULES|NEXT|PROGRESS|WORKLOG|CHANGELOG|HANDOVER|HANDOFF|QUESTIONS)\.md|docs\/log\.md|(?:docs\/)?decision(?:s|-log)\.(?:md|txt)|\.rulestop\/(?:budget|packs)\.json|(?:docs\/)?(?:decisions|adrs?)(?:\/[^/]+\.md)?|handovers(?:\/[^/]+\.md)?|tickets(?:\/[^/]+\.md)?|\.scratch(?:\/[^/]+(?:\/issues(?:\/[^/]+\.md)?)?)?)$/i;
// and the files named in their place in .rulestop/packs.json
const named = (p) => [chosen(p, 'tickets', 'folder'), chosen(p, 'handover', 'handover_file'), chosen(p, 'handover', 'notes_file'), chosen(p, 'door', 'questions_file')].filter(Boolean).map((n) => path.join(p, ...n.split('/')));

const under = (dir, f) => f === dir || f.startsWith(dir + path.sep);
const toolDirs = (project, home) => TOOLS.flatMap((t) => [path.join(project, t.project), path.join(home, t.home)]);

// card: the sentence shown before the yes. covers: which files (and folders, listed by name) that sentence is about.
export const READS = [
  { id: 'agents', card: 'Agent files of Claude Code (.claude/agents), Codex, Cursor, the gemini command, GitHub Copilot and OpenCode, in this project and in your home folder: the name and description at the top of each.',
    covers: (f, p, h) => [claudeAgents(p), claudeAgents(h), ...toolDirs(p, h)].some((d) => under(d, f)) },
  { id: 'plugins', card: 'Claude Code\'s list of installed plugins. Only if it names any: Claude Code\'s settings files (settings.json here and in your home folder, settings.local.json here), which can hold keys. Each is opened whole and only the list of switched-on plugins is used. Then, of each switched-on plugin, its manifest and the top of its agent files.',
    covers: (f, p, h) => settingsFiles(p, h).includes(f) || under(path.join(claudeHome(h), 'plugins'), f) },
  { id: 'records', card: 'Claude Code\'s records of this project. They hold your conversation. I go through them for who is working, when, and how each job ended, and take names, short titles, tool names, times, who a message went to and how many word pieces (tokens) the AI used and a chat holds, which handover note a chat wrote, whether a new chat was handed it, and the web address of a cloud chat.',
    covers: (f, p, h) => under(recordsDir(p, h), f) },
  { id: 'sessions', card: 'Claude Code\'s list of open sessions (the sessions folder in its home folder): every file in it, so also the folder names of your other projects, to find the sessions of this one.',
    covers: (f, p, h) => f === sessionsDir(h) || (under(sessionsDir(h), f) && f.endsWith('.json')) },
  { id: 'codex', card: 'If you use Codex, its records written in the last 30 days: the first line of each, those of other projects too, to find this project\'s. Nothing else of another project\'s record is used. This project\'s are gone through like Claude Code\'s.',
    covers: (f, p, h) => under(codexSessions(h), f) },
  { id: 'rules', card: 'The log in this project\'s .rulestop folder, if there is one: why an action was stopped today, and whether a tool was told to ask you.',
    covers: (f, p) => under(rulesLog(p), f) },
  { id: 'actions', card: 'The record of actions in this project\'s .rulestop folder, if there is one. It holds shortened commands and file paths; I take only the time, the tool, the session, the name of the action and whether it failed.',
    covers: (f, p) => f === sessionRecord(p) },
  { id: 'notes', card: 'The notes you and your agents keep in this project, if they are there: tickets, decisions, rules, progress, next step, handovers and questions for you (.md files), and Rulestop\'s spending limits and settings. I show their lines on your dashboard, as they are written. If the project uses git, I also read the first line of the file STATE on its branches, and show it when it is a team\'s status line.',
    covers: (f, p) => under(p, f) && (NOTES.test(path.relative(p, f).split(path.sep).join('/')) || named(p).some((n) => f === n || (path.dirname(f) === n && f.endsWith('.md')))) },
  { id: 'own', card: 'My own .office folder in this project.',
    covers: (f, p) => under(path.join(p, '.office'), f) },
];
// which of the notes are there, by name; none is opened, so names chosen in packs.json are not known here
function noteFiles(project) {
  const at = (n) => path.join(project, ...n.split('/')), names = (d) => { try { return fs.readdirSync(at(d)).map((n) => `${d}/${n}`); } catch { return []; } };
  const known = ['RULES', 'NEXT', 'PROGRESS', 'WORKLOG', 'CHANGELOG', 'HANDOVER', 'HANDOFF', 'QUESTIONS', 'DECISIONS', 'docs/DECISIONS'].map((n) => n + '.md').concat('docs/log.md', '.rulestop/budget.json', '.rulestop/packs.json').filter((n) => fs.existsSync(at(n)));
  const listed = ['decisions', 'adr', 'adrs', 'docs/decisions', 'docs/adr', 'docs/adrs', 'handovers', 'tickets', ...names('.scratch').map((d) => `${d}/issues`)].flatMap(names);
  return [...known, ...listed.filter((n) => NOTES.test(n) && n.endsWith('.md')).sort()];
}
export const covered = (file, project, home) => READS.find((r) => r.covers(file, project, home))?.id || null;

export const promise = () => `<h2>What I would read</h2><ul class="plain">${READS.map((r) => `<li data-read="${r.id}">${r.card}</li>`).join('')}</ul>`
  + '<h2>What I never do</h2><p>I do not open your code or your environment files. From the records and settings I show and keep no message. I hide whatever looks like a key or password; this is a guess, not a promise. I send nothing over the internet, with two exceptions you would have to switch on yourself: weather in the sky sends your place, rounded to about seven miles, to the US National Weather Service, and alerts on your phone while the page is closed go, encrypted for that phone, through the push service of Apple, Google or Mozilla.</p>'
  + '<h2>What the chat sees</h2><p>Claude Code sees the sentences you type here, and the name and description of the agent you are changing.</p>'
  + '<h2>How to remove it</h2><p>Close the office and delete the .office folder in this project.</p>';

// the rest of "Show me the files first", after the agent files: by name, nothing opened
export function otherFiles(project, home) {
  const out = [], has = (f) => fs.existsSync(f);
  const count = (d, test, depth = 0) => { let l; try { l = fs.readdirSync(d, { withFileTypes: true }); } catch { return 0; }
    return l.reduce((n, e) => n + (e.isDirectory() ? (depth < 3 ? count(path.join(d, e.name), test, depth + 1) : 0) : test(e.name) ? 1 : 0), 0); };
  const many = (n) => `${n} ${n === 1 ? 'file' : 'files'}`;
  if (has(pluginList(home))) {
    out.push(`Installed plugins: ${pluginList(home)}`);
    for (const f of settingsFiles(project, home)) if (has(f)) out.push(`Settings, only if that list names a plugin: ${f}`);
    out.push('Agent files of switched-on plugins: which ones is known only once that list is opened.');
  }
  const rec = recordsDir(project, home);
  if (has(rec)) out.push(`Claude Code's records of this project: everything under ${rec}`);
  const ses = sessionsDir(home);
  if (has(ses)) out.push(`Open sessions: ${many(count(ses, (n) => n.endsWith('.json'), 3))} in ${ses}`);
  const cx = codexSessions(home);
  if (has(cx)) out.push(`Codex's records: ${many(count(cx, (n) => n.startsWith('rollout-') && n.endsWith('.jsonl')))} under ${cx}; of those older than 30 days, nothing is opened.`);
  if (has(sessionRecord(project))) out.push(`Record of actions: ${sessionRecord(project)}`);
  const notes = noteFiles(project);
  if (notes.length) out.push(`Your project's notes: ${notes.slice(0, 20).join(', ')}${notes.length > 20 ? ` and ${notes.length - 20} more` : ''}`);
  if (has(rulesLog(project))) out.push(`Stopped actions: ${rulesLog(project)}`);
  return out;
}
