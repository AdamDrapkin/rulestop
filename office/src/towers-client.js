// In the browser: a building opens into its floors; growing is told once; the lift moves when someone
// comes or goes. It reads what the drawing carries (data-inside) and asks the server for nothing.
import { floorPlate, PLATE, FLOOR_PITCH } from './tower-inside.mjs';
import { startRide } from './towers-ride.js';
import { ownerFigure } from './owner-figure.mjs';
import { CLIPS } from './people.mjs';
import { PER_FLOOR, DEFS, esc, rugPoints, drawnLifts } from './tower.mjs';
import { startLifts, figure } from './lifts-client.js';
import { proj } from './tower.mjs';

const $ = (s, at = document) => at.querySelector(s);
const floorBox = $('#floor');
const calm = matchMedia('(prefers-reduced-motion:reduce)');
const WIDTH = PLATE * 60 + 130, HEIGHT = FLOOR_PITCH; // one floor's own box, in drawing units
const ownersFigure = () => ownerFigure(data.owner);

const css = document.createElement('style');
css.textContent = `#inside{position:fixed;inset:0;z-index:15;display:flex;flex-direction:column;background:linear-gradient(var(--sky0,#315f97),var(--sky1,#567099));color:#fff;font-family:var(--san,system-ui)}
#inside[hidden]{display:none}#inside header{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;padding:12px 16px}#inside h2{margin:0;font-size:22px}#inside header span{opacity:.85}
#inside button{font:600 15px var(--san,system-ui);min-height:44px;min-width:44px;border-radius:22px;color:inherit;cursor:pointer;padding:0 14px}
html[data-sky=light]:not([data-glass=solid]) #inside{color:#151936}
#inside .tin-main{flex:1;min-height:0;display:flex;gap:12px;padding:0 12px 12px}
#inside nav{flex:none;width:150px;overflow:auto;border-radius:18px;padding:8px}
#inside nav button{display:flex;align-items:center;gap:8px;width:100%;border:0;border-radius:12px;background:none;padding:0 8px;font-weight:500}#inside nav button b{width:28px;text-align:left;font-size:17px}
#inside nav button[aria-current=true]{background:rgb(255 255 255/.24)}#inside u{text-decoration:none;font-size:12px;font-weight:700;border-radius:9px;padding:1px 7px;background:#FFD27A;color:#1E1B16}#inside u.stop{background:#DDE0E8}
#inside .tin-scroll{flex:1;min-width:0;overflow:auto;position:relative;display:block}#inside .tin-all{position:relative;margin:0 auto}
#inside .tin-slot{position:absolute;left:0;width:100%}#inside .tin-slot svg{display:block;width:100%;height:100%;overflow:visible}
#inside .lt-l{fill:var(--lt-l,transparent)}#inside .lt-r{fill:var(--lt-r,transparent)}#inside .lt-t{fill:var(--lt-t,transparent)}#inside .lt-f{fill:transparent}#inside .lt-l,#inside .lt-r,#inside .lt-t,#inside .lt-f{pointer-events:none;stroke:none}
#inside .agent{cursor:pointer}#inside .agent:focus{outline:none}#inside .agent:focus-visible{filter:drop-shadow(0 0 4px #F6BD4B)}
#inside .car,#inside .doors.open{display:none}
#inside .car-here [data-lift="0"]:not(.car-away) .car,#inside .car-here [data-lift="0"]:not(.car-away) .doors.open,#inside .liftshaft.car-at .car,#inside .liftshaft.car-open .doors.open{display:inline}
#inside .car-here [data-lift="0"]:not(.car-away) .doors.shut,#inside .liftshaft.car-open .doors.shut{display:none}
#inside .rider,#inside .riding .doors.open{display:none}#inside .riding .doors.shut{display:inline}
@media (max-width:700px){#inside .tin-main{flex-direction:column;padding:0 8px 8px}#inside nav{width:auto;display:flex;gap:4px;overflow:auto hidden;padding:6px}#inside nav button{width:auto;flex:none}}`;
document.head.append(css);

const root = document.createElement('div');
root.id = 'inside';
root.hidden = true;
root.setAttribute('role', 'dialog');
root.innerHTML = '<header><button type="button" class="tin-back bar">&#8592; Back</button><h2></h2><span></span></header><div class="tin-main"><nav class="glass" aria-label="Floors"></nav><div class="tin-scroll" tabindex="0" aria-label="The floors, the highest first"><div class="tin-all"></div></div></div>';
document.body.append(root);
const scroller = $('.tin-scroll', root), all = $('.tin-all', root), list = $('nav', root);

