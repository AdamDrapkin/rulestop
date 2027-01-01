// What does this project have? One answer, from its own files, for every place that draws a part for clients, money, an
// auditor, rules or decisions: a project without the thing shows nothing of it. Nothing is guessed from a name (of a file,
// a card or an agent), and no figure is worked out.
import fs from 'node:fs';
import { decisions } from './decisions.mjs';
import { rules } from './rules.mjs';
import { budget } from './budget.mjs';
import { list } from '../records.mjs';
import { findAgents } from '../finder.mjs';
import { findOthers } from '../others.mjs';
import { business } from '../business.mjs';
import { team } from '../team.mjs';
import { suggestRoom } from '../rooms.mjs';
import { rulesLog } from '../reads.mjs';

const CLIENT = /^(?:client|customer)s?$/i, AUDITS = /\baudit/i;

// their lists, shown as cards, whose own first row names a column "client" or "customer"
export const clientLists = (project) => list(project).parts.filter((p) => p.from && !p.wrong && p.entries.length > 0 && String(p.columns || '').split(' · ').some((h) => CLIENT.test(h)));

// `read` is what the caller has already read of rules, decisions and budget; `hidden` the tools the person hid
export function have({ project, home, hidden = [], read = {} }) {
  const c = { project, home };
  // what the project's own agent files, TEAM.md and business.json say the agents do; the home folder's are not the project's
  const agents = [...(hidden.includes('claude') ? [] : findAgents(project, home).agents), ...findOthers(project, home).agents.filter((a) => !hidden.includes(a.tool))].filter((a) => a.from === 'project');
  const does = agents.map((a) => a.description || '').concat(business(project).others.map((o) => o.what));
  return {
    clients: clientLists(project).length > 0,
    // a spending limit written down, or an agent whose file says it keeps the money (it sits in the Money room)
    money: (read.budget || budget(c)).lines.length > 0 || does.some((d) => suggestRoom(d) === 'money'),
    auditor: does.some((d) => AUDITS.test(d)) || [...(team(project)?.values() || [])].some((r) => AUDITS.test(r.works)),
    // a rule in RULES.md, or the log the rules plugin writes here
    rules: (read.rules || rules(c)).lines.length > 0 || fs.existsSync(rulesLog(project)),
    decisions: (read.decisions || decisions(c)).lines.length > 0,
  };
}
