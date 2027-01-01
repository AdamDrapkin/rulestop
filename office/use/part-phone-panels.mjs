// At both phones, by touch only: finished agents walk to the main desk, the tour, the alerts, every sheet that opens over
// the page is shut by a finger dragged down from its head, and the phone is turned with a sheet open.
import fs from 'node:fs'; import path from 'node:path';
import { OUT } from './company.mjs';
import { browser, wrong, PHONES, openPhone, swipe, proven } from './phone.mjs';

fs.mkdirSync(OUT, { recursive: true });
const chrome = await browser();

// part-walk.mjs's watcher, looking at every walker in every frame
const watcher = () => {
  const inside = (r, x, y, by) => x > r[0] - by && x < r[2] + by && y > r[1] - by && y < r[3] + by;
  const fault = (map, lv, x, y) => {
    const part = lv ? map.u[lv - 1] : map.g;
    if (part.b.some((r) => inside(r, x, y, -0.02))) return 'through a wall or a desk';
    if (!part.f.some((r) => inside(r, x, y, 0.13)) && !(part.h && Math.hypot(x, y) <= part.h + 0.13)) return 'off the floor';
    return '';
  };
  const log = globalThis.walks = [], live = new Map();
  const all = document.createElement('style'); all.textContent = '#scene #world *{pointer-events:visiblePainted!important}'; document.head.append(all);
  let frame = 0, before = performance.now();
  const look = (now) => {
    const dt = (now - before) / 1000; before = now; frame++;
    const map = JSON.parse(document.querySelector('#walkers')?.getAttribute('data-map') || 'null');
    for (const el of document.querySelectorAll('#scene .walker')) {
      const at = el.getAttribute('transform')?.match(/-?[\d.]+/g)?.map(Number); if (!at || !map) continue;
      let w = live.get(el);
      if (!w) { live.set(el, w = { start: null, last: null, far: 0, frames: 0, away: 0, bad: {} }); log.push(w); }
      const plate = el.closest('.plate')?.getAttribute('data-plate'), room = plate && map.r.find((r) => r[0] === plate);
      const xy = [(at[0] / 30 + at[1] / 15) / 2, (at[1] / 15 - at[0] / 30) / 2], lv = room ? room[4] : 0;
      let f = fault(map, lv, ...xy);
      if (f && !room && map.u.some((u) => u.st.some((s) => s.line.some((p) => Math.hypot(at[0] - (p[0] - p[1]) * 30, at[1] - ((p[0] + p[1]) * 15 - p[2])) < 30)))) f = '';
      const foot = new DOMPoint(0, 0).matrixTransform(el.getScreenCTM());
      const onScreen = foot.x > 0 && foot.y > 0 && foot.x < innerWidth && foot.y < innerHeight;
      const under = onScreen ? document.elementsFromPoint(foot.x, foot.y) : null;
      const drawn = (dx, dy) => document.elementsFromPoint(foot.x + dx, foot.y + dy).some((e) => e.closest('#world') && !e.closest('.walker'));
      if (under && under[0]?.closest('#floor') && ![[0, 0], [-4, 0], [4, 0], [0, -4], [0, 4]].some(([dx, dy]) => drawn(dx, dy))) f ||= 'over the sky';
      if (f) w.bad[f] ||= { x: +xy[0].toFixed(2), y: +xy[1].toFixed(2), frame };
      if (w.last) {
        const step = Math.hypot(at[0] - w.last[0], at[1] - w.last[1]);
        if (step > 100 * Math.max(dt, 1 / 60) + 12) w.bad['a jump'] ||= { units: Math.round(step), ms: Math.round(dt * 1000), frame };
        w.far = Math.max(w.far, Math.hypot(at[0] - w.start[0], at[1] - w.start[1]));
      } else w.start = at;
      w.last = at; w.frames++;
    }
    for (const [el, w] of live) if (el.isConnected) w.away = 0; else if (++w.away > 2) { w.done = true; w.home = Math.round(Math.hypot(w.last[0] - w.start[0], w.last[1] - w.start[1])); live.delete(el); }
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
};

async function helpers(phone, more) {
  const o = await openPhone(chrome, phone, more), { page, made, errors } = o, at = `${phone.width}`;
  const picture = async (name) => { const file = path.join(OUT, `phone-panels-${at}-${name}.png`); await page.screenshot({ path: file }); return file; };
  const tap = async (selector) => {
    const el = page.locator(selector).filter({ visible: true }).first();
    await el.scrollIntoViewIfNeeded();
    const b = await el.boundingBox();
    await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
  };
  const frames = () => page.waitForTimeout(350);
  // shown, wholly across the screen, and nothing lies over its middle
  const reach = (selector) => page.evaluate((s) => {
    const e = document.querySelector(s); if (!e) return `${s} is not there`;
    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (!r.width || r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1) return `${s} is off the screen (${Math.round(r.left)},${Math.round(r.top)},${Math.round(r.right)},${Math.round(r.bottom)})`;
    return e.contains(document.elementFromPoint(x, y)) ? '' : `${s} is covered`;
  }, selector);
  const cover = () => page.evaluate(() => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'position:fixed;inset:0;z-index:2000'; document.body.append(d); });
  const uncover = () => page.evaluate(() => document.querySelector('#planted')?.remove());
  const open = (selector) => page.evaluate((s) => { const e = document.querySelector(s); return !!e && !e.hidden && e.getBoundingClientRect().height > 0; }, selector);
  const must = async (ok, what, name) => { if (!ok) wrong(`${at}: ${what}`, await picture(name)); return ok; };
  return { o, page, made, errors, at, picture, tap, frames, reach, cover, uncover, open, must };
}

