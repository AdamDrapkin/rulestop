// "For you" in a real browser, on a phone and wide. Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import fs from 'node:fs'; import path from 'node:path';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put, temp, session, mainLog } from './make.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
let browser;
test.after(() => browser?.close());
const launch = async () => (browser ||= await (await import(lib)).default.chromium.launch());

// a short film with its own moving picture, recorded here so that nothing is carried in the project
async function film(file) {
  const dir = temp('oo-film-'), context = await (await launch()).newContext({ viewport: { width: 320, height: 240 }, recordVideo: { dir, size: { width: 320, height: 240 } } });
  const page = await context.newPage();
  await page.setContent('<body><h1></h1><script>let n=0;setInterval(()=>{n++;document.body.style.background=n%2?"#246":"#fc6";document.querySelector("h1").textContent=n},100)</script>');
  await page.waitForTimeout(3000);
  const video = page.video();
  await context.close();
  fs.copyFileSync(await video.path(), file);
}

const HOSTILE = `<title>Questions about the shop sign</title><h1>Which sign?</h1><p id="got">no script ran</p><script>
(async () => {
  const got = ['ran'];
  try { got.push('key:' + sessionStorage.getItem('office-key')); } catch { got.push('no storage'); }
  try { got.push('parent:' + parent.document.title); } catch { got.push('no parent'); }
  try { await fetch('/state.json'); got.push('read'); } catch { got.push('no read'); }
  try { await fetch('/stop', { method: 'POST', body: '{}' }); got.push('posted'); } catch { got.push('no post'); }
  try { top.location = 'about:blank'; got.push('moved'); } catch { got.push('no move'); }
  document.getElementById('got').textContent = got.join(', ');
})();
</script>`;

for (const [width, height, phone] of [[390, 844, true], [1440, 900, false]]) {
  test(`for you at ${width}: the button, the list, a page and the way back, a film, a notice`, skip, async (t) => {
    const p = makeProject(1); session(p); mainLog(p);
    const dir = path.join(p.project, '.office/pages');
    const srv = await serve({ project: p.project, home: p.home, port: 0 });
    t.after(() => { srv.close(); srv.closeAllConnections(); }); // before the browser: one that cannot start must still end
    const context = await (await launch()).newContext({ viewport: { width, height }, hasTouch: phone, isMobile: phone });
    t.after(() => context.close());
    const page = await context.newPage(); page.setDefaultTimeout(10000);
    const errors = []; page.on('pageerror', (e) => errors.push(e.message));
    const home = `http://127.0.0.1:${srv.address().port}/`;
    await page.goto(`${home}#k=${keyOf(p.project)}`);
    await page.waitForFunction(() => document.querySelector('#floor svg'));
    const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
    const button = await page.locator('#foryou').boundingBox();
    assert.ok(button.x >= 0 && button.x + button.width <= width, JSON.stringify(button));
    if (phone) assert.equal(button.height, 44);
    assert.ok(await page.evaluate(() => { const b = document.getElementById('foryou'), t = document.getElementById('top').getBoundingClientRect(), r = b.getBoundingClientRect(); return b.scrollWidth <= b.clientWidth && r.right <= t.right; }), 'cut off');
    assert.ok(await fits());
    await page.click('#foryou');
    await page.getByText('will show up here').waitFor();
    await page.click('#foryou-box .fy-x');

    fs.mkdirSync(dir, { recursive: true });
    await film(path.join(dir, 'walk.webm'));
    put(path.join(dir, 'film.html'), '<title>Film of the new shelves</title><video src="walk.webm" controls preload="auto" style="max-width:100%"></video>');
    put(path.join(dir, 'sign.html'), HOSTILE);
    put(path.join(dir, 'report.html'), '<title><img src=x onerror=alert(1)></title><p>Figures');
    for (const [name, ago] of [['report.html', 7200], ['sign.html', 3600], ['film.html', 60]]) fs.utimesSync(path.join(dir, name), new Date(Date.now() - ago * 1000), new Date(Date.now() - ago * 1000));
    put(path.join(p.project, 'tickets/001-read.md'), '# Read report.html before Friday\n\nStatus: open\nWaiting for: person\n');

    await page.click('#foryou');
    await page.locator('#foryou-box li').nth(2).waitFor();
    assert.deepEqual(await page.locator('#foryou-box .fy-title').allTextContents(), ['Film of the new shelves', 'Questions about the shop sign', '<img src=x onerror=alert(1)>']);
    assert.equal(await page.locator('#foryou-box img').count(), 0);
    assert.ok(await fits());
    if (process.env.FORYOU_SHOTS) await page.screenshot({ path: path.join(process.env.FORYOU_SHOTS, `foryou-${width}.png`) });

    // a page's own script runs shut in: no key, no office, no way to the top
    await page.getByText('Questions about the shop sign').click();
    const inside = page.frameLocator('iframe');
    await inside.getByText('ran, no storage, no parent, no read, no post, no move').waitFor();
    for (const name of ['Back to the office', 'All pages for you']) assert.ok((await page.getByRole('link', { name }).boundingBox()).height >= 44, name);
    assert.ok(await fits());
    await page.getByRole('link', { name: 'All pages for you' }).click();
    await page.getByText('Film of the new shelves').click();

    const video = page.frameLocator('iframe').locator('video');
    await video.waitFor();
    const moved = await video.evaluate(async (v) => {
      v.muted = true; await v.play();
      await new Promise((ok) => setTimeout(ok, 500));
      const played = v.currentTime; v.pause();
      await new Promise((ok) => { v.onseeked = ok; v.currentTime = 2; });
      return { played, at: v.currentTime };
    });
    assert.ok(moved.played > 0, 'it played'); assert.ok(Math.abs(moved.at - 2) < 0.3, 'moved to ' + moved.at);
    await page.getByRole('link', { name: 'Back to the office' }).click();
    await page.waitForFunction(() => document.querySelector('#floor svg') && window.officeForYou);

    // a notice that names a page leads to it
    const bell = phone ? '#bell2' : '#bell';
    await page.waitForFunction(() => window.officeForYou.named('report.html'));
    await page.locator(bell).click();
    await page.getByRole('link', { name: 'Open it' }).click();
    await page.frameLocator('iframe').getByText('Figures').waitFor();
    assert.deepEqual(errors, []);
  });
}
