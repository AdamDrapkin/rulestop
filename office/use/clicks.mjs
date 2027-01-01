// Real clicks and taps on every person, room, mark, panel row, list row, dashboard section and record, and every way back.
// Each opening is another hour and another sky, on a computer and on a phone. The first of each width presses
// everything; the others press some of each and read the same surfaces against their own sky.
import path from 'node:path';
import { browser, open, OUT, wrong } from './company.mjs';

const SKIES = [
  { name: 'noon-sun', weather: 'sun', when: '2026-12-24T12:00:00-06:00' },
  { name: 'dawn-fog', weather: 'fog', when: '2026-12-24T07:15:00-06:00' },
  { name: 'dusk-rain', weather: 'rain', when: '2026-12-24T16:30:00-06:00' },
  { name: 'night-snow', weather: 'snow', when: '2026-12-24T23:00:00-06:00' },
];
const STILL = '*,*::before,*::after{transition:none!important;animation:none!important;caret-color:transparent!important}';
let pictures = 0;

async function visit(chrome, width, sky) {
  const phone = width < 600, full = sky === SKIES[phone ? 2 : 0];
  const office = await open(chrome, { width, weather: sky.weather, when: sky.when, more: { reducedMotion: 'reduce' } });
  const { page } = office, where = `${width} ${sky.name}`, some = (list, n) => (full ? list : list.slice(0, n));
  let count = 0;
  page.setDefaultTimeout(4000);
  const settle = () => page.waitForTimeout(120);
  const fault = async (what) => {
    const file = path.join(OUT, `clicks-${width}-${sky.name}-${++pictures}.png`);
    await page.screenshot({ path: file }).catch(() => {});
    wrong(`${where}: ${what}`, file);
  };
  // what a person sees change when something is pressed
  const seen = () => page.evaluate(() => JSON.stringify([
    ...['#pop', '#skypop', '#brandpop', '#alerts', '#rec', '#tour', '.tourcard'].map((s) => { const e = document.querySelector(s); return e && !e.hidden && e.checkVisibility() ? e.innerText.replace(/just now|\d+ (s|min) ago/g, '') : ''; }),
    document.documentElement.className + document.documentElement.dataset.glass, location.hash, document.querySelector('#scene')?.getAttribute('viewBox'),
    document.querySelectorAll('#scene [data-agent-id]').length,
    [scrollY, ...['#slab', '#rec .rec-body'].map((s) => document.querySelector(s)?.scrollTop)],
    [...document.querySelectorAll('[aria-pressed],[aria-expanded],[aria-current]')].map((e) => e.getAttribute('aria-pressed') + e.getAttribute('aria-expanded') + e.getAttribute('aria-current')).join(),
  ]));
  // a point of the element where a finger or a mouse really reaches it
  const spot = (handle) => handle.evaluate((e) => {
    const r = e.getBoundingClientRect();
    for (const fy of [.5, .3, .7, .15, .85]) for (const fx of [.5, .3, .7, .15, .85]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy;
      if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue;
      const at = document.elementFromPoint(x, y);
      if (at && (at === e || e.contains(at))) return { x, y };
    }
    return { off: r.right < 0 || r.bottom < 0 || r.left > innerWidth || r.top > innerHeight, over: (() => { const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return at ? `${at.tagName} ${at.getAttribute('class') || at.id || ''} ${(at.textContent || '').trim().slice(0, 30)}` : 'nothing'; })() };
  });
  // presses it as a person would; false (and said) when it cannot be reached or nothing happens
  // given a locator, not a handle, it is looked up again when the page drew it anew in between
  const press = async (target, what, { quiet = false } = {}) => {
    let at, handle;
    for (let again = 0; again < 3; again++) {
      handle = target.elementHandle ? await target.elementHandle() : target;
      await handle.evaluate((e) => { if (e.closest('#slab,#strip,#pop,#rec,.scroll,nav.chips,#skypop,#brandpop,#alerts')) e.scrollIntoView({ block: 'center', inline: 'nearest' }); });
      at = await spot(handle);
      if (await handle.evaluate((e) => e.isConnected)) break;
      if (!target.elementHandle) return false;
    }
    if (at.x === undefined) { if (!at.off && !quiet) await fault(`${what} cannot be pressed, it lies under ${at.over}`); return false; }
    const before = await seen();
    if (phone) await page.touchscreen.tap(at.x, at.y); else await page.mouse.click(at.x, at.y);
    await settle(); count++;
    if ((await seen()) === before) { await page.waitForTimeout(500); if ((await seen()) === before) { if (!quiet) await fault(`pressing ${what} does nothing`); return false; } }
    return true;
  };

  // a mark that stands behind the one for its whole room is faded out: it is not there to be pressed
  const shown = async (it) => (await it.isVisible()) && it.evaluate((e) => e.checkVisibility({ opacityProperty: true }));

  // words against what is painted behind them, and whether the box is a white sheet
  const read = async (selector, what) => {
    const found = await page.evaluate((selector) => {
      const box = document.querySelector(selector);
      if (!box || !box.checkVisibility()) return null;
      const r = box.getBoundingClientRect(), words = [], walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
      for (let n; (n = walk.nextNode());) {
        const e = n.parentElement;
        if (!n.data.trim() || e.closest('svg,option,script,style') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
        const range = document.createRange(); range.selectNodeContents(n);
        const t = range.getClientRects()[0];
        if (!t || t.width < 4) continue;
        const x = t.left + t.width / 2, y = t.top + t.height / 2, at = document.elementFromPoint(x, y);
        if (!at || !(at === e || e.contains(at))) continue;
        const c = getComputedStyle(e).color.match(/[\d.]+/g).map(Number);
        if (getComputedStyle(e).color.startsWith('color(')) for (let i = 0; i < 3; i++) c[i] *= 255;
        let alpha = c[3] ?? 1; for (let p = e; p; p = p.parentElement) alpha *= +getComputedStyle(p).opacity;
        words.push({ text: n.data.trim().slice(0, 40), ink: [c[0], c[1], c[2], alpha], at: [t.left, t.top, Math.min(t.width, 160), t.height] });
      }
      return { words, box: [r.left, r.top, r.width, r.height], screen: [innerWidth, innerHeight] };
    }, selector);
    if (!found) return;
    const [left, top, w, h] = found.box, [sw, sh] = found.screen;
    if (/pop/.test(selector) && (left < -1 || top < -1 || left + w > sw + 1 || top + h > sh + 1)) await fault(`${what} runs off the screen (${found.box.map(Math.round)})`);
    const hide = await page.addStyleTag({ content: '*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}' });
    const png = (await page.screenshot()).toString('base64');
    await hide.evaluate((e) => e.remove());
    const got = await page.evaluate(async ({ png, found }) => {
      const img = await createImageBitmap(new Blob([Uint8Array.from(atob(png), (c) => c.charCodeAt(0))], { type: 'image/png' }));
      const c = new OffscreenCanvas(img.width, img.height), x = c.getContext('2d'); x.drawImage(img, 0, 0);
      const lin = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
      const lum = (p) => .2126 * lin(p[0]) + .7152 * lin(p[1]) + .0722 * lin(p[2]);
      const pixels = ([l, t, w, h]) => { const d = x.getImageData(Math.max(0, l), Math.max(0, t), Math.max(1, w), Math.max(1, h)).data, out = []; for (let i = 0; i < d.length; i += 16) out.push([d[i], d[i + 1], d[i + 2]]); return out.sort((a, b) => lum(a) - lum(b)); };
      const low = [];
      for (const word of found.words) {
        const p = pixels(word.at), bg = p[p.length >> 1], a = word.ink[3], ink = bg.map((v, k) => word.ink[k] * a + v * (1 - a));
        const [hi, lo] = [lum(ink), lum(bg)].sort((m, n) => n - m), ratio = (hi + .05) / (lo + .05);
        if (ratio < 3) low.push(`"${word.text}" ${ratio.toFixed(1)} to 1 on rgb(${bg})`);
      }
      const all = pixels(found.box);
      return { low, white: all[Math.floor(all.length * .5)] };
    }, { png, found });
    if (got.low.length) await fault(`words of ${what} cannot be read: ${got.low.slice(0, 3).join('; ')}`);
    // a box whose middle tone is all but white. The pale card of a popup is meant (assets/look.css) and is darker than this
    if (got.white.every((v) => v > 244)) await fault(`${what} is near white, rgb(${got.white})`);
  };

  // closes whatever lies over the office by pressing its own Close or Back
  const CLOSERS = [['#pop:not([hidden])', '#pop .x'], ['#skypop:not([hidden])', '#skypop .x, #skypop [data-close], #skypop button:text-is("Close")'], ['#brandpop:not([hidden])', '#brandpop .x, #brandpop button:text-is("Close"), #brandpop button:text-is("Cancel")'], ['#alerts:not([hidden])', '#alerts button:text-is("Close"), #alerts .x'], ['#rec:not([hidden])', '#rec button:text-is("Back to the office")']];
  const close = async (what) => {
    for (const [box, button] of CLOSERS) {
      if (!(await page.locator(box).isVisible())) continue;
      const b = page.locator(button).first();
      if (!(await b.count())) { await fault(`${what}: no Close or Back to be seen`); await page.keyboard.press('Escape'); continue; }
      await press(b, `Close of ${what}`);
      if (await page.locator(box).isVisible()) { await fault(`Close of ${what} leaves it open`); await page.keyboard.press('Escape'); await settle(); }
    }
  };
  const home = () => page.evaluate(() => document.querySelectorAll('.zoom')[2].click());
  const floor = async () => { if (phone) { await page.evaluate(() => { location.hash = 'floor'; }); await settle(); } };
  const office0 = async () => { if (phone) { await page.evaluate(() => { history.replaceState(null, '', location.pathname); dispatchEvent(new HashChangeEvent('hashchange')); }); await settle(); } };
  const opened = () => page.evaluate(() => ['#pop', '#skypop', '#brandpop', '#alerts', '#rec'].find((s) => { const e = document.querySelector(s); return e && !e.hidden && e.checkVisibility(); }) || '');
  const readOpen = async (what) => { const box = await opened(); if (box) await read(box === '#rec' || box === '#alerts' ? box : box + '>div', what); return box; };

  try {
    await page.addStyleTag({ content: STILL });
    for (const s of ['#top', '#slab', '#strip', '.biz']) await read(s, `the panel ${s}`);

    // people and the front desk
    await floor();
    const people = await page.$$eval('#scene [data-agent-id]', (list) => list.map((e) => e.dataset.agentId));
    let offScreen = 0;
    for (const [n, id] of some(people, 4).entries()) {
      await home(); await settle();
      const who = await page.$(`#scene [data-agent-id="${id.replace(/"/g, '\\"')}"]`);
      if ((await spot(who)).off) { offScreen++; continue; }
      if (!(await press(who, `the person ${id}`, { quiet: phone })) || (phone && !(await page.locator('#pop:not([hidden])').count()))) {
        if (!phone) continue;
        const room = await page.$eval(`#scene [data-agent-id="${id.replace(/"/g, '\\"')}"]`, (e) => e.closest('.plate')?.dataset.plate || '');
        if (room) await page.evaluate((r) => document.querySelector(`nav.chips [data-go="${r}"]`)?.click(), room);
        await settle();
        if (!(await press(await page.$(`#scene [data-agent-id="${id.replace(/"/g, '\\"')}"]`), `the person ${id}, moved in on their room`))) continue;
      }
      const bad = await page.evaluate((id) => {
        const card = document.querySelector('#pop:not([hidden])>div'), e = document.querySelector(`#scene [data-agent-id="${CSS.escape(id)}"]`);
        if (!card) return 'no card opens';
        const c = card.getBoundingClientRect(), p = e.getBoundingClientRect(), name = card.querySelector('h3')?.textContent || '';
        const both = Math.max(0, Math.min(c.right, p.right) - Math.max(c.left, p.left)) * Math.max(0, Math.min(c.bottom, p.bottom) - Math.max(c.top, p.top));
        if (id !== ':main' && !name.startsWith(id.split('#')[0])) return `the card is headed "${name}"`;
        if (both > p.width * p.height * .4) return `the card hangs over the person it is about (${Math.round(100 * both / p.width / p.height)}% covered)`;
        if (p.right < 0 || p.bottom < 0 || p.left > innerWidth || p.top > innerHeight) return 'the person is off the screen while the card is open';
        return '';
      }, id);
      if (bad) await fault(`person ${id}: ${bad}`);
      if (n < 3) await readOpen(`the card of ${id}`);
      await close(`the card of ${id}`);
    }
    if (offScreen > people.length / 2) await fault(`${offScreen} of ${people.length} people are off the screen at the home view`);

    // rooms (their names), marks over them, the plates themselves and the desk
    for (const [sel, kind, n] of [['#tags .tag.rt', 'the room name', 3], ['#tags .tag.sg, #tags .tag.at, #tags .tag[data-card]:not(.rt)', 'the mark', 3], ['#scene g[data-gk]', 'the front desk', 1], ['nav.chips button, nav.chips [data-go]', 'the room button', 3]]) {
      const total = await page.locator(sel).count();
      for (let i = 0; i < (full ? total : Math.min(n, total)); i++) {
        await office0(); if (!sel.startsWith('nav')) await floor(); await home(); await settle();
        const it = page.locator(sel).nth(i);
        if (!(await shown(it))) continue;
        const label = `${kind} "${((await it.textContent()) || '').trim().slice(0, 30)}"`;
        if (!(await press(it, label))) continue;
        if (await readOpen(`what ${label} opens`)) await close(label);
      }
    }

    // the panel: every row and button of the side panel, the strip and the bar, and every row of the lists they open
    await office0(); await home();
    const ITEMS = '#slab [data-card], #slab button.see, #strip [data-card], #strip button.see, .biz [data-card], .biz button.see, #top button:not(.notify), .scroll > button:not(.notify), #tags .tag.sg';
    const total = await page.locator(ITEMS).count(), kinds = new Map();
    for (let i = 0; i < total; i++) {
      await office0();
      const it = page.locator(ITEMS).nth(i);
      if (!(await shown(it))) continue;
      const about = await it.evaluate((e) => ({ kind: `${e.closest('[id]')?.id} ${e.className} ${e.dataset.list || e.dataset.card?.[0] || ''}`, words: e.textContent.trim().slice(0, 30) }));
      kinds.set(about.kind, (kinds.get(about.kind) || 0) + 1);
      if (!full && kinds.get(about.kind) > 1) continue;
      const label = `"${about.words}" in the panel`;
      // the tour walks the whole office and has its own part
      if (/^Tour$/.test(about.words)) continue;
      if (!(await press(it, label))) continue;
      // a switch is pressed back, so the rest of the walk sees the office as it was
      const word = about.words.match(/^(Solid$|Seat )/)?.[0];
      if (word) { await settle(); await press(page.locator(ITEMS).filter({ hasText: new RegExp('^' + word) }).filter({ visible: true }).first(), `${label}, pressed back`); continue; }
      // twenty rows open the same kind of card: the first two of a kind are read against the sky
      const first = kinds.get(about.kind) <= 2, box = first ? await readOpen(`what ${label} opens`) : await opened();
      if (box === '#pop') {
        const rows = await page.locator('#pop li[data-card]').count();
        for (let r = 0; r < Math.min(rows, full ? 3 : 1); r++) {
          if (r) { await close(label); await office0(); await press(it, label); }
          const row = page.locator('#pop li[data-card]').nth(r);
          if (!(await row.count())) break;
          if (await press(row, `row ${r + 1} of the list "${about.words}"`)) await readOpen(`a card from the list "${about.words}"`);
        }
      }
      await close(label);
    }

    // the dashboard: every section, the records in it, "Show all" and the way back
    await office0();
    const dash = page.locator('[data-records]:visible').first();
    if (await press(dash, 'Dashboard')) {
      await read('#rec', 'the dashboard');
      const views = await page.$$eval('button[data-view]:not([data-k="every"])', (list) => list.filter((e) => e.checkVisibility()).map((e) => e.dataset.view));
      for (const view of some(views, 3)) {
        const tab = page.locator(`button[data-view="${view}"]`).first();
        if (!(await tab.evaluate((e) => e.getAttribute('aria-current') || e.getAttribute('aria-pressed') === 'true'))) {
          if (!(await press(tab, `the section ${view}`, { quiet: view === 'all' }))) continue;
        }
        await read('#rec', `the section ${view}`);
        const rows = await page.locator('#rec button.rec-row:visible').count();
        for (let r = 0; r < Math.min(rows, full ? 4 : 1); r++) {
          const row = page.locator('#rec button.rec-row:visible').nth(r);
          if (!(await row.count())) break;
          if (!(await press(row, `record ${r + 1} of ${view}`))) continue;
          if (await page.locator('#pop:not([hidden])').count()) { await read('#pop>div', `the card of a record in ${view}`); await press(await page.$('#pop .x'), `Close of a record in ${view}`); }
          else await read('#rec', `an open record in ${view}`);
        }
        const all = await page.locator('#rec button[data-full]:visible').count();
        for (let a = 0; a < Math.min(all, full ? 6 : 1); a++) {
          const more = page.locator('#rec button[data-full]:visible').nth(a);
          if (!(await more.count()) || !(await press(more, `"Show all" in ${view}`))) continue;
          await read('#rec', `all lines in ${view}`);
          const back = page.locator('#rec button[data-all]:visible').first();
          if (await back.count()) await press(back, `"All cards" in ${view}`); else await fault(`no way back after "Show all" in ${view}`);
        }
      }
      await close('the dashboard');
    }

    if (phone) for (const tab of ['Floor', 'Needs you', 'Office']) await press(page.locator('nav.tabs a', { hasText: tab }), `the tab ${tab}`);
  } catch (e) {
    await fault(`the walk stopped: ${e.message.split('\n').slice(0, 3).join(' ')}`);
  } finally {
    for (const e of office.errors) await fault(`page error: ${e}`);
    if (process.env.OWNER_FIGURES) console.log(`${where}: ${count} presses, ${Math.round((Date.now() - began) / 1000)} s`);
    await office.close();
  }
}

const began = Date.now(), chrome = await browser();
try { await Promise.all((process.env.OWNER_WIDTH ? [Number(process.env.OWNER_WIDTH)] : [1440, 390]).flatMap((width) => SKIES.map((sky) => visit(chrome, width, sky)))); } finally { await chrome.close(); }
