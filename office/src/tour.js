// The tour after the welcome: six stops, each pointing at the real thing. What it remembers stays in this browser.
(function () {
  var stops = [
    { id: 'floor', title: 'The floor', at: ['#floor svg .agent[data-agent-id=":main"]', '#floor svg .agent', '#floor'], rows: '#floor svg .agent',
      words: function (c) { return c.some ? 'Each room is one kind of work. A person at a desk is an agent, a helper your coding tool runs for you. Press one to see what it is doing.' : 'Each room is one kind of work. A desk fills when an agent, a helper your coding tool runs for you, starts working here.'; } },
    { id: 'needs', title: 'What needs you', at: ['#slab #needs', '#slab [data-p^="needs"]', '.tabs a[href="#needs"]', '#noneeds', '#slab'], rows: '#slab #needs, #slab .answer',
      words: function (c) { return c.some ? 'A question or a permission that waits for you shows here. The agent stays stopped until you answer it in the chat with your coding agent.' : 'When an agent asks a question or needs a permission, it shows here.'; } },
    { id: 'work', title: 'Planned, stuck, finished', at: ['#slab [data-p="planned"]', '#slab [data-p="plan"]', '#slab [data-p="stuck"]', '#slab [data-p="finished"]', '#strip', '.biz'], rows: '#slab :is([data-p="planned"],[data-p="plan"],[data-p="stuck"],[data-p="finished"]) .row, #strip .latest',
      words: function (c) { return c.some ? 'What is planned, what is stuck or failed, and what is finished. Press a line to read more.' : 'Planned, stuck and finished work shows here. It fills from the tickets in your project and the jobs your agents end.'; } },
    { id: 'dashboard', title: 'Dashboard', at: ['main.scroll [data-records]', '#top [data-records]', '[data-records]'],
      words: function () { return 'Everything in one place: what runs, what waits, what is finished, and the records behind each line.'; } },
    { id: 'alerts', title: 'Alerts and notices', at: ['#bell', '#bell2', '#notify', '#notify2'], also: ['#notify', '#notify2'],
      words: function () { return 'The number on Alerts counts what needs you and what got stuck, so it can be more than the things that wait for you. Notify me, where your browser allows it, tells you while this page is not in front.'; } },
    { id: 'yours', title: 'Make it yours', at: ['[data-brand]'], also: ['button[data-sky]', '[data-card="limits"]'],
      words: function () { return 'Press the name for name and logo. At the foot of the side panel, The sky sets place and weather and Your limits says how many agents get a desk. To change rooms or groups, ask your coding agent.'; } }
  ];
  function starts(kept) { return kept === 'start'; }
  function hits(a, b) { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h; }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(v, hi)); }
  // where the card goes: beside the thing, else in a corner, else the ring is cut short and the card takes the longer side
  // with `ax` the card stands with its foot at the bottom of the window, so that Next does not move
  function place(things, card, vw, vh, ax) {
    var gap = 12, rings = things.map(function (t) { var x = clamp(t.x, 0, vw - 24), y = clamp(t.y, 0, vh - 24); return { x: x, y: y, w: clamp(t.x + t.w - x, 24, vw - x), h: clamp(t.y + t.h - y, 24, vh - y) }; });
    var t = rings[0], w = Math.min(card.w, vw - 16), h = Math.min(card.h, vh - 16);
    if (ax !== undefined) {
      var foot = { x: ax, y: vh - 8 - h, w: w, h: h }, room = foot.y - gap, cut = rings.map(function (r) { return !hits(foot, r) ? r : room - r.y >= 24 ? { x: r.x, y: r.y, w: r.w, h: room - r.y } : null; });
      return cut[0] ? { card: foot, rings: cut } : place(things, card, vw, vh);
    }
    var cx = clamp(t.x + t.w / 2 - w / 2, 8, vw - w - 8), cy = clamp(t.y, 8, vh - h - 8);
    var tries = [[cx, t.y + t.h + gap], [cx, t.y - gap - h], [t.x + t.w + gap, cy], [t.x - gap - w, cy], [(vw - w) / 2, (vh - h) / 2], [8, vh - h - 8], [vw - w - 8, vh - h - 8], [8, 8], [vw - w - 8, 8]];
    for (var i = 0; i < tries.length; i++) {
      var c = { x: tries[i][0], y: tries[i][1], w: w, h: h };
      if (c.x >= 0 && c.y >= 0 && c.x + w <= vw && c.y + h <= vh && !rings.some(function (r) { return hits(c, r); })) return { card: c, rings: rings };
    }
    var tall = Math.min(h, Math.max(120, Math.floor(vh * 0.6))), atTop = t.y + t.h / 2 > vh / 2, y = atTop ? 8 : vh - tall - 8;
    var free = atTop ? { y: tall + 16, end: vh } : { y: 0, end: y - 8 };
    rings = rings.map(function (r) { var top = clamp(r.y, free.y, free.end - 24); return { x: r.x, y: top, w: r.w, h: clamp(r.y + r.h - top, 24, free.end - top) }; });
    return { card: { x: clamp(cx, 8, vw - w - 8), y: y, w: w, h: tall }, rings: rings };
  }
  globalThis.OfficeTour = { stops: stops, place: place, starts: starts };
  if (typeof document === 'undefined') return;

  var KEY = 'office-tour', doc = document, root = null, at = 0, ax, timer = 0, quieted = [], from = '', opener = null;
  function kept() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function keep(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  var css = doc.createElement('link'); css.rel = 'stylesheet'; css.href = '/tour.css'; doc.head.appendChild(css);
  function seen(sel) {
    return Array.prototype.filter.call(doc.querySelectorAll(sel), function (e) { var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.right > 0 && r.left < innerWidth && getComputedStyle(e).visibility !== 'hidden'; })[0] || null;
  }
  // the first of these that is really drawn: a button the narrow page hides may still have a box of no size, or stand off the side
  function there(list) { for (var i = 0; i < list.length; i++) { var e = seen(list[i]); if (e) return e; } return null; }
  function box(e) { var r = e.getBoundingClientRect(); return { x: r.left - 4, y: r.top - 4, w: r.width + 8, h: r.height + 8 }; }
  // the bottom corner, or the middle, that hides the fewest of the things the six stops point at
  function anchor() {
    var w = Math.min(320, innerWidth - 16), things = stops.map(function (s) { var e = there(s.at); return e && box(e); }).filter(Boolean);
    var under = function (x) { return things.filter(function (t) { return hits({ x: x, y: innerHeight - 248, w: w, h: 240 }, t); }).length; };
    return [8, (innerWidth - w) / 2, innerWidth - w - 8].sort(function (a, b) { return under(a) - under(b); })[0];
  }
  function room(on) { var m = doc.querySelector('main.scroll'); if (m) m.style.paddingBottom = on ? '60vh' : ''; }
  function layout() {
    if (!root) return;
    var s = stops[at], main = there(s.at), card = root.querySelector('.tour-card'), things = main ? [box(main)] : [{ x: innerWidth / 2 - 12, y: 0, w: 24, h: 24 }];
    (s.also || []).forEach(function (sel) { var e = seen(sel); if (e && e !== main && e.getBoundingClientRect().bottom <= innerHeight) things.push(box(e)); });
    card.style.maxHeight = ''; card.style.height = '';
    if (ax === undefined) ax = anchor();
    var p = place(things, { w: 320, h: card.scrollHeight + 2 }, innerWidth, innerHeight, ax);
    card.style.left = p.card.x + 'px'; card.style.top = p.card.y + 'px'; card.style.width = p.card.w + 'px'; card.style.maxHeight = p.card.h + 'px';
    var rings = root.querySelectorAll('.tour-ring');
    for (var i = 0; i < rings.length; i++) {
      var r = p.rings[i]; rings[i].style.display = r ? '' : 'none';
      if (r) { rings[i].style.left = r.x + 'px'; rings[i].style.top = r.y + 'px'; rings[i].style.width = r.w + 'px'; rings[i].style.height = r.h + 'px'; }
    }
  }
  function show(i) {
    at = i;
    var s = stops[i], some = !s.rows || !!doc.querySelector(s.rows);
    root.querySelector('.tour-n').textContent = (i + 1) + ' of ' + stops.length;
    root.querySelector('h2').textContent = s.title;
    root.querySelector('.tour-words').textContent = s.words({ some: some });
    root.querySelector('[data-t="back"]').disabled = i === 0;
    root.querySelector('[data-t="next"]').textContent = i === stops.length - 1 ? 'Finish' : 'Next';
    room(true); // so that a button at the very end of the page can stand above the card
    var e = there(s.at); if (e && e.closest('main')) e.scrollIntoView({ block: 'start', behavior: 'instant' }), scrollBy(0, -12);
    layout();
    root.querySelector('[data-t="next"]').focus();
  }
  function open() {
    if (root) return;
    opener = doc.activeElement; from = location.hash;
    if (location.hash) history.replaceState(null, '', location.pathname), dispatchEvent(new HashChangeEvent('hashchange', { oldURL: location.href, newURL: location.href }));
    root = doc.createElement('div'); root.id = 'tour';
    root.innerHTML = '<div class="tour-ring"></div><div class="tour-ring tour-also"></div><div class="tour-ring tour-also"></div><div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-h">'
      + '<div aria-live="polite"><p class="tour-n"></p><h2 id="tour-h"></h2><p class="tour-words"></p></div>'
      + '<div class="tour-do"><button type="button" data-t="skip">Skip</button><span></span><button type="button" data-t="back">Back</button><button type="button" data-t="next">Next</button></div></div>';
    Array.prototype.forEach.call(doc.body.children, function (e) { if (e.tagName !== 'SCRIPT' && !e.inert) { e.inert = true; quieted.push(e); } });
    doc.body.appendChild(root);
    root.addEventListener('click', function (e) {
      e.stopPropagation();
      var b = e.target.closest('[data-t]'); if (!b) return;
      var t = b.getAttribute('data-t');
      if (t === 'skip' || (t === 'next' && at === stops.length - 1)) return end();
      show(at + (t === 'next' ? 1 : -1));
    });
    timer = setInterval(layout, 500);
    show(0);
  }
  function end() {
    if (!root) return;
    clearInterval(timer); root.remove(); root = null; room(false);
    quieted.forEach(function (e) { e.inert = false; }); quieted = [];
    keep('done');
    var side = doc.getElementById('slab'); if (side) side.scrollTop = 0; // the stops scrolled it
    if (from) location.hash = from;
    if (opener && opener.focus && opener !== doc.body) opener.focus();
  }
  addEventListener('keydown', function (e) {
    if (!root) return;
    e.stopImmediatePropagation();
    if (e.key === 'Escape') { e.preventDefault(); return end(); }
    if (e.key !== 'Tab') return;
    var b = Array.prototype.filter.call(root.querySelectorAll('button'), function (x) { return !x.disabled; }), i = b.indexOf(doc.activeElement);
    e.preventDefault(); b[(i + (e.shiftKey ? b.length - 1 : 1)) % b.length].focus();
  }, true);
  addEventListener('resize', function () { ax = undefined; layout(); });
  function again(cls, parent, before) {
    if (!parent) return;
    var b = doc.createElement('button'); b.type = 'button'; b.className = cls + ' tour-again'; b.textContent = 'Tour';
    b.addEventListener('click', open); parent.insertBefore(b, before);
  }
  again('btn', doc.querySelector('#top .right'), doc.getElementById('solid'));
  again('phone plain small', doc.querySelector('main.scroll'), doc.querySelector('main.scroll .end'));
  // from the welcome: once the floor is drawn
  if (starts(kept())) var wait = setInterval(function () { if (doc.querySelector('#floor svg')) { clearInterval(wait); setTimeout(open, 400); } }, 200);
})();
