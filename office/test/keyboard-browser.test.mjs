// The office without a mouse, and enlarged: a page at 200 percent is a window half as wide in CSS pixels, at 400 a quarter.
// Runs only when OFFICE_PLAYWRIGHT names a Playwright.
import test from 'node:test'; import assert from 'node:assert';
import { serve, keyOf, computerKey } from '../src/server.mjs';
import { makeProject, run, session, asked, temp, DOES } from './make.mjs';
import fs from 'node:fs'; import path from 'node:path';
import { make } from '../examples/company.mjs';
import { addPart, addEntry } from '../src/records.mjs';
import { skyOf } from '../src/sky.mjs';
import { findCity } from '../src/sky-place.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 120e3 };
let browser; test.after(() => browser?.close());

function small() {
  const p = makeProject(5, (i) => DOES[(i - 1) % 7]); session(p); asked(p);
  for (let i = 1; i <= 5; i++) run(p, `helper-${i}`, i === 2 ? { ageSec: 25 * 60 } : {});
  return p;
}
// keyOf is what a second device holds; computerKey is what the office opens itself with, and it shows more buttons
async function open(t, [width, height], phone, p = small(), key = keyOf) {
  const srv = await serve({ project: p.project, home: p.home, port: 0 });
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  browser ||= await (await import(lib)).default.chromium.launch();
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', ...(phone ? { hasTouch: true, isMobile: true } : {}) }), page = await context.newPage();
  t.after(() => context.close());
  page.setDefaultTimeout(8000);
  await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${key(p.project)}`);
  await page.waitForSelector('#floor svg', { state: 'attached' });
  await page.waitForSelector('#slab li[data-card]', { state: 'attached' });
  await page.waitForTimeout(700);
  return { page, p };
}

// 1440x900 at 100, 200 and 400 percent, other common screens at 200, and phones
const SIZES = [[1440, 900], [960, 540], [800, 600], [720, 450], [683, 384], [640, 400], [360, 225], [320, 256], [390, 844, true]];
test('the top bar keeps the office name and every control on the screen', skip, async (t) => {
  for (const [w, h, phone] of SIZES) await t.test(`${w}x${h}`, async (t) => {
    const { page } = await open(t, [w, h], phone);
    const out = await page.evaluate((phone) => {
      const bad = [], top = document.querySelector('#top').getBoundingClientRect();
      for (const e of document.querySelectorAll('#top button,#top a,#top .updated')) {
        const r = e.getBoundingClientRect(); if (!r.height && !r.width && getComputedStyle(e).display === 'none' || e.hidden) continue;
        const name = e.id || e.className || e.textContent;
        if (r.left < 0 || r.right > innerWidth + .5 || r.top < top.top - .5 || r.bottom > top.bottom + .5 || r.width < 24) bad.push(`${name} ${[r.left, r.width].map(Math.round)}`);
      }
      const panel = document.querySelector('#slab').getBoundingClientRect(), world = document.querySelector('#world').getBoundingClientRect();
      if (getComputedStyle(document.querySelector('#top .said')).display !== 'none') {
        if (document.querySelector('#top .said').getBoundingClientRect().width < 150) bad.push('the sentence is squeezed out');
        if (panel.width && panel.top < top.bottom - 1 && panel.right > top.left) bad.push(`panel under the bar ${Math.round(panel.top)} < ${Math.round(top.bottom)}`);
        if (world.top < top.bottom - 1) bad.push('floor under the bar');
      }
      const over = (a, b) => a.width && b.width && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
      for (const z of document.querySelectorAll('.zoom')) for (const s of ['#top', '#strip', '#slab']) if (!phone && over(z.getBoundingClientRect(), document.querySelector(s).getBoundingClientRect())) bad.push(`${z.getAttribute('aria-label')} under ${s}`);
      if (getComputedStyle(document.querySelector('#slab')).position === 'fixed' && document.querySelector('#slab').getBoundingClientRect().bottom > innerHeight + .5) bad.push('panel runs off the bottom');
      return bad;
    }, !!phone);
    assert.deepEqual(out, []);
  });
});

test('Tab reaches the link on a person\'s card and stays in the card', skip, async (t) => {
  const { page } = await open(t, [1440, 900]);
  await page.locator('#slab li[data-card="p:helper-1"]').focus(); await page.keyboard.press('Enter');
  await page.waitForSelector('#pop a[href="/welcome#you"]');
  const seen = [];
  for (const key of ['Tab', 'Shift+Tab']) for (let i = 0; i < 6; i++) {
    await page.keyboard.press(key);
    seen.push(await page.evaluate(() => (document.querySelector('#pop').contains(document.activeElement) ? document.activeElement.textContent.trim() : 'OUTSIDE')));
  }
  assert.ok(seen.includes('Your own look'), seen.join(' | '));
  assert.ok(!seen.includes('OUTSIDE'), seen.join(' | '));
});

for (const [size, shown, phone] of [[[1440, 900], '.said'], [[390, 844], '.sentence', true]]) {
  test(`a screen reader is told what waits, once, at ${size[0]} wide`, skip, async (t) => {
    const { page } = await open(t, size, phone);
    assert.equal(await page.locator(shown).getAttribute('role'), 'status');
    const writes = await page.evaluate((s) => new Promise((done) => {
      let n = 0; new MutationObserver((m) => { n += m.length; }).observe(document.querySelector(s), { childList: true, characterData: true, subtree: true });
      setTimeout(() => done(n), 3500);
    }), shown);
    assert.equal(writes, 0, 'the same words were written again');
  });
}

test('a redraw of the side panel keeps the keyboard\'s place', skip, async (t) => {
  const { page, p } = await open(t, [1440, 900]);
  let k = 0;
  for (const [name, at] of [['The sky', '#slab button[data-sky]'], ['Open it', '#needs button.see[data-card]']]) {
    await page.locator(at).first().focus();
    const before = await page.evaluate(() => document.querySelector('#slab').innerHTML);
    run(p, 'helper-1', { title: `round ${k++}` });
    await page.waitForFunction((h) => document.querySelector('#slab').innerHTML !== h, before);
    await page.waitForTimeout(300);
    assert.equal(await page.evaluate(() => document.activeElement.textContent.trim()), name);
  }
});

async function company() {
  const out = path.join(fs.realpathSync(temp('ks-')), 'co'), made = await make({ agents: 40, kind: 'software', seed: 1, out });
  return { project: made?.project || (fs.existsSync(path.join(out, 'project')) ? path.join(out, 'project') : out), home: made?.home || path.join(out, 'home') };
}

// The office as this computer opens it. Every control is pressed by a real mouse at its middle, and the page says which
// control got the press; the press is stopped there, so one press does not change what the next one meets.
const SEVEN = [[640, 400], [720, 450], [800, 600], [960, 540], [640, 700], [1040, 700], [1440, 900]];
const BAR = '#top button, #top a, button.zoom, button.dv-open';
test('each control of the office opened with the computer key is pressed by mouse, and none lies over another', skip, async (t) => {
  const co = await company();
  for (const [w, h] of SEVEN) await t.test(`${w}x${h}`, async (t) => {
    const { page } = await open(t, [w, h], false, co, computerKey);
    await page.waitForSelector('button.dv-open', { state: 'visible' });
    await page.evaluate(() => { for (const k of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click']) addEventListener(k, (e) => { if (k === 'click') window.__got = e.target.closest('button,a'); e.preventDefault(); e.stopImmediatePropagation(); }, true); });
    const bad = [];
    for (const e of await page.$$(`${BAR}, #strip button`)) {
      if (!await e.isVisible()) continue;
      await e.evaluate((x) => x.closest('#strip') && x.scrollIntoView({ block: 'nearest' }));
      const r = await e.boundingBox(), name = await e.evaluate((x) => x.getAttribute('aria-label') || x.textContent.trim().slice(0, 30) || x.className);
      await page.evaluate(() => { window.__got = null; });
      await page.mouse.click(r.x + r.width / 2, r.y + r.height / 2);
      const got = await e.evaluate((x) => window.__got === x ? '' : window.__got?.getAttribute('aria-label') || window.__got?.textContent.trim().slice(0, 30) || 'nothing');
      if (got) bad.push(`a press on ${name} reaches ${got}`);
    }
    bad.push(...await page.evaluate((sel) => {
      const all = [...document.querySelectorAll(sel)].map((e) => ({ name: e.getAttribute('aria-label') || e.textContent.trim().slice(0, 30), r: e.getBoundingClientRect() })).filter((x) => x.r.width), out = [];
      for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) { const a = all[i].r, b = all[j].r; if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) out.push(`${all[i].name} lies over ${all[j].name}`); }
      return out;
    }, BAR));
    // the floor's buttons and the Devices button lie on neither the strip nor the side panel
    bad.push(...await page.evaluate(() => [...document.querySelectorAll('button.zoom, button.dv-open')].flatMap((e) => ['#strip', '#slab', '#top'].filter((s) => {
      const a = e.getBoundingClientRect(), b = document.querySelector(s).getBoundingClientRect();
      return a.width && b.width && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
    }).map((s) => `${e.getAttribute('aria-label')} lies over ${s}`))));
    assert.deepEqual(bad, []);
  });
});