// Walking is watched in the same 26 with no great floor: the great floor is its own view in the tower, not walk.js's.
async function walkOn(phone) {
  const { o, page, made, errors, at, picture, tap, must } = await helpers(phone, { floor: undefined });
  try {
    // the walk
    await tap('.tabs a[href="#floor"]');
    await page.evaluate(watcher);
    const bad = (kind) => page.evaluate((k) => walks.some((w) => k === 'vanished' ? w.done && w.home > 30 : w.bad[k]) ? `a walker: ${k}` : '', kind);
    const fake = (where) => page.evaluate(async (where) => {
      const map = JSON.parse(document.querySelector('#walkers').getAttribute('data-map')), world = document.querySelector('#scene #world');
      const el = document.createElementNS('http://www.w3.org/2000/svg', 'g'); el.setAttribute('class', 'walker planted'); el.innerHTML = '<circle r="3"/>';
      const to = (x, y) => el.setAttribute('transform', `translate(${(x - y) * 30},${(x + y) * 15})`), tick = () => new Promise((ok) => setTimeout(ok, 120));
      const desk = map.g.b[0], free = map.s[':main'];
      if (where === 'sky') { const hide = document.createElement('style'); hide.className = 'planted'; hide.textContent = '#scene #world *:not(.walker):not(.walker *){visibility:hidden!important;pointer-events:none!important}'; document.head.append(hide); }
      if (where === 'wall') to((desk[0] + desk[2]) / 2, (desk[1] + desk[3]) / 2); else to(free[0], free[1]);
      world.append(el); await tick();
      if (where === 'jump' || where === 'vanished') { to(free[0] + 6, free[1]); await tick(); }
      el.remove(); await tick(); document.querySelector('style.planted')?.remove();
    }, where);
    const clear = () => page.evaluate(() => walks.splice(0));
    for (const [kind, where] of [['through a wall or a desk', 'wall'], ['over the sky', 'sky'], ['a jump', 'jump'], ['vanished', 'vanished']]) await proven(`${at} walk, ${kind}`, () => bad(kind), () => fake(where), clear);
    const working = made.company.jobs.filter((j) => j.end === 'working' && /^(builder|lead)-/.test(j.agent));
    for (const job of working.slice(0, 4)) fs.appendFileSync(made.jobFile(job) + '.jsonl', JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'end_turn', content: [] } }) + '\n');
    const began = Date.now();
    let all = [];
    const shot = new Set();
    while (Date.now() - began < 45000) {
      await page.waitForTimeout(700);
      all = await page.evaluate(() => walks);
      for (const w of all) for (const k of Object.keys(w.bad)) if (!shot.has(k)) { shot.add(k); wrong(`${at}: a walker goes ${k}: ${JSON.stringify(w.bad[k])}`, await picture(k.replace(/\W+/g, '-'))); }
      if (all.length && all.every((w) => w.done) && Date.now() - began > 8000) break;
    }
    await must(all.length, 'work was finished and nobody walked', 'nobody');
    for (const w of all) { await must(!(w.done && w.home > 30), `a walker vanished ${w.home} units from its desk`, 'vanished'); await must(!(w.done && w.far < 30), 'a walker went nowhere', 'nowhere'); }
    console.log(`${at}: ${all.length} walks, ${all.filter((w) => w.done).length} ended, ${all.reduce((n, w) => n + w.frames, 0)} frames`);

    if (errors.length) wrong(`${at}: page error: ${errors.join('; ')}`, await picture('error'));
  } catch (e) { wrong(`${at}: ${e.message.split('\n')[0]}`, await picture('stopped')); } finally { await o.close(); }
}