let open = null, data = null, raw = '', here = 0, pitch = 500, width = 760;
const towerOf = (id) => [...floorBox.querySelectorAll('.tower')].find((t) => t.dataset.tower === id);
const floorsNow = () => data.floors;
const peopleOn = (f) => data.members.slice(f * PER_FLOOR, (f + 1) * PER_FLOOR);

// only the floors on the screen are drawn, and one more on each side
function paint() {
  const n = floorsNow(), from = Math.max(0, Math.floor(scroller.scrollTop / pitch) - 1), to = Math.min(n - 1, Math.ceil((scroller.scrollTop + scroller.clientHeight) / pitch));
  for (const slot of [...all.children]) if (+slot.dataset.at < from || +slot.dataset.at > to) slot.remove();
  let added = false;
  for (let at = from; at <= to; at++) {
    if (all.querySelector(`[data-at="${at}"]`)) continue;
    const f = n - 1 - at, slot = document.createElement('div');
    slot.className = 'tin-slot';
    slot.dataset.at = at;
    slot.style.top = `${at * pitch}px`;
    slot.style.height = `${pitch}px`;
    slot.innerHTML = `<svg viewBox="${-WIDTH / 2 - 40} -104 ${WIDTH} ${HEIGHT}" role="group" aria-label="Floor ${f + 1}">${floorPlate({ number: f + 1, people: peopleOn(f), first: f * PER_FLOOR + 1, color: data.color, night: data.night, figure: ownersFigure(), head: data.head, lifts: drawnLifts(n) || 1 })}</svg>`;
    all.append(slot);
    grow(slot, `${open}:${f}`);
    added = true;
  }
  if (added) lifts?.repaint();
}

