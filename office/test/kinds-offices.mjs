// Six made-up businesses, from one person to an enormous firm, for the tests and for looking. No real data.
// Each project says what it does in its own README, the way a real one would.
import path from 'node:path';
import { put, session, mainLog, run, temp } from './make.mjs';
import { smallBusiness, locksmith, note } from './companies.mjs';
import { make, wake } from '../examples/company.mjs';
import fs from 'node:fs';
import { slug } from '../src/readers/claude-code.mjs';

function place(name) {
  const root = fs.realpathSync(temp('oo-kinds-')), project = path.join(root, name), home = path.join(root, 'home');
  fs.mkdirSync(project); fs.mkdirSync(home);
  return { root, project, home, records: path.join(home, '.claude/projects', slug(project)) };
}
const agent = (p, name, does) => put(path.join(p.project, `.claude/agents/${name}.md`), `---\nname: ${name}\ndescription: ${does}\n---\n`);
const readme = (p, title, line) => put(path.join(p.project, 'README.md'), `# ${title}\n\n${line}\n`);
const team = (p, list) => { for (const [n, d] of list) agent(p, n, d); };

// 1: one person, no agent files, a ticket or two
export function plumber() {
  const p = place('Rosa Plumbing');
  readme(p, 'Rosa Plumbing', 'I fix pipes and boilers for homes in the old town. Only me and the van.');
  note(p, 'tickets/01-boiler.md', 'Status: open\nOwner: \nLimit: one day\nBlocked by: none\nWaiting for: \n\n## Goal\nQuote the new boiler on Mill Road\n\n## Done looks like\nSent.\n\n## Proof\n', 0.2);
  session(p); mainLog(p);
  return p;
}
// 2: a small shop with two helpers and everything a project can have
export function smallShop() { const p = smallBusiness(); readme(p, 'Fern Street Small Business', 'A made-up small business on Fern Street: plants, pots and orders.'); return p; }
// 3: a law office, seven agents, its own rooms
export function law() {
  const p = place('Harrow and Vale');
  readme(p, 'Harrow and Vale', 'A small law office: leases, wills and contracts.');
  team(p, [['partner-desk', 'Manages the team and coordinates the work of the office'], ['intake', 'Takes client intake and books appointments'], ['researcher', 'Researches case law and statute'], ['drafter', 'Drafts contracts and pleadings'], ['proofreader', 'Reviews and proofreads every document'], ['bursar', 'Sends invoices and keeps the trust account'], ['records', 'Files the finished matters']]);
  put(path.join(p.project, '.office/business.json'), fs.readFileSync(new URL('../examples/law-office.json', import.meta.url), 'utf8'));
  session(p); mainLog(p); run(p, 'drafter', { id: 'd1', title: 'draft the lease' });
  return p;
}
// 4: an online shop with a dozen helpers, no law, no code
export function onlineShop() {
  const p = place('Candle Loft');
  readme(p, 'Candle Loft', 'An online shop that sells candles and posts parcels across the country.');
  team(p, [['orders', 'Checks new orders and packing lists'], ['packer', 'Plans the parcel shipping'], ['stock', 'Keeps the stock list and orders wax'], ['replies', 'Writes replies to customer messages'], ['listings', 'Writes product listings'], ['photos', 'Designs the product photos'], ['ads', 'Plans the adverts'], ['books', 'Keeps the budget and invoices'], ['returns', 'Answers customer complaints and returns'], ['supplier', 'Researches suppliers and prices'], ['site', 'Builds and fixes the shop website'], ['checker', 'Reviews the finished work']]);
  session(p); mainLog(p); run(p, 'orders', { id: 'o1', title: 'check the new orders' }); run(p, 'replies', { id: 'o2', title: 'reply to Avery' });
  return p;
}
// 5: a software firm of sixty
export function software() {
  const root = temp('oo-kinds-'), out = path.join(root, 'firm');
  const p = make({ agents: 60, kind: 'software', seed: 7, out });
  readme(p, p.company.name.replace('Simulated: ', ''), 'A small software firm that builds a web app.');
  wake(p);
  return p;
}
// 6: an enormous firm: four hundred agents in ten departments it names itself
const DEPARTMENTS = [['Sales', 'sales', 'Looks after sales calls'], ['Claims', 'claim', 'Checks insurance claims'], ['Underwriting', 'underwrit', 'Underwrites new policies'], ['Support', 'support', 'Answers customer support messages'], ['Engineering', 'software', 'Builds the software'], ['Finance', 'invoic', 'Keeps invoices and the budget'], ['Legal', 'legal', 'Reads legal contracts'], ['People', 'hiring', 'Plans hiring and leave'], ['Data', 'analy', 'Analyses the data'], ['Audit', 'audit', 'Audits the finished work']];
export function enormous(n = 400) {
  const p = place('Northwind Mutual');
  readme(p, 'Northwind Mutual', 'An insurance company with offices in many towns.');
  for (let i = 0; i < n; i++) { const [dep, , does] = DEPARTMENTS[i % 10]; agent(p, `${dep.toLowerCase()}-${i + 1}`, `${does}, number ${i + 1}`); }
  put(path.join(p.project, '.office/business.json'), JSON.stringify({ name: 'Northwind Mutual', rooms: DEPARTMENTS.map(([name, w]) => ({ name, words: [w] })) }));
  session(p); mainLog(p); for (let i = 0; i < 30; i++) { const [dep] = DEPARTMENTS[i % 10]; run(p, `${dep.toLowerCase()}-${i + 1}`, { id: 'e' + i, title: 'work of today' }); }
  return p;
}
export const SIX = [['1', 'plumber', plumber], ['2', 'small-business', smallShop], ['3', 'law', law], ['4', 'shop', onlineShop], ['5', 'software', software], ['6', 'insurer', enormous]];
