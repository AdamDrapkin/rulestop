// Draws docs/hero.png, the picture at the top of the README, and docs/hero-narrow.png, the same words set tall
// for a phone's screen. Change a word below and run it again, from the repository's folder. Headless. Playwright is not part of Rulestop:
//   PLAYWRIGHT_FROM=<a folder that has playwright installed> node scripts/hero.mjs [out.png]
// The letters are DejaVu Sans Mono, or Menlo (made from it) on a Mac. The man is docs/hero-man.png.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { crc32 } from 'node:zlib';

// every word on the picture; the tests read this block, so it stays plain JSON
const WORDS = /* words */{
  "tagline": "Checks that can stop what your AI agents do. Free.",
  "rows": [["You say", "\"Never delete my customer list.\""], ["Rulestop", "check written"],
           ["Agent", "rm customers.csv"], ["STOP", "refused before it could run"]],
  "works": "Works in",
  "tools": ["Claude Code", "Codex", "Copilot CLI", "Grok Build", "Antigravity", "OpenCode", "OpenClaw", "Hermes Agent"],
  "packs_label": "Packs",
  "packs": ["Safety", "Honest reports", "Money", "Outreach", "Web pages"],
  "more": "and more",
  "address": "rulestop.dev",
  "note": "Independent. Not endorsed by Anthropic or the other tool makers."
}/* end */;

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.resolve(process.env.PLAYWRIGHT_FROM || '.') + '/');
const { chromium } = require('playwright');
const out = process.argv[2] || path.join(here, '..', 'docs', 'hero.png');
const man = readFileSync(path.join(here, '..', 'docs', 'hero-man.png'));