async function sheetsOf(phone) {
  const { o, page, errors, at, picture, tap, frames, reach, cover, uncover, open, must } = await helpers(phone);
  try {
    // the tour
    await tap('button.phone.tour-again'); await page.waitForSelector('#tour');
    await proven(`${at} tour step reachable`, () => reach('#tour [data-t="next"]'), cover, uncover);
    for (let i = 1; i <= 6; i++) {
      await frames();
      for (const part of ['.tour-card', '[data-t="next"]', '[data-t="skip"]']) { const f = await reach(`#tour ${part}`); await must(!f, `tour step ${i}: ${f}`, `tour-${i}`); }
      await must((await page.textContent('#tour .tour-n')) === `${i} of 6`, `tour step ${i} was not reached`, `tour-${i}`);
      await tap('#tour [data-t="next"]');
    }
    await must(!(await open('#tour')), 'Finish does not end the tour', 'tour-end');

    // the alerts
    await tap('#bell2'); await frames();
    const rows = await page.locator('#alerts button[data-card]').count();
    for (let i = 0; i < rows; i++) {
      if (!(await open('#alerts'))) { await tap('#bell2'); await frames(); }
      const row = page.locator('#alerts button[data-card]').nth(i);
      await row.scrollIntoViewIfNeeded(); const b = await row.boundingBox();
      await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); await frames();
      await must((await open('#pop')) && !(await open('#alerts')), `alert row ${i + 1} opens no card`, 'row');
      await tap('#pop .x'); await frames();
    }
    if (!(await open('#alerts'))) { await tap('#bell2'); await frames(); }
    await tap('#alerts .al-x'); await frames();
    await must(!(await open('#alerts')), 'Close does not shut the alerts', 'close');
    // a long list, so that there is something to scroll
    await page.evaluate(() => officeTake([...(window.officeEvents || []), ...Array.from({ length: 30 }, (_, i) => ({ id: `long-${i}`, type: 'stuck', text: `Simulated line ${i}`, who: 'Simulated', at: Date.now() - i * 60000 }))]));
    console.log(`${at}: ${rows} alert rows tapped`);

    // every sheet: a finger drawn down from its head shuts it
    const drag = async (selector, dy = 260) => {
      const b = await page.locator(selector).boundingBox(), x = b.x + b.width * 0.35, y = b.y + 24;
      await swipe(page, [x, y], [x, Math.min(y + dy, phone.height - 4)]); await frames();
    };
    const sheets = [
      ['alerts', '#alerts', '#alerts .al-x', () => tap('#bell2')],
      ['card', '#pop>div', '#pop .x', () => tap('#strip [data-list], .biz [data-list], main [data-card], [data-list]')],
      ['sky', '#skypop>div', '#skypop [data-s="shut"]', () => tap('button[data-sky]')],
      ['dashboard', '#rec', '#rec-x', () => tap('main.scroll [data-records], [data-records]')],
      ['tour', '#tour .tour-card', '#tour [data-t="skip"]', () => tap('button.phone.tour-again')],
    ];
    for (const [name, sheet, shut, show] of sheets) {
      try {
        await show(); await frames();
        if (!(await must(await open(sheet), `${name} does not open by a tap`, `${name}-open`))) continue;
        // the turn of the phone, with it open
        await page.setViewportSize({ width: phone.height, height: phone.width }); await page.waitForTimeout(700);
        let f = await reach(shut); await must(!f, `${name}, phone turned: ${f}`, `${name}-turned`);
        await page.setViewportSize(phone); await page.waitForTimeout(700);
        f = await reach(shut); await must(!f, `${name}, turned back: ${f}`, `${name}-back`);
        if (name === 'alerts') {
          await proven(`${at} ${name} reachable`, () => reach(shut), cover, uncover);
          const top = () => page.$eval('#alerts', (e) => e.scrollTop), b = await page.locator(sheet).boundingBox(), x = b.x + b.width / 2;
          await swipe(page, [x, b.y + b.height - 30], [x, b.y + 60]); await page.waitForTimeout(900);
          const down = await top(); await must(down > 0, 'the alerts do not scroll by a finger', 'scroll');
          await swipe(page, [x, b.y + 80], [x, b.y + 140]); await page.waitForTimeout(900);
          await must((await open(sheet)) && (await top()) < down, 'a swipe that scrolls the alerts back shuts them or does nothing', 'scroll-back');
          await page.$eval('#alerts', (e) => { e.scrollTop = 0; });
          await swipe(page, [x, b.y + 200], [x + 4, b.y + 60]); await page.waitForTimeout(900);
          await must(await open(sheet), 'an upward swipe shuts the alerts', 'up');
          await page.$eval('#alerts', (e) => { e.scrollTop = 0; });
        }
        await drag(sheet);
        // the check must see a sheet that stays: one put back after the swipe
        const stays = async () => (await open(sheet)) ? `${name} is not shut by a swipe down from its head` : '';
        const left = await stays();
        if (left) { wrong(`${at}: ${left}`, await picture(`${name}-swipe`)); await tap(shut); await frames(); }
      } catch (e) { wrong(`${at}: ${name}: ${e.message.split('\n')[0]}`, await picture(`${name}-error`)); await uncover(); }
    }
    // the swipe check, shown a sheet that no finger can shut
    await page.evaluate(() => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'position:fixed;inset:100px 20px;z-index:2000;background:#fff'; document.body.append(d); });
    await drag('#planted');
    if (await open('#planted')) console.log(`planted fault seen: ${at} a sheet that stays after a swipe`); else wrong('the swipe check did not see a sheet that stays');
    await uncover();
    if (errors.length) wrong(`${at}: page error: ${errors.join('; ')}`, await picture('error'));
  } catch (e) { wrong(`${at}: ${e.message.split('\n')[0]}`, await picture('stopped')); } finally { await o.close(); }
}

try { await Promise.all(PHONES.flatMap((p) => [walkOn(p), sheetsOf(p)])); } finally { await chrome.close(); }
