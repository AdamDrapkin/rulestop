import { sayYes } from '../src/yes.mjs';
// The camera code of the phone's address. It is read back here by a decoder written for this test, and two parts are held against
// fixed examples of the QR standard (ISO/IEC 18004), written down from memory of it. No real camera has read one.
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path'; import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { matrix, correction, format, draw } from '../src/qr.mjs';
import { keyOf } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { makeProject } from './make.mjs';

test('the standard\'s own examples: the correction bytes of "01234567", and the fifteen format bits of level L', () => {
  const data = [0x10, 0x20, 0x0c, 0x56, 0x61, 0x80, 0xec, 0x11, 0xec, 0x11, 0xec, 0x11, 0xec, 0x11, 0xec, 0x11];
  assert.deepEqual(correction(data, 10), [0xa5, 0x24, 0xd4, 0xc1, 0xed, 0x36, 0xc7, 0x87, 0x2c, 0x55]);
  assert.deepEqual([0, 1, 2, 3, 4, 5, 6, 7].map((m) => format(m).toString(2).padStart(15, '0')),
    ['111011111000100', '111001011110011', '111110110101010', '111100010011101', '110011000101111', '110001100011000', '110110001000001', '110100101110110']);
});

// --- the decoder: from the printed text back to the words
const EXP = [], LOG = [];
for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x = x & 128 ? (x << 1) ^ 0x11d : x << 1; }
const times = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);
function read(text) {
  const rows = [];
  for (const line of text.split('\n').filter((l) => l.includes('\x1b['))) {
    const cells = [...line.replace(/\x1b\[[0-9;]*m/g, '')];
    rows.push(cells.map((c) => c === '▀' || c === '█'), cells.map((c) => c === '▄' || c === '█'));
  }
  const n = rows[0].length - 8, m = rows.slice(4, 4 + n).map((r) => r.slice(4, 4 + n)), v = (n - 17) / 4;
  assert.ok(Number.isInteger(v) && v >= 1 && v <= 6, `size ${n}`);
  rows.forEach((r, y) => r.forEach((d, x) => { if (x < 4 || y < 4 || x >= n + 4 || y >= n + 4) assert.ok(!d, 'the white border is empty'); }));
  const finder = (x0, y0) => { for (let y = 0; y < 7; y++) for (let x = 0; x < 7; x++) assert.equal(m[y0 + y][x0 + x], Math.max(Math.abs(x - 3), Math.abs(y - 3)) !== 2, 'corner mark'); };
  finder(0, 0); finder(n - 7, 0); finder(0, n - 7);
  const at = [...[0, 1, 2, 3, 4, 5, 7, 8].map((y) => [8, y]), ...[7, 5, 4, 3, 2, 1, 0].map((x) => [x, 8])];
  const bits = at.reduce((a, [x, y], i) => a | (m[y][x] << i), 0) ^ 0x5412;
  assert.equal(bits >> 13, 1, 'level L');
  const mask = (bits >> 10) & 7, masks = [(x, y) => (x + y) % 2, (x, y) => y % 2, (x) => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2,
    (x, y) => (x * y) % 2 + (x * y) % 3, (x, y) => ((x * y) % 2 + (x * y) % 3) % 2, (x, y) => ((x + y) % 2 + (x * y) % 3) % 2];
  const taken = (x, y) => (x < 9 && y < 9) || (x >= n - 8 && y < 9) || (x < 9 && y >= n - 8) || x === 6 || y === 6 || (v > 1 && Math.abs(x - (n - 7)) <= 2 && Math.abs(y - (n - 7)) <= 2);
  const got = [];
  for (let right = n - 1, up = true; right > 0; right -= 2, up = !up) {
    if (right === 6) right = 5;
    for (let i = 0; i < n; i++) { const y = up ? n - 1 - i : i; for (const x of [right, right - 1]) if (!taken(x, y)) got.push(m[y][x] ^ (masks[mask](x, y) === 0)); }
  }
  const [total, ec, blocks] = [[26, 7, 1], [44, 10, 1], [70, 15, 1], [100, 20, 1], [134, 26, 1], [172, 18, 2]][v - 1];
  const words = Array.from({ length: total }, (_, i) => got.slice(i * 8, i * 8 + 8).reduce((a, b) => a * 2 + b, 0));
  const data = [];
  for (let b = 0; b < blocks; b++) {
    const block = words.filter((_, i) => i % blocks === b);
    for (let k = 0; k < ec; k++) assert.equal(block.reduce((s, w) => times(s, EXP[k]) ^ w, 0), 0, 'the correction bytes agree');
    data.push(...block.slice(0, block.length - ec));
  }
  const s = data.map((w) => w.toString(2).padStart(8, '0')).join('');
  assert.equal(s.slice(0, 4), '0100', 'bytes');
  const len = parseInt(s.slice(4, 12), 2);
  return Buffer.from(Array.from({ length: len }, (_, i) => parseInt(s.slice(12 + i * 8, 20 + i * 8), 2))).toString('utf8');
}

test('what is printed reads back to the words, at every size', () => {
  for (const len of [1, 17, 18, 32, 53, 78, 106, 134]) {
    const words = 'https://a.ts.net/#k=0123456789abcdef'.repeat(4).slice(0, len);
    assert.equal(read(draw(matrix(words))), words, String(len));
  }
  assert.throws(() => matrix('x'.repeat(135)), /too long/);
});

const bin = fileURLToPath(new URL('../bin/code.mjs', import.meta.url));
const files = (dir) => fs.readdirSync(dir, { recursive: true }).map((f) => [f, fs.statSync(path.join(dir, f)).mtimeMs]).sort();
// the command shows the code only on a real screen; this stands in for one
const shown = (project, rows, cols) => execFileSync(process.execPath, ['--input-type=module', '-e', `process.stdout.isTTY=true;process.stdout.rows=${rows || 'undefined'};process.stdout.columns=${cols || 'undefined'};process.argv=['node','code',${JSON.stringify(project)}];await import(${JSON.stringify(pathToFileURL(bin).href)})`], { encoding: 'utf8' });
test('the command shows the phone\'s address as a code, says it holds the key, and writes nothing', () => {
  const p = makeProject(1), key = keyOf(p.project); change(p.project, { phone: 'my-computer.tail1234.ts.net' }); sayYes(p.project);
  const before = files(p.root), out = shown(p.project);
  assert.equal(read(out), `https://my-computer.tail1234.ts.net/#k=${key}`);
  assert.ok(!out.includes(key), 'the key is not also printed as text');
  for (const words of ['holds the key', 'clear the screen', 'type it or copy it', 'not tried on a real phone']) assert.ok(out.includes(words), words);
  assert.deepEqual(files(p.root), before);
});
test('it says first how tall the window must be, and in a window known to be too short it says so instead', () => {
  const p = makeProject(1); keyOf(p.project); change(p.project, { phone: 'my-computer.tail1234.ts.net' }); sayYes(p.project);
  const out = shown(p.project), need = +out.match(/^The window must be at least (\d+) lines tall/)?.[1];
  assert.ok(need >= out.trimEnd().split('\n').length, `${need} for ${out.trimEnd().split('\n').length} lines`);
  assert.equal(read(shown(p.project, need).replace(/^.*\n/, '')), `https://my-computer.tail1234.ts.net/#k=${keyOf(p.project)}`);
  const short = shown(p.project, 24);
  assert.match(short, new RegExp(`at least ${need} lines.*this one has 24`, 's')); assert.ok(!/[▀▄█]/.test(short), 'no code that cannot be read');
});
test('in a window narrower than the code it says the width and the height it needs, and shows none', () => {
  const p = makeProject(1); keyOf(p.project); change(p.project, { phone: 'my-computer.tail1234.ts.net' }); sayYes(p.project);
  const bare = (s) => s.replace(/\x1b\[[0-9;]*m/g, '');
  const wide = Math.max(...bare(shown(p.project)).split('\n').filter((l) => /[▀▄█]/.test(l)).map((l) => l.length));
  const narrow = shown(p.project, 100, wide - 1);
  assert.match(narrow, new RegExp(`at least ${wide} columns wide.*this one has ${wide - 1}`, 's'));
  assert.match(narrow, /\d+ lines tall/); assert.ok(!/[▀▄█]/.test(narrow), 'no code that cannot be read');
  // wide enough: the colour marks in the text do not count as width
  const fits = shown(p.project, 100, wide);
  assert.match(fits, /^The window must be at least (\d+) lines tall/); assert.equal(read(fits.replace(/^.*\n/, '')), `https://my-computer.tail1234.ts.net/#k=${keyOf(p.project)}`);
  assert.equal(+fits.match(/\d+/)[0], +shown(p.project, 100, 200).match(/\d+/)[0] + bare(shown(p.project)).split('\n').slice(1).filter((l) => !/[▀▄█]/.test(l)).reduce((n, l) => n + Math.max(0, Math.ceil(l.length / wide) - 1), 0));
});
test('no code with no phone name, no key yet, or into a file or a pipe', () => {
  const p = makeProject(1);
  const piped = () => spawnSync(process.execPath, [bin, p.project], { encoding: 'utf8' });
  keyOf(p.project); change(p.project, { phone: 'my-computer.tail1234.ts.net' }); sayYes(p.project);
  const r = piped(); assert.equal(r.status, 1); assert.equal(r.stdout, ''); assert.match(r.stderr, /only on the screen/);
  change(p.project, { phone: '' }); assert.throws(() => shown(p.project), /phone/);
  const q = makeProject(1); change(q.project, { phone: 'my-computer.tail1234.ts.net' });
  assert.throws(() => shown(q.project), /Start the office/); assert.ok(!fs.existsSync(path.join(q.project, '.office/key')));
});
test('the README names the command and what to watch for', () => {
  const t = fs.readFileSync(new URL('../README.md', import.meta.url), 'utf8');
  for (const words of ['node bin/code.mjs <project>', 'holds your key', 'clear the screen', 'type it or copy it', 'not tried on a real phone']) assert.ok(t.includes(words), words);
});
