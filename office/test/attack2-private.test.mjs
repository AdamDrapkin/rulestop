// What leaves for the page holds no key, password or home folder path, and ordinary words stay as written. All keys here are made up.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { snapshot } from '../src/model.mjs';
import { workNow } from '../src/work/now.mjs';
import { pastOf } from '../src/past.mjs';
import { spendOf } from '../src/work/spend.mjs';
import * as records from '../src/records.mjs';
import { change } from '../src/store.mjs';
import { makeProject, put, run, mainLog, temp } from './make.mjs';

const SK = 'sk-' + 'FAKEfake0123456789abcdef', GH = 'ghp_' + 'FAKE0123456789fakeFAKE01', PASS = 'Fake-pass-77', OFFICE = 'ab12'.repeat(12);
const SECRETS = [SK, GH, PASS, OFFICE, '/home/madeup', '-home-madeup'];
const clean = (text, what) => { for (const s of SECRETS) assert.ok(!text.includes(s), `${what} shows ${s}: …${text.slice(Math.max(0, text.indexOf(s) - 80), text.indexOf(s) + 40)}…`); };
const views = (p) => {
  const past = pastOf({ project: p.project, home: p.home, wait: true }), spend = spendOf({ project: p.project, home: p.home, wait: true });
  return { state: JSON.stringify(snapshot({ project: p.project, home: p.home, past })), work: JSON.stringify(workNow({ project: p.project, home: p.home, past, spend })) };
};

test('keys, passwords and home paths in notes, tickets and job titles are not sent to the page', () => {
  const p = makeProject(2);
  put(path.join(p.project, 'HANDOVER.md'), `## Not done\n- rotate ${SK} today\n- the database is postgres://admin:${PASS}@db.local/shop\n## Waiting on the person\n- password="${PASS}" still works?\n## Next step\n- read /home/madeup/secrets/notes.txt\n`);
  put(path.join(p.project, 'tickets/01-a.md'), `# Replace the token ${GH}\nStatus: open\nOwner: helper-1\n\n## Goal\nThe office link is http://127.0.0.1:4173/#k=${OFFICE} and API_KEY=${PASS}\n`);
  put(path.join(p.project, 'QUESTIONS.md'), `## Open\n- Is ${'x '.repeat(110)}${SK} right?\n`);
  put(path.join(p.project, 'PROGRESS.md'), `- 2026-01-05 saved DB_PASSWORD=${PASS}\n`);
  run(p, 'helper-1', { title: `try ${SK}` });
  mainLog(p);
  const v = views(p);
  clean(v.state, 'state.json'); clean(v.work, 'work.json');
  assert.ok(v.work.includes('[hidden]'));
});

test('cards of records are sent masked, and an edit never writes the mask into the file', () => {
  const p = makeProject(1);
  put(path.join(p.project, 'list.md'), `- server password: ${PASS}\n`);
  const card = records.addPart(p.project, 'Logins', 'list').id;
  const { entry } = records.addEntry(p.project, card, { text: `token=${SK} for the shop` });
  const fig = records.addPart(p.project, 'Count', 'figure').id;
  records.addEntry(p.project, fig, { text: `12 key ${GH}` });
  records.addPart(p.project, 'Theirs', 'list', 'list.md');
  const gone = records.addEntry(p.project, card, { text: `old ${GH}` }).entry; records.takeOut(p.project, card, gone);
  const sent = () => JSON.stringify([records.list(p.project), records.removed(p.project)]);
  clean(sent(), 'records.json');
  const file = path.join(records.folder(p.project), card + '.json'), held = () => fs.readFileSync(file, 'utf8');
  // the page sends back what it was shown
  const shown = () => records.list(p.project).parts.find((x) => x.id === card).entries[0].text;
  records.changeEntry(p.project, card, entry, { text: shown() });
  assert.ok(held().includes(SK) && !held().includes('[hidden]'), held());
  assert.throws(() => records.changeEntry(p.project, card, entry, { text: shown() + ' and more' }), records.No);
  assert.ok(held().includes(SK) && !held().includes('[hidden]'));
  records.changeEntry(p.project, card, entry, { text: 'no key any more' });
  assert.ok(!held().includes(`token=${SK}`));
});

test('a record of the tool is named without the home folder written into its folder name', () => {
  const p = makeProject(1), home = path.join(temp('h-'), 'home');
  fs.renameSync(p.home, home);
  run({ records: p.records.replace(p.home, home) }, 'helper-1');
  const work = views({ project: p.project, home }).work;
  assert.ok(!/projects\/-(?!…)[\w-]*-proj/.test(work), work.match(/.{60}projects\/-.{60}/)?.[0]);
});

test('a hidden tool’s job titles are not sent', () => {
  const p = makeProject(1);
  run(p, 'helper-1', { title: 'the marigold job' });
  fs.mkdirSync(path.join(p.project, '.office'), { recursive: true });
  change(p.project, { hidden: ['claude'] });
  const v = views(p);
  for (const text of [v.state, v.work]) assert.ok(!/marigold job/i.test(text));
});

test('ordinary lines stay as they are', async () => {
  const { mask } = await import('../src/mask.mjs');
  const lines = ['Fix the door sign', 'Reset password: flow is broken', 'The key is under the mat', 'Token: refresh handling', 'Key: the front door',
    'src/components/PasswordResetForm.tsx', 'tickets/04-order-page.md, line 1', 'office/src/work/index.mjs', 'Merged commit 880b52f9c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6',
    'see 3a527d8', 'sha256 ' + 'a1b2c3d4'.repeat(8), '2026-12-24 09:30', 'Due Jan 5, paid $1,250.00', 'Invoice INV-2026-000123 is €40', 'helper-1 and Cursor',
    'https://example.com/home/alice/page?id=12', 'http://127.0.0.1:4173/welcome#you', 'git@github.com:acme/shop.git', 'Write to sam@example.com', 'task-force-meeting-notes-for-the-spring',
    'monkey: 123456 bananas', 'Keyboard shortcuts: ctrl+1', 'The /home page loads slowly', 'UUID 3f2b8c1e-9d4a-4c7b-8e2f-1a6b5c4d3e2f', 'Primary key = user_id', 'Max tokens: 200,000'];
  const wrong = lines.filter((l) => mask(l) !== l);
  console.log(`wrongly masked: ${wrong.length} of ${lines.length}`);
  assert.deepEqual(wrong, []);
});
