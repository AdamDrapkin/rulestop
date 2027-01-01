// The elevator at both phones, touch only: the building is opened by a tap, the car pulled by a finger, the floor list and
// the arrows tapped and held, the floors scrolled, and the phone turned with the building open and closed. Every frame is
// looked at as in part-lift.mjs, and every check is first shown a fault put there on purpose.
import path from 'node:path'; import fs from 'node:fs';
import { OUT } from './company.mjs';
import { browser, wrong, PHONES, openPhone, swipe, proven } from './phone.mjs';

fs.mkdirSync(OUT, { recursive: true });
const chrome = await browser();
const slider = '#inside [role=slider]', shut = '#inside:not([hidden]) .floorplate';

async function walk(phone) {
  const w = phone.width, o = await openPhone(chrome, phone), { page, errors } = o;
  const picture = async (name) => { const file = path.join(OUT, `phone-lift-${w}-${name.replace(/\W+/g, '-')}.png`); await page.screenshot({ path: file }); return file; };
  const say = async (what, slug) => wrong(`${w}: ${what}`, await picture(slug));
  const value = async () => +(await page.locator(slider).getAttribute('aria-valuenow'));
  const middle = async (s) => { const b = await page.locator(s).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };
  const tap = (s) => async () => { const [x, y] = await middle(s); await page.touchscreen.tap(x, y); };
  const holdOn = (s, ms) => async () => { const p = await middle(s); await swipe(page, p, p, { steps: 1, hold: ms }); };
  const tower = async () => {
    // a phone shows the floor small: the first tap opens it full screen, the next one is on the building
    const full = await page.evaluate(() => { const b = document.querySelector('#scene .tower .storey').getBoundingClientRect(); return !!document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2)?.closest('#toFloor'); });
    if (full) { await tap('#scene .tower .storey >> nth=0')(); await page.waitForTimeout(900); }
    const b = await page.locator('#scene .tower .storey').first().boundingBox(); await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); };
  const enter = async () => { await tower(); return page.waitForSelector(shut, { timeout: 8000 }).then(() => true, () => false); };
  const settle = async () => { // until the floors have stood still for a third of a second
    for (let last = -1, same = 0, n = 0; same < 3 && n < 60; n++) {
      await page.waitForTimeout(110);
      const now = await page.evaluate(() => document.querySelector('#inside .tin-scroll').scrollTop + (document.querySelector('#inside.flying') ? 0.5 : 0));
      same = now === last && Number.isInteger(now) ? same + 1 : 0; last = now;
    }
  };
  // what is wrong with one thing done, or ''
  const done = async (how, { to, glides = true } = {}) => {
    const from = await value();
    await page.evaluate(() => { lift.places = [Math.round(document.querySelector('#inside .tin-scroll').scrollTop)]; lift.worst = 0; });
    await how(); await settle();
    const at = await value(), seen = await page.evaluate(() => lift);
    if (seen.worst > 2) return `shows ${seen.what} empty for ${seen.worst} frames`;
    if (at === from && to !== from) return `does nothing (stays on floor ${from})`;
    if (to !== undefined && at !== to) return `lands on floor ${at}, not ${to}`;
    if (glides && at !== from && seen.places.length < 4) return `jumps to floor ${at} without riding there`;
    return '';
  };
  let did = 0;
  const act = async (what, how, opts) => { did++; const bad = await done(how, opts); if (bad) await say(`${what} ${bad}`, what); };

  try {
    if (!await enter()) { await say('a tap on the building does not open it', 'closed'); return; }
    await page.waitForTimeout(1200);
    const floors = +(await page.locator(slider).getAttribute('aria-valuemax'));
    await page.evaluate(() => {
      const s = document.querySelector('#inside .tin-scroll'), log = globalThis.lift = { empty: 0, worst: 0, what: '', places: [] };
      const look = () => {
        const all = s.querySelector('.tin-all'), slot = parseFloat(all.querySelector('.tin-slot')?.style.height) || s.clientHeight;
        const n = +document.querySelector('#inside [role=slider]')?.getAttribute('aria-valuemax') || 0, gone = [];
        for (let at = Math.max(0, Math.floor((s.scrollTop + 8) / slot)); !document.querySelector('#inside[hidden]') && at < n && at * slot < s.scrollTop + s.clientHeight - 8; at++) if (!all.querySelector(`[data-at="${at}"] .floorplate`)) gone.push(n - at);
        log.empty = gone.length ? log.empty + 1 : 0;
        if (log.empty > log.worst) { log.worst = log.empty; log.what = `floor ${gone.join(' and ')}`; }
        if (log.places.at(-1) !== Math.round(s.scrollTop)) log.places.push(Math.round(s.scrollTop));
        requestAnimationFrame(look);
      };
      requestAnimationFrame(look);
    });
    const button = (f) => `#inside nav [data-floor="${f - 1}"]`;
    // the floor list is a row that a finger scrolls
    const listTo = async (f) => {
      for (let n = 0; n < 8; n++) {
        const [b, l] = await Promise.all([page.locator(button(f)).boundingBox(), page.locator('#inside nav').boundingBox()]);
        if (b.x >= l.x - 1 && b.x + b.width <= l.x + l.width + 1 && b.y >= l.y - 1 && b.y + b.height <= l.y + l.height + 1) return;
        const y = l.y + l.height / 2, right = b.x > l.x;
        await swipe(page, [l.x + l.width * (right ? 0.8 : 0.2), y], [l.x + l.width * (right ? 0.2 : 0.8), y]);
        await page.waitForTimeout(500);
      }
    };
    const list = (f) => async () => { await listTo(f); await tap(button(f))(); };
    const flick = (dy) => async () => { // a finger on the floors, beside the car
      const b = await page.locator('#inside .tin-scroll').boundingBox(), x = b.x + b.width * 0.7, y = b.y + b.height / 2;
      await swipe(page, [x, y - dy / 2], [x, y + dy / 2]);
    };
    const pull = (dy) => async () => { const [x, y] = await middle(slider); await swipe(page, [x, y], [x, y + dy], { steps: 20 }); };

    // the checks of a thing done, each shown its fault
    const plantIn = (code) => () => page.evaluate(code);
    const opts = {};
    const from = await value(), other = from > 1 ? '#inside .tin-down' : '#inside .tin-up';
    const how = tap(other);
    const back = async () => { await page.evaluate(([f]) => { const s = document.querySelector('#inside .tin-scroll'), p = parseFloat(s.querySelector('.tin-slot').style.height); s.scrollTop = (+document.querySelector('#inside [role=slider]').getAttribute('aria-valuemax') - f) * p; }, [from]); await settle(); };
    // does nothing: something lies over the arrows
    await proven(`${w}: a tap that does nothing`, () => done(how, opts),
      plantIn(() => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'position:fixed;inset:auto 0 0 auto;width:120px;height:160px;z-index:99'; document.querySelector('#inside').append(d); }),
      async () => { await page.evaluate(() => document.querySelector('#planted').remove()); await back(); });
    await back();
    await proven(`${w}: an arrival in one step`, async () => done(how, opts),
      plantIn(() => { const s = document.querySelector('#inside .tin-scroll'); s.scrollTo = (a) => { s.scrollTop = a.top; }; }),
      async () => { await page.evaluate(() => { delete document.querySelector('#inside .tin-scroll').scrollTo; }); await back(); });
    await back();
    await proven(`${w}: a floor left empty`, async () => done(how, opts),
      plantIn(() => { const s = document.createElement('style'); s.id = 'planted'; document.head.append(s); globalThis.strip = setInterval(() => document.querySelectorAll('#inside .floorplate').forEach((e) => e.setAttribute('class', 'gone')), 4); }),
      async () => { await page.evaluate(() => { clearInterval(strip); document.querySelector('#planted').remove(); document.querySelectorAll('#inside .gone').forEach((e) => e.setAttribute('class', 'floorplate')); }); await back(); });

    // lands elsewhere than asked: the up button on the top floor, made to go down
    await proven(`${w}: a landing on the wrong floor`, () => done(tap('#inside .tin-up'), { to: floors, glides: false }),
      plantIn(() => { const s = document.querySelector('#inside .tin-scroll'); s.scrollTo = () => { s.scrollTop = parseFloat(s.querySelector('.tin-slot').style.height); }; }),
      async () => { await page.evaluate(() => { const s = document.querySelector('#inside .tin-scroll'); delete s.scrollTo; s.scrollTop = 0; }); await settle(); });
    await act('the floor list, to floor 1', list(1), { to: 1 });
    await act('the floor list, to the top', list(floors), { to: floors });
    await act('the down button', tap('#inside .tin-down'), { to: floors - 1 });
    await act('the up button', tap('#inside .tin-up'), { to: floors });
    await act('the down button held', holdOn('#inside .tin-down', 1500));
    await act('the up button held', holdOn('#inside .tin-up', 1500), { to: floors });
    // a long press on a list button may be a tap or nothing, but must leave a floor standing whole
    await listTo(1);
    did++;
    const held = await done(holdOn(button(1), 900));
    if (held && !/does nothing/.test(held)) await say(`a floor of the list held ${held}`, 'list-held');
    await act('the floor list again, to the top', list(floors), { to: floors });
    await act('the car pulled down', pull(360));
    await act('the car pulled up', pull(-360), { to: floors });
    await act('the floors pushed up by a finger', flick(-300));
    await act('the floors drawn down by a finger', flick(300));
    const stairs = await page.locator('#inside .stairs').count();
    console.log(`${w}: ${stairs ? `${stairs} stairs drawn inside` : 'no stairs drawn inside'}`);

    // turning
    const wide = { width: phone.height, height: phone.width };
    const turn = async (to) => { await page.setViewportSize(to); await page.waitForTimeout(900); };
    const checks = {
      'sideways scrolling': () => page.evaluate(() => [...[document.scrollingElement], ...document.querySelectorAll('#inside:not([hidden]), #inside:not([hidden]) .tin-main, #inside:not([hidden]) .tin-scroll')]
        .filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => `${e.id || e.className || e.tagName} is ${e.scrollWidth} wide in ${e.clientWidth}`).join(', ')),
      'a control off screen or covered': () => page.evaluate(() => ['.tin-back', 'h2', '.tin-up', '.tin-down', 'nav [aria-current=true]', '[role=slider]'].map((s) => {
        const e = document.querySelector(`#inside ${s}`), r = e.getBoundingClientRect(), c = s === '[role=slider]' ? document.querySelector('#inside .tin-scroll').getBoundingClientRect() : { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
        // the car rides with its floor: it need only be in reach, not whole
        if (s !== '[role=slider]' && (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1)) return `${s} is cut off`;
        const x = (Math.max(r.left, c.left) + Math.min(r.right, c.right)) / 2, y = (Math.max(r.top, c.top) + Math.min(r.bottom, c.bottom)) / 2, hit = document.elementFromPoint(x, y);
        return r.right <= c.left || r.left >= c.right || r.bottom <= c.top || r.top >= c.bottom ? `${s} is off screen` : hit === e || e.contains(hit) ? '' : `${s} is covered`;
      }).filter(Boolean).join(', ')),
      'a floor cut off at the side': () => page.evaluate(() => { const r = document.querySelector('#inside [data-at] .floorplate').getBoundingClientRect(); return r.left < -1 || r.right > innerWidth + 1 ? `the floor spans ${Math.round(r.left)} to ${Math.round(r.right)} of ${innerWidth}` : ''; }),
    };
    const stands = (f) => async () => page.evaluate((f) => {
      const c = document.querySelector('#inside [role=slider]'), s = document.querySelector('#inside .tin-scroll'), n = +c.getAttribute('aria-valuemax');
      const slot = s.querySelector(`[data-at="${n - f}"]`), off = slot ? Math.round(slot.getBoundingClientRect().top - s.getBoundingClientRect().top) : null;
      return +c.getAttribute('aria-valuenow') !== f ? `floor ${c.getAttribute('aria-valuenow')} is marked, not ${f}` : off === null || Math.abs(off) > 2 ? `floor ${f} stands ${off} px from the top` : '';
    }, f);
    const plants = {
      'sideways scrolling': () => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'width:2000px;height:2px'; document.querySelector('#inside .tin-all').append(d); },
      'a control off screen or covered': () => { document.querySelector('#inside .tin-up').style.transform = 'translateX(600px)'; },
      'a floor cut off at the side': () => { document.querySelectorAll('#inside .floorplate').forEach((e) => { e.style.transform = 'translateX(2000px)'; }); },
    };
    const clear = () => page.evaluate(() => { document.querySelector('#planted')?.remove(); document.querySelectorAll('#inside .tin-up, #inside .floorplate').forEach((e) => { e.style.transform = ''; }); });
    for (const [name, check] of Object.entries(checks)) await proven(`${w}: ${name}`, check, plantIn(plants[name]), clear);
    const cover = () => { const b = document.querySelector('#inside .tin-back').getBoundingClientRect(), d = document.createElement('div'); d.id = 'planted'; d.style.cssText = `position:fixed;z-index:99;left:${b.left}px;top:${b.top}px;width:${b.width}px;height:${b.height}px`; document.querySelector('#inside').append(d); };
    await proven(`${w}: a control under something else`, checks['a control off screen or covered'], plantIn(cover), clear);
    let at = await value();
    await proven(`${w}: another floor shown`, stands(at), async () => { await page.evaluate(() => { document.querySelector('#inside .tin-scroll').scrollTop += 200; }); await settle(); },
      async () => { await back(); at = await value(); });

    for (const f of [2, floors, 1]) {
      await act(`the floor list, to floor ${f} before turning`, list(f), { to: f });
      for (const [how2, size] of [['landscape', wide], ['upright again', phone]]) {
        await turn(size); await settle();
        for (const [name, check] of [...Object.entries(checks), ['another floor shown', stands(f)]]) { const bad = await check(); if (bad) await say(`turned ${how2} on floor ${f}: ${name}: ${bad}`, `${how2}-${f}-${name}`); }
      }
    }
    await turn(wide); await settle();
    await picture('landscape');
    await act('the up button, on its side', tap('#inside .tin-up'), { to: 2 });
    await act('the down button, on its side', tap('#inside .tin-down'), { to: 1 });
    await act('the floor list, on its side', list(floors), { to: floors });
    await turn(phone); await settle();

    const out = async () => { await tap('#inside .tin-back')(); await page.waitForTimeout(400); return (await page.locator('#inside:not([hidden])').count()) ? 'Back does not close the building' : ''; };
    // Back: covered, it must be told that the building stays open
    await proven(`${w}: Back does not close`, out, plantIn(cover), clear);
    let bad = '';
    if (!await page.locator('#inside[hidden]').count()) await say('the building is still open after Back', 'back');
    // closed: turned and back, nothing sideways and the building opens by a tap in both
    const sideways = checks['sideways scrolling'];
    await proven(`${w}: sideways scrolling, building closed`, sideways, plantIn(() => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'position:absolute;left:0;top:0;width:2000px;height:2px'; document.body.append(d); document.documentElement.style.overflow = 'auto'; document.body.style.overflow = 'auto'; }),
      () => page.evaluate(() => { document.querySelector('#planted').remove(); document.documentElement.style.overflow = ''; document.body.style.overflow = ''; }));
    const blind = async () => (await enter()) ? '' : 'a tap on the building does not open it';
    await proven(`${w}: a building that does not open`, async () => { await tower(); await page.waitForTimeout(600); const bad = (await page.locator(shut).count()) ? '' : 'does not open'; return bad; },
      plantIn(() => { const d = document.createElement('div'); d.id = 'planted'; d.style.cssText = 'position:fixed;inset:0;z-index:99'; document.body.append(d); }),
      () => page.evaluate(() => document.querySelector('#planted').remove()));
    if (await page.locator('#inside:not([hidden])').count()) await out();
    for (const [how2, size] of [['landscape', wide], ['upright again', phone]]) {
      await turn(size);
      bad = await sideways(); if (bad) await say(`closed, turned ${how2}: sideways scrolling: ${bad}`, `closed-${how2}`);
      bad = await blind(); if (bad) await say(`closed, turned ${how2}: ${bad}`, `closed-${how2}-tap`);
      else { bad = await out(); if (bad) await say(bad, 'back'); }
    }
    const real = errors.splice(0);
    await proven(`${w}: a page error`, async () => errors.join('; '), async () => { await page.evaluate(() => reportError(new Error('planted'))); await page.waitForTimeout(200); }, () => { errors.length = 0; });
    errors.push(...real);
    console.log(`${w}: ${did} things done in a building of ${floors} floors`);
    if (errors.length) await say(`page error: ${errors.join('; ')}`, 'error');
  } finally { await o.close(); }
}

try { await Promise.all(PHONES.map((p) => walk(p).catch((e) => wrong(`${p.width}: the walk broke off: ${e.message.split('\n')[0]}`)))); } finally { await chrome.close(); }
