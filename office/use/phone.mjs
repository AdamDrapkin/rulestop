// The owner's walk on a phone: touch only, two phones, the made-up company of 26 with one great floor, so that its
// building has a lift. No part may use the mouse or the keyboard.
import { browser, open, wrong } from './company.mjs';
export { browser, wrong };
export const PHONES = [{ width: 390, height: 844 }, { width: 430, height: 932 }];
export const openPhone = (chrome, phone, more = {}) => open(chrome, { width: phone.width, size: 26, floor: 'Engineering', ...more, more: { viewport: { ...phone }, hasTouch: true, isMobile: true, ...more.more } });
// one finger, from one point to another, as the engine itself receives it (so the page scrolls and pointer events fire)
export async function swipe(page, from, to, { steps = 12, hold = 0, ms = 16 } = {}) {
  const cdp = await page.context().newCDPSession(page), send = (type, p) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: p ? [{ x: p[0], y: p[1] }] : [] });
  await send('touchStart', from);
  if (hold) await page.waitForTimeout(hold);
  for (let i = 1; i <= steps; i++) { await send('touchMove', [from[0] + (to[0] - from[0]) * i / steps, from[1] + (to[1] - from[1]) * i / steps]); await page.waitForTimeout(ms); }
  await send('touchEnd');
  await cdp.detach();
}
// A check is believed only after it has seen a fault put there on purpose. check() returns what is wrong, or ''.
export async function proven(name, check, plant, unplant) {
  await plant();
  const saw = await check();
  await unplant();
  if (!saw) wrong(`the check "${name}" did not see the planted fault, so it proves nothing`);
  else console.log(`planted fault seen: ${name}`);
  const now = await check();
  if (now) wrong(`${name}: ${now}`);
  return !!saw && !now;
}
