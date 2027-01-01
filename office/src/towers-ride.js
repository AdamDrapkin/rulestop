// In the browser: riding the lift. Hold an arrow and it rides without stopping; let go and it lands softly on the
// nearest floor. The car can be pulled with mouse or finger. It is a slider whose value is the floor. The floors are
// the page's own scroller, so they move along, and the car rides just the same with any other scroll of it; with less
// motion it only ever stands on a floor.
import { ridingCar, shaftBox } from './tower-inside.mjs';

const HOLD = 300, TOP = 2.4, PICKUP = 4; // ms until a press is a hold; floors a second, and how fast it gets there
const STILL = 160; // ms without a scroll, and no finger down: the scrolling has ended
const PULL = 160; // px of pulling for one floor

export function startRide({ root, scroller, all, calm, svg, view, go, seen }) {
  const css = document.createElement('style');
  css.textContent = `#inside .tin-scroll{overscroll-behavior:contain}
#inside .tin-car{position:absolute;z-index:2;cursor:grab;touch-action:none;border-radius:8px;user-select:none;-webkit-user-select:none}
#inside .tin-car:focus-visible{outline:3px solid #F6BD4B}#inside.flying .tin-car{cursor:grabbing}
#inside .tin-car svg{position:absolute;overflow:visible;pointer-events:none;display:none}#inside.flying .tin-car svg{display:block}#inside.flying .tin-car svg .car{display:inline}
#inside.flying .tin-slot [data-lift="0"] .car,#inside.flying .tin-slot [data-lift="0"] .doors.open{display:none!important}#inside.flying .tin-slot [data-lift="0"] .doors.shut{display:inline!important}
#inside .tin-keys{position:fixed;right:20px;bottom:20px;z-index:3;display:flex;flex-direction:column;gap:8px}
#inside .tin-keys button{width:52px;height:52px;border-radius:50%;font-size:20px;touch-action:none;user-select:none;-webkit-user-select:none}`;
  document.head.append(css);

  const car = document.createElement('div');
  car.className = 'tin-car';
  car.tabIndex = 0;
  for (const [k, v] of [['role', 'slider'], ['aria-label', 'Lift'], ['aria-orientation', 'vertical'], ['aria-valuemin', '1']]) car.setAttribute(k, v);
  const keys = document.createElement('div');
  keys.className = 'tin-keys';
  keys.innerHTML = '<button type="button" class="tin-up bar" aria-label="Lift up">&#9650;</button><button type="button" class="tin-down bar" aria-label="Lift down">&#9660;</button>';
  root.append(keys);

  let flying = false, pos = 0, frame = 0, wait = 0, again = 0, grip = null, drawn = '';
  let riding = false, idle = 0, soon = 0, fingers = false, mouse = false, mine = null; // mine: where the lift itself last put the floors
  const within = (p) => Math.max(0, Math.min(view().n - 1, p));
  const current = () => within(view().n - 1 - scroller.scrollTop / view().pitch);
  const say = (floor) => { const { n } = view(); car.setAttribute('aria-valuemax', n); car.setAttribute('aria-valuenow', floor + 1); car.setAttribute('aria-valuetext', `Floor ${floor + 1} of ${n}`); };

  // the handle lies over the shaft: of the floor in view, or of the top of the screen while riding
  function place() {
    const v = view(), [x, y, w, h] = shaftBox(), left = (x - v.x0) * v.scale, top = (y - v.y0) * v.scale;
    if (car.parentNode !== all) all.append(car);
    const wide = Math.max(48, w * v.scale), tall = h * v.scale;
    Object.assign(car.style, { left: `${left - (wide - w * v.scale) / 2}px`, top: `${(flying ? scroller.scrollTop : (v.n - 1 - v.here) * v.pitch) + top}px`, width: `${wide}px`, height: `${tall}px` });
    const key = `${v.width}|${v.figure}`;
    if (drawn !== key) {
      drawn = key;
      car.innerHTML = svg(ridingCar(v.figure));
      Object.assign(car.firstChild.style, { left: `${(wide - w * v.scale) / 2 - left}px`, top: `${-top}px`, width: `${v.width}px`, height: `${v.pitch}px` });
    }
    say(flying ? Math.round(pos) : v.here);
  }
  // heard by whoever listens; with less motion the car does not ride
  const tell = (phase) => { if (!calm.matches) document.dispatchEvent(new CustomEvent('office:lift', { detail: { phase } })); };
  function show(p) {
    pos = within(p);
    if (!flying) tell('start');
    flying = true;
    root.classList.add('flying');
    const { n, pitch } = view();
    scroller.scrollTop = (n - 1 - pos) * pitch;
    mine = scroller.scrollTop;
    seen(); // the floors come along and the list follows
    place();
  }
  function rest() {
    if (flying) tell('arrive');
    flying = false;
    root.classList.remove('flying');
    car.style.transform = '';
    seen();
    place();
  }
  const quiet = () => { cancelAnimationFrame(frame); clearTimeout(wait); clearTimeout(idle); cancelAnimationFrame(soon); clearInterval(again); frame = wait = again = idle = soon = 0; riding = false; };
  // any other scroll of the floors (wheel, fingers, keys, list, buttons): the car rides along, and lands once it has ended
  // two frames more after the wait: on a busy machine the next scroll may still be on its way
  const arm = () => {
    clearTimeout(idle);
    cancelAnimationFrame(soon);
    idle = setTimeout(() => { soon = requestAnimationFrame(() => { soon = requestAnimationFrame(settle); }); }, STILL);
  };
  const settle = () => { if (flying && !fingers && !mouse && !grip && !wait && !frame) land(); };
  // a landing under way gives way to the hand
  const give = () => { if (!riding) { cancelAnimationFrame(frame); frame = 0; } if (flying) arm(); };
  function follow() {
    const at = scroller.scrollTop;
    if (calm.matches || riding || grip?.moved || !scroller.clientHeight || (mine !== null && Math.abs(at - mine) < 1.5)) return;
    mine = null;
    if (!flying) tell('start');
    flying = true;
    root.classList.add('flying');
    pos = current();
    if (grip) grip.from = pos;
    give();
    place();
  }
  // the building opens at a floor: that is no scroll
  const stand = () => { mine = scroller.scrollTop; };
  scroller.addEventListener('scroll', follow);
  scroller.addEventListener('wheel', give, { passive: true });
  scroller.addEventListener('touchstart', (e) => {
    fingers = true;
    give();
    // heard on what was touched: its floor may be taken away while the finger is still down
    const up = (end) => { fingers = end.touches.length > 0; if (flying) arm(); };
    for (const name of ['touchend', 'touchcancel']) e.target.addEventListener(name, up, { once: true });
  }, { passive: true });
  scroller.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse' && e.target === scroller) mouse = true; }); // its scroll bar
  const unclick = () => { if (mouse) { mouse = false; if (flying) arm(); } };
  addEventListener('pointerup', unclick, true);
  addEventListener('blur', unclick);
  // softly onto the nearest floor
  function land() {
    quiet();
    const from = pos, to = Math.round(pos), ms = 250 + 500 * Math.abs(to - from), start = performance.now();
    if (calm.matches || Math.abs(to - from) < 0.002) { show(to); rest(); return; }
    const step = (now) => {
      const k = Math.max(0, Math.min(1, (now - start) / ms));
      show(from + (to - from) * (1 - (1 - k) ** 3));
      if (k < 1) frame = requestAnimationFrame(step); else { frame = 0; rest(); }
    };
    frame = requestAnimationFrame(step);
  }
  function ride(dir) {
    if (calm.matches) { again = setInterval(() => { go(view().here + dir); seen(); }, 450); return; }
    clearTimeout(idle);
    cancelAnimationFrame(soon);
    riding = true;
    pos = current();
    let speed = 0.8, last = performance.now();
    const step = (now) => {
      const dt = Math.max(0, Math.min(0.05, (now - last) / 1000));
      last = now;
      speed = Math.min(TOP, speed + PICKUP * dt);
      show(pos + dir * speed * dt);
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }
  // a press is one floor at once; held on, it rides
  function press(dir) {
    const from = flying ? Math.round(pos) : view().here;
    quiet();
    go(from + dir);
    wait = setTimeout(() => ride(dir), HOLD);
  }
  function release() {
    if (grip) return;
    const rode = riding;
    quiet();
    if (!flying) return;
    if (rode) land(); else arm(); // a short press: the floors are still on their way
  }
  function stop() {
    quiet();
    grip = null;
    if (!flying) return;
    tell('stop');
    flying = false;
    root.classList.remove('flying');
    car.style.transform = '';
  }

  // pulled by hand: up is up, and the car gives a little under the pull
  car.addEventListener('pointerdown', (e) => {
    if (e.button > 0) return;
    e.preventDefault();
    quiet();
    car.focus({ preventScroll: true });
    car.setPointerCapture(e.pointerId);
    grip = { y: e.clientY, from: flying ? pos : current(), moved: false };
  });
  car.addEventListener('pointermove', (e) => {
    if (!grip) return;
    const up = grip.y - e.clientY;
    if (!grip.moved && Math.abs(up) < 6) return;
    grip.moved = true;
    const to = grip.from + up / Math.min(view().pitch, PULL);
    show(calm.matches ? Math.round(to) : to);
    if (!calm.matches) car.style.transform = `translateY(${Math.max(-24, Math.min(24, -up * 0.15))}px)`;
  });
  const drop = () => {
    if (!grip) return;
    const { moved } = grip;
    grip = null;
    car.style.transform = '';
    if (moved || flying) land();
  };
  car.addEventListener('pointerup', drop);
  car.addEventListener('pointercancel', drop);

  for (const [name, dir] of [['.tin-up', 1], ['.tin-down', -1]]) {
    const b = keys.querySelector(name);
    b.addEventListener('pointerdown', (e) => { if (e.button > 0) return; e.preventDefault(); b.setPointerCapture(e.pointerId); press(dir); });
    b.addEventListener('pointerup', release);
    b.addEventListener('pointercancel', release);
    b.addEventListener('contextmenu', (e) => e.preventDefault()); // a long press on a phone is a hold, not a menu
    b.addEventListener('click', (e) => { if (e.detail === 0) go(view().here + dir); }); // the keyboard on the button
  }

  return { press, release, place, stop, give, stand, get flying() { return flying; },
    get pressed() { return !!wait; } }; // a button or arrow key is held down: quiet() ends it
}
