// The elevator, in a building of its own (the made-up company with everyone on one great floor): the floor list, the
// arrow buttons, the keys, the pull and the wheel. Every frame is looked at: no floor in view is empty for more than two
// frames, nothing that glides arrives in one step, and no click or key does nothing.
import path from 'node:path'; import fs from 'node:fs';
import { browser, open, wrong, OUT } from './company.mjs';

fs.mkdirSync(OUT, { recursive: true });
const chrome = await browser();
const o = await open(chrome, { size: 110, floor: 'Engineering' });
const { page, errors } = o;
const picture = async (name) => { const file = path.join(OUT, `lift-${name}.png`); await page.screenshot({ path: file }); return file; };
const slider = '#inside [role=slider]';
const value = async () => +(await page.locator(slider).getAttribute('aria-valuenow'));

try {
  const box = await page.locator('#scene .tower .storey').first().boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  if (!await page.waitForSelector('#inside:not([hidden]) .floorplate', { timeout: 8000 }).catch(() => null)) {
    wrong('a click on the building does not open it', await picture('closed')); throw new Error('the building did not open');
  }
  await page.waitForTimeout(1200);
  const floors = +(await page.locator(slider).getAttribute('aria-valuemax'));
  await page.evaluate(() => {
    const s = document.querySelector('#inside .tin-scroll'), log = globalThis.lift = { empty: 0, worst: 0, what: '', places: [] };
    const look = () => {
      const all = s.querySelector('.tin-all'), slot = parseFloat(all.querySelector('.tin-slot')?.style.height) || s.clientHeight;
      const n = +document.querySelector('#inside [role=slider]')?.getAttribute('aria-valuemax') || 0, gone = [];
      // every floor of which more than a strip is in view
      for (let at = Math.max(0, Math.floor((s.scrollTop + 8) / slot)); at < n && at * slot < s.scrollTop + s.clientHeight - 8; at++) if (!all.querySelector(`[data-at="${at}"] .floorplate`)) gone.push(n - at);
      log.empty = gone.length ? log.empty + 1 : 0;
      if (log.empty > log.worst) { log.worst = log.empty; log.what = `floor ${gone.join(' and ')}`; }
      if (log.places.at(-1) !== Math.round(s.scrollTop)) log.places.push(Math.round(s.scrollTop));
      requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
  const settle = async () => { // until the floors have stood still for a third of a second
    for (let last = -1, same = 0, n = 0; same < 3 && n < 60; n++) {
      await page.waitForTimeout(110);
      const now = await page.evaluate(() => document.querySelector('#inside .tin-scroll').scrollTop + (document.querySelector('#inside.flying') ? 0.5 : 0));
      same = now === last && Number.isInteger(now) ? same + 1 : 0; last = now;
    }
  };
  // glides: a way that is shown, so that arriving in one step is a fault
  let did = 0;
  const act = async (what, how, { to, glides = true } = {}) => {
    const from = await value();
    await page.evaluate(() => { lift.places = [Math.round(document.querySelector('#inside .tin-scroll').scrollTop)]; lift.worst = 0; });
    await how(); await settle(); did++;
    const at = await value(), seen = await page.evaluate(() => lift);
    const slug = what.replace(/\W+/g, '-');
    if (at === from && to !== from) wrong(`${what} does nothing (stays on floor ${from})`, await picture(slug));
    else if (to !== undefined && at !== to) wrong(`${what} lands on floor ${at}, not ${to}`, await picture(slug));
    else if (glides && at !== from && seen.places.length < 4) wrong(`${what} jumps to floor ${at} without riding there`, await picture(slug));
    if (seen.worst > 2) wrong(`${what} shows ${seen.what} empty for ${seen.worst} frames`, await picture(slug));
  };
  const click = (s) => () => page.locator(s).click({ timeout: 5000 }).catch((e) => wrong(`${s} cannot be clicked: ${e.message.split('\n')[0]}`));
  const key = (k) => () => page.keyboard.press(k);
  const hold = (k, ms) => async () => { await page.keyboard.down(k); await page.waitForTimeout(ms); await page.keyboard.up(k); };
  const holdOn = (s, ms) => async () => { const b = await page.locator(s).boundingBox(); await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2); await page.mouse.down(); await page.waitForTimeout(ms); await page.mouse.up(); };
  const pull = (dy) => async () => { const b = await page.locator(slider).boundingBox(), x = b.x + b.width / 2, y = b.y + b.height / 2; await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x, y + dy, { steps: 20 }); await page.mouse.up(); };
  const wheel = (dy) => async () => { await page.mouse.move(700, 500); await page.mouse.wheel(0, dy); };

  await act('the floor list, to floor 1', click('#inside nav [data-floor="0"]'), { to: 1 });
  await act('the floor list, to the top', click(`#inside nav [data-floor="${floors - 1}"]`), { to: floors });
  await act('the down button', click('#inside .tin-down'), { to: floors - 1 });
  await act('the up button', click('#inside .tin-up'), { to: floors });
  await act('End', key('End'), { to: 1 });
  await act('ArrowUp', key('ArrowUp'), { to: 2 });
  await act('ArrowDown', key('ArrowDown'), { to: 1 });
  await act('PageUp', key('PageUp'), { to: 2 });
  await act('PageDown', key('PageDown'), { to: 1 });
  await act('Home', key('Home'), { to: floors });
  await act('ArrowDown held', hold('ArrowDown', 1500));
  await act('ArrowUp held', hold('ArrowUp', 1500));
  await act('the down button held', holdOn('#inside .tin-down', 1500));
  await act('the up button held', holdOn('#inside .tin-up', 1500));
  await act('End again', key('End'), { to: 1 });
  await act('the car pulled up', pull(-360));
  await act('the car pulled down', pull(360));
  await act('Home again', key('Home'), { to: floors });
  // a wheel is the page's own scrolling: it moves as far as it is told at once
  await act('the wheel, down', wheel(900), { glides: false });
  await act('the wheel, to the bottom', wheel(20000), { to: 1, glides: false });
  await act('the wheel, to the top', wheel(-20000), { to: floors, glides: false });
  await act('Back and the building again', async () => {
    await page.locator('#inside .tin-back').click();
    if (await page.locator('#inside:not([hidden])').count()) wrong('Back does not close the building', await picture('back'));
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await page.waitForSelector('#inside:not([hidden]) .floorplate', { timeout: 8000 }).catch(async () => wrong('the building does not open a second time', await picture('again')));
  }, { to: floors, glides: false });
  console.log(`${did} things done in a building of ${floors} floors`);
  if (errors.length) wrong(`page error: ${errors.join('; ')}`, await picture('error'));
} finally { await o.close(); await chrome.close(); }
