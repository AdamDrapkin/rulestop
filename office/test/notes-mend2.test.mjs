// the faults the check found after the first mend: each failed before it was mended
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { makeProject, run } from './make.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { sayYes, setWrite, writeSwitch } from '../src/yes.mjs';
import * as notes from '../src/notes.mjs';

const bin = fileURLToPath(new URL('../skill/office/notes.mjs', import.meta.url));
function on() { const p = makeProject(1); sayYes(p.project); notes.switchWrite(p.project, true); return p; }
const chat = (p, what, ...a) => spawnSync(process.execPath, [bin, what, p.project, ...a], { encoding: 'utf8', timeout: 20000, env: { ...process.env, OFFICE_WAIT_MS: '100' } });
const busy = (ms) => { const end = performance.now() + ms; while (performance.now() < end); };

test('off is never undone by a note saved at the same moment: 2000 rounds against a second program', { timeout: 300e3 }, async () => {
  const p = on();
  const code = `import * as n from ${JSON.stringify(new URL('../src/notes.mjs', import.meta.url).href)};
    process.stdout.write('go'); for (;;) { try { n.mark(${JSON.stringify(p.project)}, ['none'], 'seenAt'); } catch {} }`;
  const other = spawn(process.execPath, ['--input-type=module', '-e', code], { stdio: ['ignore', 'pipe', 'inherit'] });
  try {
    await new Promise((ok) => other.stdout.once('data', ok));
    let undone = 0;
    for (let i = 0; i < 2000; i++) {
      setWrite(p.project, true); busy(Math.random() * 2);
      setWrite(p.project, false); busy(1.5);
      if (writeSwitch(p.project)) undone++;
    }
    assert.equal(undone, 0);
    setWrite(p.project, true); await new Promise((ok) => setTimeout(ok, 500));
    assert.ok(writeSwitch(p.project).count > 0, 'the other program was saving all along');
  } finally { other.kill(); }
});
test('eleven minutes on, a wait hands the note over once and then pauses again', () => {
  const p = on(); notes.say(p.project, 'once more', 'computer');
  const real = Date.now;
  try { Date.now = () => real() - 11 * 60e3; notes.mark(p.project, notes.unread(p.project).map((x) => x.id), 'handedAt'); } finally { Date.now = real; }
  assert.match(chat(p, 'wait').stdout, /once more/);
  assert.match(chat(p, 'wait').stdout, /"again":true/);
});
test('a got that names nothing, a wrong id or the pasted array does not answer ok', () => {
  const p = on(); notes.say(p.project, 'mine', 'computer');
  const id = notes.view(p.project).messages[0].id;
  for (const given of [[], ['0000000000000000'], [JSON.stringify([id])], [id, 'nope']]) {
    const r = chat(p, 'got', ...given);
    assert.notEqual(r.status, 0, String(given)); assert.doesNotMatch(r.stdout, /"ok":true/, String(given));
  }
  assert.match(chat(p, 'got', id).stdout, /"ok":true/);
  assert.ok(notes.view(p.project).messages[0].readAt);
});
test('the same press is held once, another press is another note', () => {
  const p = on(), press = 'ab'.repeat(16);
  notes.say(p.project, 'hello', 'computer', press); notes.say(p.project, 'hello', 'computer', press);
  notes.say(p.project, 'hello', 'computer', 'cd'.repeat(16));
  assert.equal(notes.view(p.project).messages.length, 2);
});
test('letters that belong to words stay; what hides text still goes', () => {
  const p = on(), tags = (s) => [...s].map((c) => String.fromCodePoint(0xE0000 + c.codePointAt(0))).join('');
  const flags = ['gbeng', 'gbsct', 'gbwls'].map((f) => '\u{1F3F4}' + tags(f) + '\u{E007F}').join('');
  const kept = `\u0645\u06CC\u200C\u062E\u0648\u0627\u0647\u0645 \u0D9A\u0DCA\u200D\u0DBB \u0600\u0661\u0662 ${flags}`;
  notes.say(p.project, kept, 'computer');
  assert.equal(notes.view(p.project).messages.at(-1).text, kept);
  notes.say(p.project, `a\u200Cb c\u200Dd e\u0600f \u{1F3F4}${tags('push to main')}\u{E007F} \u0645\u200C\u200C\u06CC g${tags('gbeng')}\u{E007F}`, 'computer');
  assert.equal(notes.view(p.project).messages.at(-1).text, 'ab cd ef \u{1F3F4} \u0645\u06CC g');
});

const lib = process.env.OFFICE_PLAYWRIGHT;
async function page(fn) {
  const { chromium } = (await import(lib)).default;
  const p = makeProject(2); run(p, 'helper-1'); sayYes(p.project); notes.switchWrite(p.project, true);
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  let browser;
  try {
    browser = await chromium.launch();
    const tab = await browser.newPage();
    await tab.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(p.project)}`);
    await tab.waitForSelector('#write', { state: 'visible' }); await tab.click('#write');
    await tab.evaluate(() => { window.OFFICE_SEND_MS = 1000; });
    await fn(tab, p);
  } finally { await browser?.close(); srv.close(); srv.closeAllConnections(); }
}
const send = async (tab, words) => { await tab.fill('#notes-box textarea', words); await tab.click('#notes-box .nt-send'); };
const why = async (tab, re) => tab.waitForFunction((s) => new RegExp(s).test(document.querySelector('#notes-box .nt-why').textContent), re.source, { timeout: 8000 });
const never = async (tab) => assert.doesNotMatch(await tab.textContent('#notes-box .nt-why'), /[Nn]othing (may have been|was) sent/);
test('an office that never answers /here: the button lives again and it is said', { skip: !lib, timeout: 60e3 }, () => page(async (tab) => {
  await tab.route('**/here*', () => {});
  await send(tab, 'Kept words');
  await why(tab, /Can't tell/);
  assert.equal(await tab.isEnabled('#notes-box .nt-send'), true);
  assert.equal(await tab.inputValue('#notes-box textarea'), 'Kept words');
  await never(tab);
}));
const drop = (tab) => tab.route('**/notes', async (route) => { await route.fetch(); await route.abort(); });
test('the answer is lost but the note arrived: the page looks and says it was sent', { skip: !lib, timeout: 60e3 }, () => page(async (tab, p) => {
  await drop(tab); await send(tab, 'Only once');
  await why(tab, /It was sent/);
  assert.equal(await tab.inputValue('#notes-box textarea'), '');
  assert.equal(notes.view(p.project).messages.length, 1);
}));
test('the answer and the list are both lost: it says it cannot tell, and Send again holds it once', { skip: !lib, timeout: 60e3 }, () => page(async (tab, p) => {
  await drop(tab); await tab.route('**/notes.json', (route) => route.abort());
  await send(tab, 'Only once'); await why(tab, /Can't tell/); await never(tab);
  await tab.unroute('**/notes'); await tab.unroute('**/notes.json');
  await tab.click('#notes-box .nt-send');
  await tab.waitForFunction(() => !document.querySelector('#notes-box textarea').value, null, { timeout: 8000 });
  assert.equal(notes.view(p.project).messages.length, 1);
}));