test('For you, Alerts and both Devices boxes open under the top bar, and end on the screen', skip, async (t) => {
  const co = await company();
  for (const [w, h] of SEVEN) await t.test(`${w}x${h}`, async (t) => {
    const { page } = await open(t, [w, h], false, co, computerKey);
    await page.waitForSelector('button.dv-open', { state: 'visible' });
    const bad = [];
    for (const id of ['foryou-box', 'alerts', 'dv-list', 'dv-ask']) {
      const out = await page.evaluate((id) => {
        const box = document.getElementById(id); if (!box) return `${id}: no box`;
        const was = box.hidden, kept = [...box.childNodes], long = document.createElement('p');
        long.style.height = '2000px'; box.hidden = false; box.replaceChildren(long);
        const r = box.getBoundingClientRect(), top = document.querySelector('#top').getBoundingClientRect();
        box.hidden = was; box.replaceChildren(...kept);
        return r.top < top.bottom - 1 || r.bottom > innerHeight + 1 ? `${id} ${Math.round(r.top)} to ${Math.round(r.bottom)}, bar ends ${Math.round(top.bottom)}` : '';
      }, id);
      if (out) bad.push(out);
    }
    assert.deepEqual(bad, []);
  });
});

test('the Done today strip never writes over itself, and the floor starts under the bar', skip, async (t) => {
  const co = await company();
  for (const [w, h] of [[640, 400], [768, 1024], [900, 700], [1000, 900], [1040, 700], [1100, 900], [1199, 900], [1440, 900]]) await t.test(`${w}x${h}`, async (t) => {
    const { page } = await open(t, [w, h], false, co);
    const bad = await page.evaluate(() => {
      const over = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1, out = [];
      const parts = [...document.querySelectorAll('#strip .done')];
      // the drawn words themselves: a box can sit in its column while its words run into the next one
      const words = parts.flatMap((d) => [...d.querySelectorAll('*')]).filter((e) => !e.children.length && e.textContent.trim() && !e.closest('button'))
        .flatMap((e) => { const g = document.createRange(); g.selectNodeContents(e); return [...g.getClientRects()].map((r) => ({ e, r })); });
      for (const a of words) for (const b of words) if (a.e !== b.e && over(a.r, b.r)) out.push(`"${a.e.textContent}" lies on "${b.e.textContent}"`);
      if (!parts.length) out.push('no strip');
      for (const d of parts) {
        const r = d.getBoundingClientRect();
        for (const c of d.querySelectorAll('.big,.meta,.latest,.see')) { const q = c.getBoundingClientRect(); if (q.width && (q.left < r.left - 1 || q.right > r.right + 1)) out.push(`${c.className} runs out of its column`); }
        for (const e of parts) if (e !== d && over(r, e.getBoundingClientRect())) out.push('columns overlap');
        if (r.width < 120) out.push(`column ${Math.round(r.width)} wide`);
      }
      if (document.querySelector('#world').getBoundingClientRect().top < document.querySelector('#top').getBoundingClientRect().bottom - 1) out.push('floor under the bar');
      return [...new Set(out)];
    });
    assert.deepEqual(bad, []);
  });
});

