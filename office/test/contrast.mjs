// The least contrast of the words on the card, measured from the drawn page: the words are made unseen, the page is pictured,
// and each word's own colour is set against the darkest and lightest point behind it. Used by the welcome's look test.
import { execFileSync } from 'node:child_process';
const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
export const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
export async function worst(page) {
  const words = await page.evaluate(() => {
    const out = [], walk = document.createTreeWalker(document.querySelector('#card'), NodeFilter.SHOW_TEXT);
    for (let n; (n = walk.nextNode());) {
      const el = n.parentElement;
      if (!n.textContent.trim() || el.closest('option,select,[hidden],details:not([open]) > :not(summary)')) continue;
      const colour = getComputedStyle(el).color.match(/[\d.]+/g).slice(0, 3).map(Number), r = document.createRange(); r.selectNodeContents(n);
      for (const b of r.getClientRects()) if (b.width > 2 && b.top >= 0 && b.bottom <= innerHeight) out.push({ text: n.textContent.trim().slice(0, 40), colour, x: b.left, y: b.top, w: b.width, h: b.height });
    }
    return out;
  });
  const unseen = await page.addStyleTag({ content: '#card,#card *{color:transparent!important;text-shadow:none!important;-webkit-text-fill-color:transparent!important;text-decoration-color:transparent!important}#ptr{display:none!important}' });
  const png = await page.screenshot({ scale: 'css' }); await unseen.evaluate((s) => s.remove());
  const size = page.viewportSize(), raw = execFileSync('ffmpeg', ['-loglevel', 'error', '-i', 'pipe:0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'], { input: png, maxBuffer: 1 << 26 });
  let least = { ratio: 99 };
  for (const t of words) for (let y = Math.ceil(t.y); y < t.y + t.h - 1; y += 2) for (let x = Math.ceil(t.x); x < Math.min(size.width, t.x + t.w - 1); x += 3) {
    const i = (y * size.width + x) * 3, got = ratio(t.colour, [raw[i], raw[i + 1], raw[i + 2]]);
    if (got < least.ratio) least = { ratio: got, text: t.text };
  }
  return { ...least, lines: words.length };
}
