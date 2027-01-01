// A cloud of the office sky keeps its round tops: no puff is drawn past the edge of the picture it is made on.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert/strict';
import { serve, computerKey } from '../src/server.mjs';
import { makeProject, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 110e3 };

test('no cloud is cut off flat at the top or at a side', skip, async (t) => {
  const browser = await (await import(lib)).default.chromium.launch();
  const p = makeProject(1); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome: true });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.addInitScript(() => {
    window.__puffs = []; const arc = CanvasRenderingContext2D.prototype.arc;
    CanvasRenderingContext2D.prototype.arc = function (x, y, r, ...rest) {
      const c = this.canvas, m = this.getTransform(), X = x + m.e, Y = y + m.f;
      if (!c.isConnected && r > c.width * 0.07 && c.width >= 100) window.__puffs.push([r - Y, r - X, X + r - c.width]);
      return arc.call(this, x, y, r, ...rest);
    };
  });
  await page.goto(`http://127.0.0.1:${srv.address().port}/welcome#k=${computerKey(p.project)}`);
  await page.waitForFunction(() => window.__puffs.length > 10);
  const over = await page.evaluate(() => Math.max(...window.__puffs.flat()));
  assert.ok(over <= 0.5, `a puff reaches ${over.toFixed(1)} px past its picture`);
});