// Boxes measured, not looked at: one office, resized live through every width and height in steps, and the same
// widths where the layout changes. Devices may touch none of what is drawn over the floor, and stays in the window.
test("the floor's buttons and Devices lie on nothing and stay in the window, from 640x400 to 1440x900", skip, async (t) => {
  const { page } = await open(t, [1440, 900], false, await company(), computerKey);
  await page.waitForSelector('button.dv-open', { state: 'visible' });
  const widths = [999, 1000, 1199, 1200], heights = [];
  for (let w = 640; w <= 1440; w += 40) if (w !== 1000 && w !== 1200) widths.push(w);
  for (let h = 400; h <= 900; h += 20) heights.push(h);
  const bad = [];
  for (const w of widths.sort((a, b) => a - b)) for (const h of heights) {
    await page.setViewportSize({ width: w, height: h });
    const out = await page.evaluate(async () => {
      for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
      const on = [];
      for (const me of document.querySelectorAll('button.zoom, button.dv-open')) {
      const a = me.getBoundingClientRect(), who = me.getAttribute('aria-label');
      if (!a.width) { on.push(`${who} not drawn`); continue; }
      if (a.left < 0 || a.top < 0 || a.right > innerWidth || a.bottom > innerHeight) on.push(`${who} outside the window`);
      for (const e of document.querySelectorAll('#top, #strip, #slab, .chips, button, a')) {
        if (e === me || e.closest('#floor, #tags') || e.id === 'toFloor' || getComputedStyle(e).visibility === 'hidden') continue;
        const b = e.getBoundingClientRect();
        if (b.width && b.height && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) on.push(`${who} on ${e.id ? `#${e.id}` : e.getAttribute('aria-label') || e.className || e.textContent.trim().slice(0, 20)}`);
      }
      }
      return on;
    });
    if (out.length) bad.push(`${w}x${h}: ${out.join(', ')}`);
    if (process.env.DV) console.error(w, h, ...await page.evaluate(() => ['#top', '#strip', 'button.dv-open'].map((s) => { const r = document.querySelector(s).getBoundingClientRect(); return `${Math.round(r.top)}-${Math.round(r.bottom)}`; })), out.join());
  }
  assert.deepEqual(bad, []);
});

test('the sentence in the top bar stays inside the bar and keeps room to be read', skip, async (t) => {
  const { page } = await open(t, [1440, 900], false, await company(), computerKey);
  await page.waitForSelector('button.dv-open', { state: 'visible' });
  const bad = [];
  for (const w of [1000, 1040, 1120, 1199, 1200, 1280, 1360, 1440]) for (const h of [450, 800]) {
    await page.setViewportSize({ width: w, height: h });
    const out = await page.evaluate(async () => {
      for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
      const top = document.querySelector('#top').getBoundingClientRect(), said = document.querySelector('#top .said'), r = said.getBoundingClientRect(), out = [];
      if (r.width < 200) out.push(`sentence ${Math.round(r.width)} wide`);
      if (r.top < top.top - .5 || r.bottom > top.bottom + .5) out.push(`sentence ${Math.round(r.top)} to ${Math.round(r.bottom)}, bar ${Math.round(top.top)} to ${Math.round(top.bottom)}`);
      for (const e of document.querySelectorAll('#top button')) { const b = e.getBoundingClientRect(); if (b.width && (b.right > top.right + .5 || b.bottom > top.bottom + .5)) out.push(`${e.textContent} out of the bar`); }
      return out;
    });
    if (out.length) bad.push(`${w}x${h}: ${out.join(', ')}`);
  }
  assert.deepEqual(bad, []);
});

// The computer's answer about devices, made up, so a new device asks when the test says so
async function doors(t, have = []) {
  const said = { here: true, on: 0, asking: [], devices: have };
  const { page } = await open(t, [1440, 900], false, small(), computerKey);
  await page.route(/\/devices(\.json)?$/, (route) => {
    if (route.request().method() === 'POST') said.on = Date.now() + 6e5;
    route.fulfill({ json: { ...said, did: '' } });
  });
  await page.waitForSelector('button.dv-open', { state: 'visible' });
  await page.waitForTimeout(2300);
  const at = () => page.evaluate(() => { const a = document.activeElement; return `${a.closest('#dv-list, #dv-ask')?.id || 'page'} ${a.tagName} ${a.classList.contains('dv-open') ? 'Devices button' : a.tagName === 'INPUT' ? a.value : a.textContent.trim().slice(0, 14)}`; });
  const ask = async () => { said.asking = [{ id: 'd1', code: '123456', left: 9e4, kind: 'A phone', at: Date.now() }]; await page.waitForSelector('#dv-ask .dv-one', { state: 'visible' }); };
  const tabsToAsk = async () => { for (let n = 1; n <= 3; n++) { await page.keyboard.press('Tab'); if (await page.evaluate(() => !!document.activeElement.closest('#dv-ask'))) return n; } return 'not in 3'; };
  return { page, at, ask, tabsToAsk };
}

test('Enter on Devices puts the keyboard into the box, and closing gives it back', skip, async (t) => {
  const { page, at } = await doors(t);
  const button = page.locator('button.dv-open');
  for (const close of ['Escape', 'Enter']) {
    await button.focus(); await page.keyboard.press('Enter');
    assert.equal(await at(), 'dv-list BUTTON Close');
    await page.keyboard.press(close);
    assert.equal(await at(), 'page BUTTON Devices button', `closed with ${close}`);
  }
  // a press that redraws the box keeps the keyboard in it
  await page.keyboard.press('Enter'); await page.keyboard.press('Tab');
  assert.equal(await at(), 'dv-list BUTTON Turn on');
  await page.keyboard.press('Enter'); await page.waitForSelector('#dv-list button:text("Turn off")');
  assert.equal(await at(), 'dv-list BUTTON Turn off');
});

test('a new device\'s question is at most three Tabs away, and does not move the keyboard by itself', skip, async (t) => {
  const { page, at, ask, tabsToAsk } = await doors(t);
  await page.locator('#top button[data-brand]').focus();
  const before = await at();
  await ask(); await page.waitForTimeout(300);
  assert.equal(await at(), before);
  assert.ok(await tabsToAsk() <= 3, await at());
  await page.keyboard.press('Tab');
  assert.equal(await at(), 'dv-ask BUTTON Yes, let it in');
  // once seen, Tab goes its own way again
  await page.keyboard.press('Shift+Tab'); await page.keyboard.press('Shift+Tab');
  await page.locator('#top button[data-brand]').focus(); await page.keyboard.press('Tab');
  assert.ok(!(await at()).startsWith('dv-ask'), await at());
});

test('a new device\'s question does not take the keyboard from somebody typing', skip, async (t) => {
  const { page, at, ask, tabsToAsk } = await doors(t, [{ id: 'a', name: 'Old', kind: 'A phone', seen: Date.now() }]);
  await page.locator('button.dv-open').focus(); await page.keyboard.press('Enter');
  await page.locator('#dv-list input').focus(); await page.keyboard.press('End'); await page.keyboard.type(' ph');
  await ask(); await page.keyboard.type('one');
  assert.equal(await at(), 'dv-list INPUT Old phone');
  assert.ok(await tabsToAsk() <= 3, await at());
});

// A key that rests on a button repeats. Each repeat is a keydown marked so, as the browser sends it
async function hold(page, key, times = 12) {
  for (let i = 0; i < times; i++) { await page.keyboard.down(key); await page.waitForTimeout(100); }
  await page.keyboard.up(key); await page.waitForTimeout(400);
}
const phones = () => ['a', 'b', 'c'].map((id) => ({ id, name: `Phone ${id}`, kind: 'A phone', seen: Date.now() }));
async function devicesBox(t) {
  const have = phones(), { page, at } = await doors(t, have), sent = [];
  // the made-up computer takes a device out of its list, so a second removal would show
  page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/devices')) { const b = r.postDataJSON(); sent.push(b.a); if (b.a === 'out') have.splice(have.findIndex((d) => d.id === b.id), 1); } });
  await page.locator('button.dv-open').focus(); await page.keyboard.press('Enter');
  const out = page.locator('#dv-list li button').first();
  return { page, at, sent, have, out };
}

test('Enter or Space held on Take out arms it once and takes nothing out', skip, async (t) => {
  for (const key of ['Enter', ' ']) await t.test(key === ' ' ? 'Space' : key, async (t) => {
    const { page, sent, have, out } = await devicesBox(t);
    await out.focus(); await hold(page, key);
    assert.deepEqual([sent, have.length], [[], 3]);
    assert.equal(await out.textContent(), 'Press again to take out');
  });
});

test('two real presses take one device out, and the keyboard goes to the box, where a held key does nothing', skip, async (t) => {
  const { page, at, sent, have, out } = await devicesBox(t);
  await out.focus(); await page.keyboard.press('Enter'); await page.keyboard.down('Enter');
  await hold(page, 'Enter');
  assert.deepEqual([sent, have.length], [['out'], 2]);
  assert.ok((await at()).startsWith('dv-list DIV'), await at());
});

test('a screen reader\'s click and the mouse still take a device out', skip, async (t) => {
  const { page, sent, have, out } = await devicesBox(t);
  // what a screen reader sends: a click with no key and no pointer
  for (let i = 0; i < 2; i++) await out.evaluate((b) => b.click());
  await page.waitForFunction(() => document.querySelectorAll('#dv-list li').length === 2);
  await out.click(); await out.click();
  await page.waitForFunction(() => document.querySelectorAll('#dv-list li').length === 1);
  assert.deepEqual([sent, have.length], [['out', 'out'], 1]);
});

test('a key held on Turn on switches once', skip, async (t) => {
  const { page, sent } = await devicesBox(t);
  await page.locator('#dv-list button:text("Turn on")').focus(); await hold(page, 'Enter');
  assert.deepEqual(sent, ['on']);
});

test('a key held on a record\'s Take out takes that line only, and Tab goes on from its card', skip, async (t) => {
  const p = small(), part = addPart(p.project, 'Jobs', 'list').id;
  addEntry(p.project, part, { text: 'Miller sink' }); addEntry(p.project, part, { text: 'Lopez roof' });
  const { page } = await open(t, [1440, 900], false, p, computerKey);
  await page.locator('[data-records]:visible').first().click();
  await page.getByRole('button', { name: /Miller sink/ }).click();
  await page.getByRole('button', { name: 'Take out' }).focus(); await hold(page, 'Enter');
  assert.equal(await page.getByRole('button', { name: /Miller sink/ }).count(), 0);
  assert.equal(await page.getByRole('button', { name: /Lopez roof/ }).count(), 1);
  assert.equal(await page.evaluate(() => document.activeElement.matches('#rec section.rec-card')), true);
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => !!document.activeElement.closest('#rec section.rec-card')), true);
});

test('taking the logo away and deleting the place leave the keyboard with their box', skip, async (t) => {
  const p = small();
  fs.mkdirSync(path.join(p.project, '.office'), { recursive: true });
  fs.writeFileSync(path.join(p.project, '.office', 'logo'), Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64'));
  skyOf({ project: p.project }).act({ yes: { city: findCity('Houston')[0].id } });
  const { page } = await open(t, [1440, 900], false, p, computerKey);
  await page.locator('#top button[data-brand]').click();
  await page.locator('[data-b="remove"]').focus(); await hold(page, 'Enter');
  assert.equal(await page.evaluate(() => document.activeElement.classList.contains('brandbox')), true);
  await page.keyboard.press('Escape');
  await page.locator('button[data-sky]:visible').first().click();
  await page.locator('[data-s="forget"]').focus(); await page.keyboard.press('Enter');
  await page.locator('[data-s="forget"]').waitFor({ state: 'detached' });
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('aria-label')), 'The sky');
});