// runs in the page
async function draw({ words, man, narrow }) {
  const G = 8, GROUND = [15, 16, 17], GREY = [217, 219, 214], RED = [255, 90, 79], DIM = [139, 141, 137];
  const GAP = 20; // between the tools and the packs
  const rgb = (c) => `rgb(${c.join(',')})`;
  const shade = (c, k) => c.map((v, i) => Math.trunc(k >= 1 ? v + (255 - v) * (k - 1) : GROUND[i] + (v - GROUND[i]) * k));
  const cols = narrow ? 2 : 3, rowsOf = (names) => Math.ceil((names.length + 1) / cols);
  const toolRows = rowsOf(words.tools), packRows = rowsOf(words.packs);
  const more = 50 * (packRows - 1);
  const canvas = document.querySelector('canvas');
  canvas.width = narrow ? 992 : 1920;
  canvas.height = narrow ? 1230 + 50 * (toolRows + packRows) + GAP : 980 + 50 * toolRows + GAP + more;
  const c = canvas.getContext('2d');
  const fill = (x, y, w, h, colour) => { c.fillStyle = colour; c.fillRect(x, y, w, h); };
  fill(0, 0, canvas.width, canvas.height, rgb(GROUND));
  // y is the top of the line, as the letters' ascender
  const say = (s, x, y, size, colour = GREY, bold = false) => {
    c.font = `${bold ? 700 : 400} ${size}px 'DejaVu Sans Mono', Menlo, monospace`;
    c.fillStyle = rgb(colour);
    // one letter at a time, a whole number of pixels apart, so the columns stand straight
    [...s].forEach((letter, n) => c.fillText(letter, x + n * Math.round(size * 0.602), y + Math.ceil(size * 0.928)));
  };

  // RULE S-OP in blocks of 8 px squares; the man is the T
  const BITMAP = [
    'GGGGGG...GG....GG.GG.......GGGGGGGG...RRRRRR.RRRRRRRRRR...RRRR...RRRRRR..',
    'GG....GG.GG....GG.GG.......GG.......RR...........RR.....RR....RR.RR....RR',
    'GGGGGG...GG....GG.GG.......GGGGGG.....RRRR.......RR.....RR....RR.RR....RR',
    'GG..GG...GG....GG.GG.......GG.............RR.....RR.....RR....RR.RRRRRR..',
    'GG....GG.GG....GG.GG.......GG.............RR.....RR.....RR....RR.RR......',
    'GG....GG...GGGG...GGGGGGGG.GGGGGGGG.RRRRRR.......RR.......RRRR...RR......',
  ].map((row) => row.slice(0, 45) + '.'.repeat(10) + row.slice(55));
  const body = new Map();
  BITMAP.forEach((row, r) => [...row].forEach((letter, col) => {
    if (letter === '.') return;
    // tall: RULE stands over STOP
    const [dx, dy] = !narrow ? [0, 0] : col < 36 ? [-24, 0] : [-912, 352];
    const x = (88 + col * 24 + dx) / G, y = (392 + r * 48 + dy) / G;
    for (let i = 0; i < 3; i++) for (let j = 0; j < 5; j++) body.set(`${x + i},${y + j}`, [x + i, y + j, letter === 'G' ? GREY : RED]);
  }));
  const cells = [...body.values()], has = (i, j) => body.has(`${i},${j}`);
  const square = (i, j, o, colour) => fill(i * G + o, j * G + o, G, G, colour);
  const shadow = `rgb(${GROUND.map((v) => Math.round(v * 135 / 255)).join(',')})`;
  for (const [i, j] of cells) square(i, j, 2 * G, shadow);
  for (const [i, j, colour] of cells) square(i, j, G, rgb(shade(colour, 0.34)));
  for (const [i, j, colour] of cells) {
    const k = !has(i, j - 1) ? 1.38 : !has(i + 1, j) ? 0.8 : !has(i - 1, j) ? 1.12 : 1;
    square(i, j, 0, rgb(shade(colour, k)));
  }
  const picture = new Image();
  picture.src = man;
  await picture.decode();
  c.drawImage(picture, ...(narrow ? [216, 688] : [1128, 336]));

  // where the parts stand: the two shapes differ only here
  const at = narrow
    ? { tagline: 36, rows: 188, value: 236, rule: 1046, table: 1086, column: 356, left: 40, size: 36, name: 38, note: 24 }
    : { tagline: 56, rows: 172, value: 320, rule: 720, table: 756, column: 480, left: 56, size: 44, name: 44, note: 30 };
  if (narrow) {
    // the tagline on two lines, broken before "your"
    const [first, second] = words.tagline.split(/ (?=your )/);
    say(first, 40, 42, 44);
    say(second, 40, 98, 44);
  } else say(words.tagline, 56, 64, 52);
  words.rows.forEach(([label, value], n) => {
    const stop = label === 'STOP';
    say(label, at.left, at.rows + n * 50, at.size, stop ? RED : DIM, stop);
    say(value, at.value, at.rows + n * 50, at.size);
  });
  fill(at.left, at.rule, canvas.width - (narrow ? 72 : 112), 4, rgb(shade(GREY, 0.18)));
  const table = (label, names, row, gap = 0) => {
    say(label, at.left, at.table + gap + row * 50, at.name, DIM);
    [...names, words.more].forEach((name, n) => say(name, at.value + (n % cols) * at.column,
      at.table + gap + (row + Math.floor(n / cols)) * 50, at.name, n === names.length ? DIM : GREY));
  };
  table(words.works, words.tools, 0);
  table(words.packs_label, words.packs, toolRows, GAP);
  // the address and the note stand under the table
  const end = at.table + GAP + (toolRows + packRows - 1) * 50;
  say(words.address, narrow ? 36 : 50, end + 72, narrow ? 48 : 52, GREY, true);
  say(words.note, narrow ? 38 : 54, end + (narrow ? 130 : 152), at.note, DIM);
}

// the stamp (this program and the man) goes into a tEXt chunk before the closing one, so an old picture is seen
const source = readFileSync(fileURLToPath(import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const stamp = createHash('sha256').update(source).update(man).digest('hex');

const browser = await chromium.launch({ headless: true });
for (const narrow of [false, true]) {
  const file = narrow ? out.replace(/(\.png)?$/, '-narrow.png') : out;
  const p = await browser.newPage({ viewport: { width: 1920, height: 1800 } });
  await p.setContent('<!doctype html><meta charset="utf-8"><style>html,body{margin:0}canvas{display:block}</style><canvas></canvas>');
  await p.evaluate(draw, { words: WORDS, man: `data:image/png;base64,${man.toString('base64')}`, narrow });
  await p.locator('canvas').screenshot({ path: file });
  await p.close();

  const png = readFileSync(file);
  const text = Buffer.concat([Buffer.from('tEXt'), Buffer.from(`Rulestop-Source\0${stamp}`, 'latin1')]);
  const chunk = Buffer.alloc(text.length + 8);
  chunk.writeUInt32BE(text.length - 4, 0);
  text.copy(chunk, 4);
  chunk.writeUInt32BE(crc32(text) >>> 0, text.length + 4);
  const end = png.length - 12;
  writeFileSync(file, Buffer.concat([png.subarray(0, end), chunk, png.subarray(end)]));
  console.log(file);
}
await browser.close();
