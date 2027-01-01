// docs/tests-skipped.md, "## Office": one line for each test that can be skipped, held to the sources. Nothing is run.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const at = (p) => fileURLToPath(new URL(p, import.meta.url)), SELF = 'skipped-list.test.mjs';
const BROWSER = 'needs a browser, so it is skipped while OFFICE_PLAYWRIGHT is unset; runs with OFFICE_PLAYWRIGHT naming a Playwright';
const WHY = {
  '!lib': BROWSER,
  '!process.env.OFFICE_PLAYWRIGHT': BROWSER,
  "process.platform === 'win32' || process.getuid() === 0": 'needs a folder that cannot be read, so it is skipped on Windows and as root; runs on Linux and macOS under an ordinary account',
  noWebKit: 'needs Playwright\'s WebKit, Safari\'s engine, so it is skipped where that is not installed (the office then has NOT been checked in Safari); runs with OFFICE_PLAYWRIGHT set on a computer that has it',
  '!lib || !MINE': 'needs a browser and a private network address; runs with OFFICE_PLAYWRIGHT set on a computer that has such an address',
  '!MINE': 'listens on a private network address; runs on a computer that has one',
  'win32 sh': 'runs the status line command in sh, which Windows does not have; runs on Linux and macOS',
  'win32 link': 'making a folder link needs extra rights on Windows; runs on Linux and macOS',
  'win32 mode': 'checks Unix file modes, which Windows does not keep; runs on Linux and macOS',
  rights: 'needs file rights that hold: root passes over them, and Windows has none of this kind; runs on Linux and macOS as anyone but root',
  'win32 pipe': 'makes named pipes or links, which Windows does not allow in the same way; runs on Linux and macOS',
  'Windows keeps no file modes': 'checks Unix file modes, which Windows does not keep; runs on Linux and macOS',
  'Windows asks PowerShell and not ps': 'puts a stand-in for ps on the path, which Windows does not ask; runs on Linux and macOS',
  'no links here': 'skipped only where a link cannot be made; runs on Linux and macOS',
  'this computer cannot lock a folder': 'skipped where a folder cannot be locked against removal (it takes chattr and the right to use it); runs on Linux where that works',
  'no IPv6 here': 'skipped only where this computer has no IPv6 loopback; runs on Linux and macOS with one',
  'openssl is not here to make a certificate': 'skipped only where openssl is not installed to make a test certificate; runs on Linux and macOS',
  'this copy has no history to compare with': 'compares with commit f4b86b3, which this repository\'s history does not hold; runs only in a copy that has that commit',
};
// Why a file skips on Windows. A file not named here that does so fails the list.
const WIN = { 'week.test.mjs': 'win32 sh', 'unread.test.mjs': 'win32 pipe', 'ours.test.mjs': 'win32 link', 'records.test.mjs': 'win32 link', 'many.test.mjs': 'win32 link', 'audit-disk.test.mjs': 'win32 mode', 'test_attack.test.mjs': 'win32 mode', 'attack2-broken.test.mjs': 'win32 pipe', 'pages-commands.test.mjs': 'win32 link', 'attack3-files.test.mjs': 'win32 pipe' };
const CALL = /\btest\(\s*(['"`])((?:\\.|(?!\1).)*)\1\s*,\s*(.*)$/;

// Every skip in one file's text, as { title, cond }, and how many tests the file declares.
function read(file, text) {
  const vars = {}, skips = []; let title = null, total = 0;
  const known = (cond) => {
    cond = cond.trim().replace(/^!(?:where|playwright)\b/, '!lib').replace(/ && '.*'$/, '');
    // `!posix` is the Windows skip under another name, and only where the file says so
    if (cond === '!posix') { assert.match(text, /^const posix = process\.platform !== 'win32';$/m, `${file}: what is posix?`); cond = "process.platform === 'win32'"; }
    // `noModes` is the Windows skip for file modes, and only where the file says so
    if (cond === 'noModes') { assert.match(text, /^const noModes = process\.platform === 'win32';$/m, `${file}: what is noModes?`); cond = "process.platform === 'win32'"; }
    if (cond.includes('lib')) assert.match(text, /\b(lib|where|playwright) = process\.env\.OFFICE_PLAYWRIGHT\b/, `${file}: what is lib?`);
    if (cond === "process.platform === 'win32'") { assert.ok(file in WIN, `${file}: why is it skipped on Windows?`); return WIN[file]; }
    assert.ok(cond in WHY, `${file}: a skip for a reason this list does not know: ${cond}`);
    return cond;
  };
  for (const line of text.split('\n')) {
    if (/^\s*\/\//.test(line)) continue;
    const def = line.match(/\b(\w+) = \{ skip: ([^,}]+)/), either = line.match(/\bskip = (\w+) \? false : /), call = line.match(CALL);
    if (def) vars[def[1]] = known(def[2]);
    // `const skip = <condition>;`, used as `{ skip }`: only the whole line, and only this one condition
    if (/^const skip = process\.platform === 'win32';$/.test(line)) vars.skip = known("process.platform === 'win32'");
    if (either) vars.skip = known('!' + either[1]);
    if (call) {
      title = call[2].replace(/\\(['"`])/g, '$1'); total++;
      const rest = call[3], name = rest.match(/^(\w+)\s*,/)?.[1], opts = rest.match(/^\{[^}]*\}/)?.[0];
      const inline = opts?.match(/\bskip: ([^,}]+)/)?.[1], short = opts && /[{,]\s*skip\s*[,}]/.test(opts);
      if (name in vars) skips.push({ title, cond: vars[name] });
      else if (inline) skips.push({ title, cond: known(inline) });
      else if (short) { assert.ok(vars.skip, `${file}: what is skip?`); skips.push({ title, cond: vars.skip }); }
      else assert.ok(!/^(skip|none)\b/.test(rest), `${file}: what is ${rest.slice(0, 20)}?`);
    } else {
      assert.ok(!/\btest\(\s*(['"`]|$)/.test(line), `${file}: write the test's name and options on one line: ${line.trim()}`);
      // the welcome's own "skip" answer is data, not a skipped test
      if (!def && !/setOwner\(|a: 'you'/.test(line)) assert.ok(!/\bskip\s*:|\{\s*skip\s*[,}]/.test(line), `${file}: a skip that is not on a test's line: ${line.trim()}`);
    }
    assert.ok(!/\b(test|it|describe|suite)\.(skip|todo)\b|\btodo:|\bt\.todo\(/.test(line), `${file}: a skip this list cannot read: ${line.trim()}`);
    for (const m of line.matchAll(/\bt\.skip\(\s*(?:'([^']*)')?/g)) skips.push({ title, cond: known(m[1] ?? line.trim()) });
  }
  return { skips, total };
}

// One line for a whole file when every test in it is skipped for the same reason, else one line per test.
function lines(file, { skips, total }) {
  if (skips.length === total && total > 1 && new Set(skips.map((s) => s.cond)).size === 1 && new Set(skips.map((s) => s.title)).size === total)
    return [`- \`${file}\`, every test (${total} written): ${WHY[skips[0].cond]}.`];
  return skips.map((s) => `- \`${file}\`, "${s.title}": ${WHY[s.cond]}.`);
}

test('docs/tests-skipped.md lists under Office exactly the tests that can be skipped', () => {
  const want = fs.readdirSync(at('.')).filter((f) => f.endsWith('.test.mjs') && f !== SELF).sort()
    .flatMap((f) => lines(f, read(f, fs.readFileSync(at(f), 'utf8'))));
  const doc = at('../../docs/tests-skipped.md'), text = fs.existsSync(doc) ? fs.readFileSync(doc, 'utf8') : '';
  const have = (text.split(/^## Office$/m)[1] ?? '').split(/^## /m)[0].split('\n').filter((l) => l.startsWith('- '));
  assert.deepEqual(want.filter((l) => !have.includes(l)), [], 'skipped in the sources, not listed: add these lines');
  assert.deepEqual(have.filter((l) => !want.includes(l)), [], 'listed, but no such skip in the sources: take these lines out');
  assert.equal(have.length, want.length, 'a line stands twice');
});
