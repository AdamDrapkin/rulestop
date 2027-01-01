// What a newcomer sees first. On a phone and on a desk, the thing that needs them (or a plain "nothing needs you") is on
// the screen, readable, not under anything else, within five seconds of opening the page, with no scroll and no click.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright; OFFICE_SHOTS names a folder for the pictures.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf } from '../src/server.mjs';
import { makeProject, put, run, session, mainLog, asked } from './make.mjs';
import { smallBusiness } from './companies.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, shots = process.env.OFFICE_SHOTS, skip = { skip: !lib, timeout: 90e3 };
const SIZES = [[390, 844, true], [1440, 900, false]];

const question = (p) => asked(p);
const limit = (p) => put(p.project + '/.rulestop/budget.json', JSON.stringify([{ id: 'J-1', for: 'pictures for the newsletter', dollars: 20, asked: 'x' }]));
const silent = (p) => run(p, 'helper-1', { ageSec: 25 * 60 });
const fresh = (...add) => () => { const p = makeProject(3); session(p); mainLog(p); for (const f of add) f(p); return p; };

const QUESTION = 'Claude Code asked you a question\\.', LIMIT = 'A spending limit waits for your yes: pictures for the newsletter, \\$20\\.00';
const SILENT = ['^helper-1$', '^Silent: checking the sign-up page$', '^no word 2\\d min$'];
const NOTHING = 'Nothing[^.]*(needs|waits for|is waiting for) you|Needs you\\s*None';

// every pattern is the text of one element (the innermost that says it). Seen: all of its lines inside the window, at
// 12 px or more, not faded away, and the point under each end and the middle of each line belongs to that element
function look(wanted) {
  const seen = (el) => {
    const range = document.createRange(); range.selectNodeContents(el);
    const rects = [...range.getClientRects()].filter((r) => r.width && r.height);
    for (let e = el; e; e = e.parentElement) if (+getComputedStyle(e).opacity < 0.9) return false;
    if (!rects.length || parseFloat(getComputedStyle(el).fontSize) < 12 || getComputedStyle(el).visibility !== 'visible') return false;
    return rects.every((r) => r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight
      && [r.left + 1, r.left + r.width / 2, r.right - 1].every((x) => el.contains(document.elementFromPoint(x, r.top + r.height / 2))));
  };
  const all = [...document.body.querySelectorAll('*')];
  return wanted.filter((source) => {
    const re = new RegExp(source, 'i'), says = (e) => re.test(e.textContent.trim());
    return !all.some((e) => says(e) && ![...e.children].some(says) && seen(e));
  });
}

async function first(t, name, make, wanted, sizes = SIZES) {
  const browser = await (await import(lib)).default.chromium.launch(), p = make();
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(async () => { await browser.close(); srv.close(); srv.closeAllConnections(); });
  const wrong = [];
  for (const [width, height, finger] of sizes) {
    const page = await (await browser.newContext({ viewport: { width, height }, hasTouch: finger, isMobile: finger })).newPage();
    await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${keyOf(p.project)}`, { waitUntil: 'commit' });
    let missing, at;
    for (;;) {
      // the clock is the page's own: milliseconds since the navigation started
      [missing, at] = await page.evaluate(`[document.body ? (${look})(${JSON.stringify(wanted)}) : ${JSON.stringify(wanted)}, performance.now()]`);
      if (!missing.length || at > 5000) break;
      await page.waitForTimeout(50);
    }
    if (shots) await page.screenshot({ path: `${shots}/first-${width}-${name}.png` });
    const moved = await page.evaluate(() => scrollY + [...document.querySelectorAll('body *')].reduce((n, e) => n + e.scrollTop, 0));
    if (missing.length) wrong.push(`${width}x${height}: not seen within 5 s: ${missing.join(' | ')}`);
    else if (at > 5000) wrong.push(`${width}x${height}: seen only after ${Math.round(at)} ms`);
    else t.diagnostic(`${width}x${height}: seen ${Math.round(at)} ms after navigation`);
    assert.equal(moved, 0, 'the first look is taken without any scroll');
    await page.context().close();
  }
  assert.deepEqual(wrong, []);
}

test('first look: a question that waits', skip, (t) => first(t, 'question', fresh(question), [QUESTION]));
test('first look: a spending limit that waits', skip, (t) => first(t, 'limit', fresh(limit), [LIMIT]));
test('first look: a silent agent', skip, (t) => first(t, 'silent', fresh(silent), SILENT));
test('first look: question, spending limit and silent agent at once', skip, (t) => first(t, 'waiting', fresh(question, limit, silent), ['^2(question|thing)s? wait', QUESTION, ...SILENT]));
test('first look: the made-up small business', skip, (t) => first(t, 'small-business', smallBusiness, ['^\\d+(question|thing)s? waits? for you$', '^Are we open on Easter Monday\\?$|asked you|waits for your']));
const ticket = (p) => put(p.project + '/tickets/01-door-sign.md', 'Status: open\n\n## Goal\nA new sign\n');
const [PHONE, DESK] = SIZES;
test('first look, desk: nothing waits, in a project with a ticket', skip, (t) => first(t, 'nothing-tickets', fresh(ticket), [NOTHING], [DESK]));
// Where nothing waits, the sentence at the top says so: the panel that says it is hidden on a phone and needs tickets.
test('first look, phone: nothing waits, in a project with a ticket', skip, (t) => first(t, 'nothing-tickets', fresh(ticket), [NOTHING], [PHONE]));
test('first look: nothing waits, in a brand-new project', skip, (t) => first(t, 'nothing', fresh(), [NOTHING]));
