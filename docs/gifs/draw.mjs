// Draws each step of a picture to <out>/<n>.png with a headless browser. Used by make.py.
import fs from 'node:fs';
const [spec, out] = process.argv.slice(2);
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright');
const { title, foot, steps } = JSON.parse(fs.readFileSync(spec));
const css = `*{margin:0;padding:0;box-sizing:border-box}
body{width:680px;height:680px;overflow:hidden;background:#0d1117;color:#f0f6fc;font:500 28px/1.28 -apple-system,"Helvetica Neue",Arial,sans-serif}
header{height:62px;border-bottom:2px solid #30363d;background:#161b22;padding:0 24px;display:flex;align-items:center;font-weight:700}
main{height:560px;padding:0 24px;display:flex;flex-direction:column;justify-content:center;gap:18px}
footer{height:58px;border-top:2px solid #30363d;padding:0 24px;display:flex;align-items:center;color:#9da7b3}
div{white-space:pre-wrap;overflow-wrap:anywhere;border-radius:16px}
.you{align-self:flex-end;background:#1f6feb;padding:14px 22px;max-width:580px}
.ai{align-self:flex-start;background:#21262d;padding:14px 22px}
.run,.out{background:#010409;border:2px solid #30363d;padding:14px 20px;font:500 26px/1.35 Menlo,Consolas,monospace}
.out{font-size:24px}
.no{background:#c9251a;padding:16px 22px;font-weight:600}`;
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 680, height: 680 } });
for (const [n, blocks] of steps.entries()) {
  await page.setContent(`<!doctype html><meta charset="utf-8"><style>${css}</style><header></header><main></main><footer></footer>`);
  const over = await page.evaluate(([t, f, b]) => {
    document.querySelector('header').textContent = t;
    document.querySelector('footer').textContent = f;
    const main = document.querySelector('main');
    for (const [kind, text] of b) {
      const d = document.createElement('div'); d.className = kind; d.textContent = text; main.append(d);
    }
    const kids = [...main.children], box = main.getBoundingClientRect();
    return kids.some(k => k.getBoundingClientRect().top < box.top || k.getBoundingClientRect().bottom > box.bottom);
  }, [title, foot, blocks]);
  if (over) console.error(`step ${n} does not fit`);
  await page.screenshot({ path: `${out}/${n}.png` });
}
await browser.close();