function mark() {
  const n = floorsNow();
  here = Math.max(0, Math.min(n - 1, n - 1 - Math.round(scroller.scrollTop / pitch)));
  for (const b of list.children) b.setAttribute?.('aria-current', String(+b.dataset.floor === here));
  list.querySelector('[aria-current=true]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  park();
  lift.place();
}
// the car stands at the floor in view; arriving, it comes from the side it was on
let parked = null;
function park() {
  for (const slot of all.children) slot.classList.toggle('car-here', !lift.flying && floorsNow() - 1 - slot.dataset.at === here);
  if (parked !== null && parked !== here && !lift.flying) ride(here > parked);
  parked = here;
}
// the car arrives with its doors shut, they open, and whoever came with it steps out
function ride(up, someone = false) {
  const slot = all.querySelector('.car-here');
  if (!slot || calm.matches) return;
  slot.classList.add('riding');
  liftTold('start');
  const trip = slot.querySelector('.car').animate([{ transform: `translateY(${up ? 90 : -90}px)` }, { transform: 'translateY(0)' }], { duration: 700, easing: 'ease-in-out' });
  trip.finished.then(() => {
    slot.classList.remove('riding');
    if (!lift.flying) liftTold('arrive');
    if (!someone) return;
    const rider = slot.querySelector('.rider');
    rider.style.display = 'inline';
    rider.animate([{ transform: 'translate(14px,-22px)', opacity: 0 }, { opacity: 1, offset: 0.25 }, { transform: 'translate(-22px,14px)', opacity: 1, offset: 0.8 }, { transform: 'translate(-30px,18px)', opacity: 0 }], { duration: 1500, easing: 'linear' }).finished.then(() => { rider.style.display = ''; });
  }, () => { slot.classList.remove('riding'); if (!lift.flying) liftTold('stop'); });
}
const liftTold = (phase) => document.dispatchEvent(new CustomEvent('office:lift', { detail: { phase } }));
// a carpet that was drawn before at another size grows or shrinks to the new one; with less motion it is just there
const rugs = new Map();
function grow(at, key) {
  const el = at.querySelector('.rug');
  if (!el) { rugs.delete(key); return; }
  const to = el.dataset.rug.split(',').map(Number), was = rugs.get(key), [x, y, z] = el.dataset.at.split(',').map(Number);
  rugs.set(key, to);
  if (!was || calm.matches || String(was) === String(to)) return;
  const from = performance.now(), draw = (r) => el.setAttribute('points', rugPoints(r, x, y, z).join(' '));
  const step = (now) => { const k = Math.max(0, Math.min(1, (now - from) / 700)), s = k * k * (3 - 2 * k); draw(to.map((v, i) => was[i] + (v - was[i]) * s)); if (k < 1 && el.isConnected) requestAnimationFrame(step); };
  draw(was);
  requestAnimationFrame(step);
}

// inside, each shaft shows its car where it is; the first is also the owner's own, standing by at the floor in view
function insideCars(id, cars, office) {
  if (id !== open) return;
  const n = floorsNow();
  for (const slot of all.children) {
    const f = n - 1 - slot.dataset.at;
    for (const shaft of slot.querySelectorAll('.liftshaft')) {
      const car = cars[+shaft.dataset.lift], at = !!car?.busy && Math.round(car.floor) === f;
      shaft.classList.toggle('car-away', !!car?.busy && !at);
      shaft.classList.toggle('car-at', at);
      shaft.classList.toggle('car-open', at && !!car.doors);
      // those who ride stand in the car
      const box = shaft.querySelector('.car'), who = at ? car.ids.slice(0, 4) : [];
      let riders = box.querySelector('.riders');
      if (!riders) { riders = document.createElementNS('http://www.w3.org/2000/svg', 'g'); riders.setAttribute('class', 'riders'); box.append(riders); }
      if (riders.dataset.who === who.join()) continue;
      const [u, v] = shaft.dataset.at.split(',').map(Number);
      riders.dataset.who = who.join();
      riders.innerHTML = who.map((k, i) => { const [x, y] = proj(u + 0.75, v + 0.5 + (i + 0.5) * 1.4 / who.length, 6); return `<g transform="translate(${x},${y}) scale(.85)">${figure(office.looks.get(k))}</g>`; }).join('');
    }
    for (const a of slot.querySelectorAll('.agent')) a.style.visibility = office.gone.has(a.dataset.card.slice(2)) ? 'hidden' : '';
  }
}
let lifts = null;
const lift = startRide({
  root, scroller, all, calm, svg: (inner) => `<svg viewBox="${-WIDTH / 2 - 40} -104 ${WIDTH} ${HEIGHT}" aria-hidden="true">${inner}</svg>`,
  view: () => ({ n: floorsNow(), here, pitch, width, scale: width / WIDTH, x0: -WIDTH / 2 - 40, y0: -104, figure: ownersFigure() }),
  go: (f) => go(f), seen: () => { paint(); mark(); },
});
const go = (f) => { lift.give(); scroller.scrollTo({ top: (floorsNow() - 1 - Math.max(0, Math.min(floorsNow() - 1, f))) * pitch, behavior: calm.matches ? 'auto' : 'smooth' }); };

// keep: the floor to stand at when the floors change size under it (the screen was turned or resized)
function fill(keep) {
  const n = floorsNow();
  $('h2', root).textContent = data.name;
  $('header span', root).textContent = `${data.members.length} people, ${n} ${n === 1 ? 'floor' : 'floors'}`;
  root.setAttribute('aria-label', `Inside ${data.name}`);
  width = Math.max(300, Math.min(900, scroller.clientWidth)); // never wider than the screen
  pitch = Math.round(width * HEIGHT / WIDTH);
  all.style.width = `${width}px`;
  // room below the lowest floor, so that it too can stand at the top and be the one marked
  all.style.height = `${n * pitch + Math.max(0, scroller.clientHeight - pitch)}px`;
  list.innerHTML = Array.from({ length: n }, (_, i) => n - 1 - i).map((f) => {
    const on = peopleOn(f), want = on.filter((a) => a.sign === 'need').length, stop = on.filter((a) => a.sign && a.sign !== 'need' && a.sign !== 'done').length;
    return `<button type="button" data-floor="${f}" aria-label="${esc(`Floor ${f + 1}, ${on.length} people${want ? `, ${want} need you` : ''}${stop ? `, ${stop} stopped` : ''}`)}"><b>${f + 1}</b>${on.length}${want ? `<u>${want}</u>` : ''}${stop ? `<u class="stop">${stop}</u>` : ''}</button>`;
  }).join('');
  // a person the keyboard is on stays the one it is on
  const had = all.contains(document.activeElement) ? document.activeElement.dataset.card : null;
  lift.stop();
  all.replaceChildren();
  if (keep !== undefined) { scroller.scrollTop = (n - 1 - keep) * pitch; lift.stand(); }
  mark();
  paint();
  park();
  lift.place();
  if (had) all.querySelector(`[data-card="${CSS.escape(had)}"]`)?.focus({ preventScroll: true });
}

function show(id) {
  const t = towerOf(id);
  if (!t?.dataset.inside) return;
  open = id;
  raw = t.dataset.inside;
  data = JSON.parse(raw);
  if (!$('#towerdefs')) document.body.insertAdjacentHTML('beforeend', `<svg id="towerdefs" width="0" height="0" style="position:absolute" aria-hidden="true"><defs>${DEFS}${document.querySelector('#scene #rt') ? '' : CLIPS}</defs></svg>`);
  root.hidden = false;
  parked = null;
  fill();
  const wants = data.members.findIndex((a) => a.sign === 'need');
  scroller.scrollTop = wants < 0 ? 0 : (floorsNow() - 1 - Math.floor(wants / PER_FLOOR)) * pitch;
  lift.stand();
  paint();
  mark();
  $('.tin-back', root).focus();
}

function close() {
  lift.stop();
  root.hidden = true;
  all.replaceChildren();
  towerOf(open)?.focus({ preventScroll: true });
  open = null;
}

// floors are drawn at once, before the screen shows where it has got to; the list follows a frame later
let waiting = 0;
scroller.addEventListener('scroll', () => { if (!open) return; paint(); waiting ||= requestAnimationFrame(() => { waiting = 0; if (open) mark(); }); });
list.addEventListener('click', (e) => { const b = e.target.closest('[data-floor]'); if (b) go(+b.dataset.floor); });
$('.tin-back', root).addEventListener('click', close);
document.addEventListener('click', (e) => { const b = e.target.closest('[data-enter]'); if (b) show(b.dataset.enter); });
floorBox.addEventListener('click', (e) => { const t = e.target.closest('.tower'); if (t) show(t.dataset.tower); });
// before the page's own keys: an open person card closes first, the building after it
addEventListener('keydown', (e) => {
  const t = e.target.closest?.('.tower');
  if (t && !open && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); show(t.dataset.tower); return; }
  if (!open || !$('#pop')?.hidden) return;
  const step = { PageUp: 1, PageDown: -1 }[e.key], arrow = { ArrowUp: 1, ArrowDown: -1 }[e.key];
  if (e.key === 'Escape') { e.stopPropagation(); close(); } else if (arrow) { e.preventDefault(); if (!e.repeat) lift.press(arrow); } else if (step) { e.preventDefault(); go(here + step); } else if (e.key === 'Home') { e.preventDefault(); go(floorsNow() - 1); } else if (e.key === 'End') { e.preventDefault(); go(0); }
}, true);
addEventListener('keyup', (e) => { if (e.key === 'ArrowUp' || e.key === 'ArrowDown') lift.release(); }, true);
addEventListener('blur', () => lift.release());
addEventListener('resize', () => { if (open) fill(here); });

