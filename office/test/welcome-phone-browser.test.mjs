// The welcome on a phone: every line of every step can be read. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, run, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 };
const shots = process.env.OFFICE_SHOTS;
let browser;
test.after(() => browser?.close());

// the boxes of the written lines: none over another, none cut off by the screen or by the box it stands in
const read = (page) => page.evaluate(() => {
  const lines = [], wrong = [];
  const walk = document.createTreeWalker(document.querySelector('#card'), NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const el = n.parentElement;
    if (!n.textContent.trim() || el.closest('option,select,details:not([open]) > :not(summary)')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) if (b.width > 1) lines.push({ b, n, text: n.textContent.trim().slice(0, 30) });
  }
  for (let i = 0; i < lines.length; i++) {
    const { b, text, n } = lines[i];
    if (b.left < 0 || b.right > innerWidth + .5) wrong.push('off the screen: ' + text);
    for (let e = n.parentElement; e && e.id !== 'card'; e = e.parentElement) {
      const q = e.getBoundingClientRect();
      if (q.height && (b.bottom > q.bottom + 3 || b.top < q.top - 3 || b.right > q.right + 3)) { wrong.push('outside its own box: ' + text); break; }
    }
    for (let j = i + 1; j < lines.length; j++) {
      const c = lines[j].b;
      if (Math.min(b.right, c.right) - Math.max(b.left, c.left) > 2 && Math.min(b.bottom, c.bottom) - Math.max(b.top, c.top) > 4) wrong.push(`${text} OVER ${lines[j].text}`);
    }
  }
  return [...new Set(wrong)].slice(0, 6);
});

for (const [width, height] of [[320, 568], [390, 664], [480, 960], [780, 360], [600, 800]]) {
  test(`the welcome can be read at ${width}x${height}, step by step`, skip, async (t) => {
    browser ||= await (await import(lib)).default.chromium.launch();
    const p = makeProject(3); session(p); mainLog(p); run(p, 'helper-1'); run(p, 'helper-2');
    const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
    t.after(() => { srv.close(); srv.closeAllConnections(); });
    const context = await browser.newContext({ viewport: { width, height }, hasTouch: true, isMobile: true }), page = await context.newPage();
    t.after(() => context.close());
    page.setDefaultTimeout(8000);
    await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${keyOf(p.project)}`);
    const wrong = [];
    const good = async (step) => {
      await page.waitForTimeout(400);
      wrong.push(...(await read(page)).map((w) => `${step}: ${w}`));
      if (shots) await page.screenshot({ path: path.join(shots, `welcome-${width}x${height}-${step}.png`), fullPage: true });
    };
    await page.waitForSelector('[data-a=next]'); await good('1');
    await page.click('[data-a=next]'); await page.waitForSelector('[data-a=files]'); await good('2');
    await page.click('[data-a=files]'); await page.waitForSelector('ul.plain li'); await good('2files');
    await page.click('[data-a=yes]'); await page.waitForSelector('[data-a=skipwork]'); await good('work');
    await page.click('[data-a=skipwork]'); await page.waitForSelector('[data-a=skipsee]'); await good('see');
    await page.click('[data-a=skipsee]'); await page.waitForSelector('[data-a=open]'); await good('3');
    await page.click('[data-a=open]'); await page.waitForSelector('[data-a=done]'); await page.waitForSelector('#box ul.plain li'); await good('4');
    await page.click('[data-a=done]'); await page.waitForURL(/\/#|\/$/); 
    assert.deepEqual(wrong, []);
  });
}
