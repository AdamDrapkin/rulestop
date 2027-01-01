// Draws a capture made by record.py into a gif: xterm.js is given exactly the captured bytes, in order.
// It runs at real speed. Only a long wait for the model may be shortened, never between the action and the
// check's answer; action, answer and each shortened wait are written into the capture's first line.
//   XTERM=/scratch/node_modules PLAYWRIGHT=/path/playwright/index.mjs node play.mjs real/x.cast x.gif [frames-dir]
import fs from 'node:fs';
import os from 'node:os';
import { execFileSync } from 'node:child_process';
const [castPath, gif, keep] = process.argv.slice(2);
const lines = fs.readFileSync(castPath, 'utf8').trim().split('\n').map(JSON.parse);
const head = lines[0], events = lines.slice(1).filter(e => e[1] === 'o');
const { default: xt } = await import(`${process.env.XTERM}/@xterm/headless/lib-headless/xterm-headless.js`);
const term = new xt.Terminal({ cols: head.width, rows: head.height, allowProposedApi: true });
const screen = () => {
  const b = term.buffer.active, t = [];
  for (let y = 0; y < head.height; y++) t.push(b.getLine(b.viewportY + y)?.translateToString(true) ?? '');
  return t.join('\n');
};
const still = s => s.split('\n')
  .filter(l => !/…|esc to (interrupt|cancel)|^\s*[\u2800-\u28ff]/i.test(l))
  .join('\n').replace(/[\u2800-\u28ff✢✳✶✻✽·∗*]/g, '').replace(/\d+(\.\d+)?\s*(s|m|k|%|tokens)\b/g, '');
// The times of the action, from the capture itself: when the tool first shows that the agent asks for it, and when
// the check's answer first stands on the screen. Nothing between the two is ever shortened.
let shots = [], last = null, asked = null, answered = null, start = null, changes = [];
for (let i = 0; i < events.length; i++) {
  await new Promise(done => term.write(events[i][2], done));
  const t = events[i][0], next = events[i + 1];
  if (next && next[0] - t < 0.03) continue;      // the tool is still drawing this screen
  const full = screen(), flat = full.replace(/\s+/g, ' ');
  if (asked === null && new RegExp(head.asks).test(flat)) asked = t;
  if (answered === null && asked !== null && new RegExp(head.answers).test(flat)) answered = t;
  if (start === null && new RegExp(head.opens).test(flat)) start = t;
  if (start === null) continue;                  // the program is still loading: the picture opens on its own first screen
  const s = still(full);
  if (s !== last && s.trim()) { changes.push(t); last = s; }
  if (!shots.length || t - shots.at(-1).at >= 0.1) shots.push({ upTo: i, at: t });
  else shots.at(-1).upTo = i;                    // a gif cannot turn faster than this: the later screen is drawn
}
if (asked === null || answered === null) throw new Error(`asked ${asked}, answered ${answered}: not both on screen`);
// The end is the last moment something other than a spinner changed. A wait for the model is a stretch in which
// only a spinner moves. Real speed is kept unless the picture would run over 25 s; then the longest waits
// outside the action are shortened, each listed in the capture.
// The last screen is then held so it can be read, at 3 words a second, at least 4 s: a pause at the end.
const end = changes.at(-1), words = head.reads.split(/\s+/).length, hold = Math.max(4, Math.ceil(words / 3)), most = head.most ?? 25, short = 1.5;
shots = shots.filter(s => s.at <= end + 0.15);
const waits = changes.slice(1).map((t, i) => [changes[i], t])
  .filter(([a, b]) => b - a > short + 0.4 && (b <= asked || a >= answered))
  .sort((x, y) => (y[1] - y[0]) - (x[1] - x[0]));
let long = end - start + hold;
const shortened = [];
for (const [a, b] of waits) {
  if (long <= most) break;
  shortened.push({ from: +(a + short).toFixed(3), to: +b.toFixed(3), waited: +(b - a).toFixed(1), shown: short });
  long -= b - a - short;
}
shortened.sort((a, b) => a.from - b.from);
const cut = t => shortened.reduce((n, c) => n + Math.max(0, Math.min(t, c.to) - c.from), 0);
// the shot that shows the change ending a wait may have begun up to 0.1 s before it: it stays
shots = shots.filter(s => !shortened.some(c => s.at > c.from && s.at < c.to - 0.1));
const times = shots.map((s, i) => i < shots.length - 1 ? (shots[i + 1].at - cut(shots[i + 1].at)) - (s.at - cut(s.at)) : hold);
Object.assign(head, { start: +shots[0].at.toFixed(3), held: 'the last screen is held to be read; a pause at the end', action: [+asked.toFixed(3), +answered.toFixed(3)], end: +shots.at(-1).at.toFixed(3), hold, shortened });
fs.writeFileSync(castPath, [JSON.stringify(head), ...fs.readFileSync(castPath, 'utf8').trim().split('\n').slice(1)].join('\n') + '\n');
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright');
const out = keep || fs.mkdtempSync(os.tmpdir() + '/play-');
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 900, height: 900 } });
await page.setContent('<!doctype html><meta charset="utf-8"><body style="margin:0;background:#0d1117"><div id="t" style="display:inline-block;padding:10px;background:#0d1117"></div>');
await page.addStyleTag({ path: `${process.env.XTERM}/@xterm/xterm/css/xterm.css` });
await page.addScriptTag({ path: `${process.env.XTERM}/@xterm/xterm/lib/xterm.js` });
await page.evaluate(([cols, rows]) => {
  window.term = new Terminal({ cols, rows, fontSize: 18, fontFamily: 'Menlo, monospace', theme: { background: '#0d1117' } });
  window.term.open(document.getElementById('t'));
}, [head.width, head.height]);
let done = 0, list = '';
for (const [n, s] of shots.entries()) {
  const data = events.slice(done, s.upTo + 1).map(e => e[2]).join('');
  done = s.upTo + 1;
  await page.evaluate(d => new Promise(ok => window.term.write(d, () => requestAnimationFrame(() => requestAnimationFrame(ok)))), data);
  const file = `${out}/${String(n).padStart(4, '0')}.png`;
  await page.locator('#t').screenshot({ path: file });
  list += `file '${file}'\nduration ${times[n].toFixed(3)}\n`;
}
list += `file '${out}/${String(shots.length - 1).padStart(4, '0')}.png'\n`;
fs.writeFileSync(`${out}/list.txt`, list);
await browser.close();
execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', `${out}/list.txt`, '-vf',
  'split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];[b][p]paletteuse=dither=none', '-fps_mode', 'vfr', '-loop', '0', gif]);
console.log(`${gif}: ${shots.length} screens, ${times.reduce((a, b) => a + b, 0).toFixed(1)} s, ${Math.round(fs.statSync(gif).size / 1024)} KB, check answered in ${(answered - asked).toFixed(1)} s, ${shortened.length} waits shortened`);