// the page draws the floor anew when anything changes: tell of floors come and gone once, move the lift, keep the inside current
let drawn = false;
const known = new Map(); // what already stands on the first drawing is not news
const tell = (name, detail) => document.dispatchEvent(new CustomEvent(name, { detail }));
function changed() {
  const first = !drawn;
  drawn ||= !!floorBox.querySelector('#scene');
  const towers = [];
  for (const t of floorBox.querySelectorAll('.tower')) {
    const id = t.dataset.tower, members = JSON.parse(t.dataset.inside || '{"members":[]}').members, was = known.get(id);
    const floors = +t.dataset.floors, { grew, shrank } = t.dataset;
    known.set(id, { floors, grew, shrank });
    towers.push({ id, floors, members });
    for (const s of t.querySelectorAll('.storey')) grow(s, `out:${id}:${s.dataset.floor}`);
    if (!first && grew && was?.grew !== grew) tell('office:grew', { id, floors, at: +grew, kind: floors >= 7 && !(was?.floors >= 7) ? 'skyscraper' : !was || was.floors <= 1 ? 'building' : 'floor' });
    if (!first && shrank && was?.shrank !== shrank) tell('office:shrank', { id, floors, at: +shrank });
  }
  lifts.drawn(towers);
  if (!open) return;
  if (!towerOf(open)) close();
  else if (!later) fresh();
}
// new data waits until the car stands (no hold, no ride), then the newest is drawn, once
let later = 0;
function fresh() {
  later = 0;
  const t = open && towerOf(open);
  if (!t || t.dataset.inside === raw) return;
  if (lift.flying || lift.pressed || $('.riding', all)) { later = requestAnimationFrame(fresh); return; }
  const before = data.members.length;
  raw = t.dataset.inside; data = JSON.parse(raw); fill();
  if (data.members.length !== before) ride(data.members.length > before, data.members.length > before);
}
function redrawn() {
  changed();
}
lifts = startLifts({ floorBox, calm, held: (id) => id === open && lift.flying, inside: insideCars });
if (floorBox) { new MutationObserver(redrawn).observe(floorBox, { childList: true }); redrawn(); }
