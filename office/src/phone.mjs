// The phone. Off until the person writes their computer's Tailscale name with `node bin/set.mjs <project> phone <name>`.
import { settings } from './store.mjs';
// a private Tailscale https name, with a port only if one was given; anything else is no name at all
export function phoneName(word) {
  const name = String(word || '').trim().toLowerCase().replace(/^https:\/\//, '').replace(/\/.*$/, '');
  return /^([a-z0-9-]+\.)+[a-z0-9-]+\.ts\.net(:\d{1,5})?$/.test(name) ? name : '';
}
export const phoneOf = (project) => phoneName(settings(project).phone);
// marks `tailscale serve` puts on what it carries in (it keeps the asked-for name as Host, which the sender chooses)
const MARKS = ['x-forwarded-for', 'x-forwarded-host', 'x-forwarded-proto', 'tailscale-funnel-request', 'tailscale-user-login'];
export const carried = (req) => MARKS.some((h) => req.headers[h] !== undefined);
// what a browser says of itself. It can be made to claim otherwise, so this only adds to what the second key already refuses
export const namesPhone = (req) => req.headers['sec-ch-ua-mobile'] === '?1' || /Android|iPhone|iPad/.test(req.headers['user-agent'] || '');
// One private network besides Tailscale (ZeroTier, WireGuard): this computer's address on it, in numbers, private ranges only.
// Never every address, a public one, a name or a port.
export function privateName(word) {
  if (typeof word !== 'string') return '';
  const at = word.trim(), n = at.split('.').map(Number);
  const written = /^((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/.test(at);
  return written && (n[0] === 10 || (n[0] === 172 && n[1] >= 16 && n[1] <= 31) || (n[0] === 192 && n[1] === 168)) ? at : '';
}
export const privateOf = (project) => privateName(settings(project).private);
// who asks and which devices are in: the computer's key, no phone, and neither the private network's listener nor carried in
export const atComputer = (full, via, away) => full && !via && !away;
