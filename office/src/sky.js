// The office page's sky. With nothing turned on it follows the computer's own clock, and asks nobody for anything.
(function () {
  var doc = document, state = null, sky = null, weather = null, loading = null, pop = null, changing = false, fm = null, pressed = false, drawn = '', pre = null, badge = null;
  var phone = matchMedia('(max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px),(pointer:coarse) and (max-width:999px) and (orientation:landscape),(pointer:coarse) and (max-width:1100px) and (min-aspect-ratio:4/5) and (max-aspect-ratio:5/4),(pointer:coarse) and (max-width:1100px) and (max-height:599px)');
  var still = matchMedia('(prefers-reduced-motion:reduce)');
  var css = doc.createElement('style');
  css.textContent = ':is(#lifesky,#lifeghost){position:fixed;inset:0;z-index:0;pointer-events:none}:is(#lifesky,#lifeghost) i{position:absolute;border-radius:50%;transform:translate(-50%,-50%)}:is(#lifesky,#lifeghost) .sn{width:46px;height:46px;background:#FFE08A;box-shadow:0 0 40px 14px rgb(255 214 120/.45)}:is(#lifesky,#lifeghost) .mn{width:34px;height:34px}:is(#lifesky,#lifeghost) .mn svg{display:block;width:100%;height:100%;overflow:visible;filter:drop-shadow(0 0 8px rgb(200 214 255/.6))}:is(#lifesky,#lifeghost) .mn circle{fill:rgb(200 214 255/.16)}:is(#lifesky,#lifeghost) .mn .lt{fill:#E6ECFF}:is(#lifesky,#lifeghost) .mn.day{opacity:.4}:is(#lifesky,#lifeghost) .mn.day svg{filter:none}'
    + '#skypop{position:fixed;inset:0;z-index:20;background:rgb(0 0 0/.45);display:flex;align-items:center;justify-content:center;padding:16px}#skypop>div{width:min(520px,100%);max-height:90vh;overflow:auto;border-radius:16px;background:#FFFDF8;color:#1E1B16;padding:20px}#skypop p{margin:8px 0}#skypop label{display:block;margin:6px 0;font-size:13px}#skypop input,#skypop select{display:block;width:100%;min-height:44px;font:inherit}#skypop button{min-height:44px;min-width:56px;margin:4px 8px 0 0;border-radius:10px;border:1px solid #1E1B16;background:none;color:#1E1B16;font:inherit;cursor:pointer}#skypop button[aria-pressed=true]{background:#1E1B16;color:#FFFDF8}'
    + '#skypre{position:fixed;z-index:8;left:16px;bottom:132px;max-width:360px;display:flex;gap:12px;align-items:center;padding:6px 6px 6px 14px;border-radius:14px;background:#FFFDF8;color:#1E1B16;font-size:14px;line-height:20px;box-shadow:0 4px 12px rgb(0 0 0/.24)}#skypre button{flex:none;min-height:44px;padding:0 12px;border-radius:10px;background:#1E1B16;color:#FFFDF8}'
    + '.fmrow{margin:0 8px 0 0}main>.fmrow .btn{background:#1E1B16;color:#FFFDF8}';
  doc.head.appendChild(css);
  var script = function (src) { return new Promise(function (ok, no) { var s = doc.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; doc.head.appendChild(s); }); };
  // where across the sky: east to the right, west to the left. Far north, as in the first office; where the sun passes to the
  // north (south of the equator) it is mirrored; near the equator, and so far
  // north or south that the sun or moon can go round without setting, it follows how far east or west it stands,
  // which is little when it is overhead, so that it never jumps.
  window.skyX = function (az, lat, alt) {
    if (Math.abs(lat) < 30 || Math.abs(lat) > 60) return 35.5 + 30.5 * Math.sin(az * Math.PI / 180) * Math.cos(Math.max(0, alt || 0) * Math.PI / 180);
    if (lat < 0) az = (540 - az) % 360;
    var x = az < 180 ? 22 + (180 - az) / 65 * 44 : 22 - (az - 180) / 65 * 17;
    return Math.max(5, Math.min(66, x));
  };
  // the place is used only for what the person turned on; everything else is the clock's
  var placed = function () { return !!state && state.answer === 'yes' && !!state.place; };
  var on = function (part) { return placed() && state.on[part]; };
  // what is drawn: the person's switches, or in a preview its one kind alone
  var drawnOn = function (part) { return pre ? pre.kind === part : on(part); };
  var clock = function () { return pre ? pre.ms : Date.now(); };
  var moonFrom = function () { return placed() ? { lat: state.place[0], lon: state.place[1] } : here(); };
  var here = function () { return window.__skyHome || window.__clockHome(); };
  function make() {
    var floor = doc.getElementById('floor');
    sky = doc.createElement('div'); sky.id = 'lifesky'; sky.setAttribute('aria-hidden', 'true');
    var st = doc.createElement('style'); st.id = 'skycss'; st.textContent = window.skyCss; doc.head.appendChild(st);
    sky.innerHTML = '<i class="sn"></i><i class="mn"><svg viewBox="-17 -17 34 34"><clipPath id="moonlit"><path/></clipPath><g><circle r="17"/><path class="lt"/></g><g clip-path="url(#moonlit)">'
      + [[-6, -7, 5.5, 4.5], [3, -8, 4, 3.5], [6, -1, 5, 6], [-3, 2, 3, 2.5], [-9, 1, 3.5, 6], [8, 7, 2.5, 3], [0, 9, 3, 2]].map(function (m) { return '<ellipse class="sea" cx="' + m[0] + '" cy="' + m[1] + '" rx="' + m[2] + '" ry="' + m[3] + '"/>'; }).join('') + '</g></svg></i>';
    floor.parentNode.insertBefore(sky, floor);
    weather = window.skyMaker(sky);
  }
  // A change never cuts: a copy of the sky as it was lies over the new one and fades away. Kept for the next opening too.
  var shown = null;
  var lights = function () { return [drawnOn('sun'), drawnOn('moon'), drawnOn('stars')].join(); };
  var seen = function (ms, wx) { var h = here(); return { ms: ms, kind: window.skyKind(wx, Date.now()), lights: lights(), top: String(window.__skyAt(window.__sunPos(ms, h.lat, h.lon).alt).top).split(',').map(Number) }; };
  // another kind of sky, another switch, or hours gone by: the small steps of the clock are not a change
  var other = function (a, b) { return a.kind !== b.kind || a.lights !== b.lights || Math.abs(a.ms - b.ms) > 600000 || a.top.reduce(function (n, v, i) { return n + Math.abs(v - b.top[i]); }, 0) > 30; };
  var time = function () { return { duration: still.matches ? 800 : 6000, easing: 'ease-in-out', fill: 'forwards' }; };
  // the fog's veil lies over the floor, apart from the sky: it comes and goes in the same time, from as thick as it is now
  var thick = function (id) { var e = doc.getElementById(id); return e ? Number(getComputedStyle(e).opacity) : 0; };
  function veil(was, from) {
    var is = sky.dataset.wx === 'fog', v = doc.getElementById('lifefog'), old = doc.getElementById('lifefogghost');
    if (was === is) return;
    if (old) old.remove();
    if (is) { v.animate([{ opacity: from }, { opacity: 1 }], time()); return; }
    var g = v.cloneNode(); g.id = 'lifefogghost'; v.after(g);
    g.animate([{ opacity: from }, { opacity: 0 }], time()).onfinish = function () { g.remove(); };
  }
  function ghost() {
    // one still fading stays on top of the new copy, so that nothing snaps
    var g = sky.cloneNode(true), from = sky.querySelectorAll('canvas');
    g.id = 'lifeghost'; g.querySelector('clipPath').removeAttribute('id');
    g.querySelectorAll('canvas').forEach(function (c, i) { if (c.width && c.height) c.getContext('2d').drawImage(from[i], 0, 0); });
    sky.after(g);
    // rain, snow and lightning go on in the copy where they were
    var moving = sky.getAnimations({ subtree: true });
    g.getAnimations({ subtree: true }).forEach(function (a, i) { if (moving[i]) a.currentTime = moving[i].currentTime; });
    g.animate([{ opacity: 1 }, { opacity: 0 }], time()).onfinish = function () { g.remove(); };
  }
  function lastSeen() { try { var l = JSON.parse(localStorage.getItem('office-sky')); return l && l.ms > 0 && l.wx !== undefined ? l : null; } catch (e) { return null; } }
  function heavens() {
    // while the page is not watched the sky stays as it was left, so that on coming back it is seen to change
    if (!sky || (doc.hidden && shown)) return;
    var ms = clock(), wx = pre ? { sky: pre.kind, time: new Date().toISOString() } : on('weather') ? state.weather : null;
    if (!state) return draw(ms, wx);
    var last = !shown && !pre && lastSeen();
    if (last) { var was = last.wx && { sky: last.wx.sky, words: last.wx.words, time: new Date().toISOString() }; draw(last.ms, was); shown = seen(last.ms, was); }
    var now = seen(ms, wx);
    var change = shown && other(shown, now), foggy = sky.dataset.wx === 'fog', from = thick(foggy ? 'lifefog' : 'lifefogghost');
    if (change) ghost();
    draw(ms, wx); shown = now;
    if (change) veil(foggy, from);
    if (!pre) try { localStorage.setItem('office-sky', JSON.stringify({ ms: ms, wx: wx && { sky: wx.sky, words: wx.words } })); } catch (e) { /* no storage: the next opening starts plain */ }
  }
  function draw(ms, wx) {
    // the sun as the light has it; the moon by the place, or by the clock's home where none is used
    var sunAt = here(), p = window.__sunPos(ms, sunAt.lat, sunAt.lon), al = p.alt, c = window.__skyAt(al);
    var lat = moonFrom().lat, lon = moonFrom().lon;
    sky.style.background = 'linear-gradient(rgb(' + c.top + '),rgb(' + c.foot + '))';
    var m = window.moonAt(ms, lat, lon), sn = sky.querySelector('.sn'), mn = sky.querySelector('.mn');
    var turn = 'rotate(' + Math.round(270 - m.tilt) + ')', shape = window.moonPath(m.lit, 17);
    mn.querySelector('.lt').setAttribute('transform', turn); mn.querySelector('.lt').setAttribute('d', shape);
    mn.querySelector('#moonlit path').setAttribute('transform', turn); mn.querySelector('#moonlit path').setAttribute('d', shape);
    var place = function (e, az, alt, show) { e.style.display = show ? 'block' : 'none'; e.style.left = window.skyX(az, lat, alt) + '%'; e.style.top = (250 - Math.max(0, Math.min(45, alt)) / 45 * 150 - Math.max(0, alt - 45) / 45 * 8) + 'px'; };
    place(sn, p.az, al, drawnOn('sun') && al > -4); place(mn, m.az, m.alt, drawnOn('moon') && m.up); mn.classList.toggle('day', al > -4);
    sky.__wx = wx;
    weather(al, pre && pre.kind === 'stars' ? { up: false } : m); // a preview of the stars is not thinned out by the moon
    window.__glass(al, sky.dataset.wx); // the panels take their colour from what is now behind them
    var stars = sky.querySelector('canvas.st'); stars.style.display = drawnOn('stars') ? '' : 'none';
  }
  var loadAll = function () { return Promise.all([script('/light.js'), script('/sky-moon.js'), script('/sky-draw.js')]); };
  function paintSky() {
    loading = loading || loadAll();
    loading.then(function () {
      window.__skyHome = on('sun') ? { lat: state.place[0], lon: state.place[1] } : null;
      if (!sky) make();
      window.__paint();
      sky.classList.toggle('still', doc.hidden || still.matches);
      heavens();
    });
  }
  // One kind of sky at one hour of today, for a look, a picture or a test: from "The sky", or in the address as ?sky=snow&hour=22.
  // Nothing is kept or sent. The moon is taken on the day of the next 30 when it is up at that hour and most of it is lit,
  // standing clear of the side panel.
  function see(kind, hour) {
    var K = window.skyAsk.kinds; if (!Object.prototype.hasOwnProperty.call(K, kind)) return;
    hour = /^\d{1,2}$/.test(hour) && +hour < 24 ? +hour : K[kind][1];
    loading = loading || loadAll();
    loading.then(function () {
      var d = new Date(), at = function (n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, hour).getTime(); }, ms = at(0), h = moonFrom(), best = -1, note = '';
      if (kind === 'moon') { for (var n = 0; n < 30; n++) { var m = window.moonAt(at(n), h.lat, h.lon), x = window.skyX(m.az, h.lat, m.alt), good = m.lit + (x > 12 && x < 56 ? 1 : 0); if (m.alt > 10 && good > best) { best = good; ms = at(n); } } if (best < 0) note = ' The moon is not up at that hour.'; }
      if (kind === 'sun' && window.__sunPos(ms, here().lat, here().lon).alt <= -4) note = ' The sun is down at that hour.';
      if (kind === 'stars' && window.__sunPos(ms, here().lat, here().lon).alt > -5) note = ' It is too light for stars at that hour.';
      if (phone.matches && (kind === 'sun' || kind === 'moon')) note = ' A phone shows the light, not the ' + kind + '.';
      pre = { kind: kind, ms: ms }; window.__skyMs = ms;
      if (!badge) { badge = doc.createElement('div'); badge.id = 'skypre'; badge.innerHTML = '<span role="status"></span><button type="button">End preview</button>'; badge.lastChild.addEventListener('click', unsee); doc.body.appendChild(badge); }
      if (phone.matches) badge.style.cssText = 'left:calc(12px + var(--sl));right:calc(12px + var(--sr));top:calc(72px + var(--st));bottom:auto;max-width:none;justify-content:space-between';
      badge.firstChild.textContent = 'Preview: ' + K[kind][0] + ' at ' + window.skyAsk.hourSay(hour) + '. Made up, not your sky now.' + note;
      paintSky();
    });
  }
  function unsee() { pre = null; window.__skyMs = 0; if (badge) { badge.remove(); badge = null; } paintSky(); var b = doc.querySelector('button[data-sky]'); if (b) b.focus(); }
  function button() {
    if (!state.on.fm) { if (fm) { fm.remove(); fm = null; } return; }
    if (fm) return;
    fm = doc.createElement('p'); fm.className = 'fmrow';
    var b = doc.createElement('button'); b.type = 'button'; b.className = 'btn fmbtn'; b.textContent = pressed ? 'Open it again' : 'Claude FM'; fm.appendChild(b);
    b.addEventListener('click', function () {
      if (window.officeMusicOff) window.officeMusicOff();
      window.open('https://clau.de/radio', '_blank', 'noopener,noreferrer'); pressed = true; b.textContent = 'Open it again';
    });
    var top = doc.querySelector('#top .right'), main = doc.querySelector('main');
    if (top && !phone.matches) top.insertBefore(fm, top.firstChild); else main.insertBefore(fm, main.firstChild);
  }
  function show() {
    if (!pop) return;
    var html = window.skyAsk.html(state, changing);
    if (html === drawn) return;
    var at = doc.activeElement, held = pop.contains(at) ? at.dataset.s : null;
    if (held === undefined && /^(INPUT|SELECT)$/.test(at.tagName)) return;      // never under a hand that is typing
    drawn = html;
    var typed = {}, lists = [].map.call(pop.querySelectorAll('.skyfound'), function (l) { return l.innerHTML; });
    [].forEach.call(pop.querySelectorAll('input,select'), function (i) { if (i.value !== i.defaultValue) typed[i.id] = i.value; });
    pop.firstChild.innerHTML = '<button type="button" data-s="shut">Close</button><h3>The sky</h3>' + html + '<p class="skywrong" role="status"></p>';
    Object.keys(typed).forEach(function (id) { var i = doc.getElementById(id); if (i) i.value = typed[id]; });
    [].forEach.call(pop.querySelectorAll('.skyfound'), function (l, i) { if (lists[i]) l.innerHTML = lists[i]; });
    var to = held === null ? null : pop.querySelector('[data-s="' + held + '"]');
    // the place was deleted and its button with it: the keyboard goes to the box, not to whatever button comes first
    if (!to && held === 'forget') { pop.firstChild.tabIndex = -1; to = pop.firstChild; }
    if (held !== null) (to || pop.querySelector('button')).focus();
  }
  function apply(s) {
    if (!s) return;
    state = s;
    button(); paintSky(); show();
  }
  function shut() { if (pop) { pop.remove(); pop = null; changing = false; drawn = ''; var b = doc.querySelector('button[data-sky]'); if (b) b.focus(); } }
  doc.addEventListener('click', function (e) {
    if (e.target.closest('button[data-sky]')) { if (pop || !state) return; pop = doc.createElement('div'); pop.id = 'skypop'; pop.innerHTML = '<div role="dialog" aria-modal="true" aria-label="The sky"></div>'; doc.body.appendChild(pop); show(); pop.querySelector('button').focus(); return; }
    if (!pop) return;
    if (e.target === pop) return shut();
    var b = e.target.closest('#skypop [data-s]'); if (!b) return;
    var a = b.dataset.s;
    if (a === 'shut') return shut();
    if (a === 'change') { changing = !changing; return show(); }
    if (/^see-/.test(a)) { var hour = pop.querySelector('#skyhour').value; shut(); return see(a.slice(4), hour); }
    window.skyAsk.press(a, pop, state, function (got) { changing = false; apply(got); }, function (why) { pop.querySelector('.skywrong').textContent = why; });
  });
  // the moon's words, under the pointer or a tap. The sky takes no click: the page only looks whether the moon is what lies there
  var tip = null;
  function overMoon(e) {
    var mn = sky && sky.querySelector('.mn'), r = mn && mn.getBoundingClientRect(), t = e.target;
    var on = r && r.width && e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom && !(t.closest && t.closest('#top,#slab,#strip,#skypop,#pop,.tag,.zoom'));
    if (!on) { if (tip) { tip.remove(); tip = null; } return; }
    if (!tip) { tip = doc.createElement('div'); tip.id = 'moontip'; tip.style.cssText = 'position:fixed;z-index:30;transform:translate(-50%,0);max-width:260px;padding:8px 12px;border-radius:10px;background:rgb(18 20 48/.94);color:#fff;text-align:center;pointer-events:none'; doc.body.appendChild(tip); }
    tip.textContent = window.moonSay(clock(), moonFrom().lat, moonFrom().lon);
    tip.style.left = Math.max(140, Math.min(innerWidth - 140, r.left + r.width / 2)) + 'px'; tip.style.top = (r.bottom + 8) + 'px';
  }
  doc.addEventListener('pointermove', overMoon, { passive: true }); doc.addEventListener('click', overMoon, true);
  doc.addEventListener('keydown', function (e) { 
    if (e.key === 'Escape') return shut();
    if (pop) window.skyAsk.enter(e);
    if (e.key !== 'Tab' || !pop) return;
    var all = pop.querySelectorAll('button,input,select'), end = e.shiftKey ? all[0] : all[all.length - 1];
    if (e.shiftKey && doc.activeElement === pop.firstChild) end = doc.activeElement;
    if (doc.activeElement === end || !pop.contains(doc.activeElement)) { e.preventDefault(); (e.shiftKey ? all[all.length - 1] : all[0]).focus(); }
  });
  var look = function () { if (!doc.hidden) window.skyAsk.call().then(apply); };
  var motion = function () { if (sky) sky.classList.toggle('still', doc.hidden || still.matches); };
  doc.addEventListener('visibilitychange', function () { motion(); look(); });
  still.addEventListener('change', motion);
  addEventListener('resize', heavens);
  // the page has already taken the key out of the address, and the question with it; the browser still knows what was opened
  var asked = new URLSearchParams(location.search), nav = performance.getEntriesByType('navigation')[0];
  if (!asked.has('sky') && nav) try { asked = new URL(nav.name).searchParams; } catch (e) { /* no address, no preview */ }
  if (asked.has('sky')) see(asked.get('sky'), asked.get('hour') || '');
  paintSky(); look(); setInterval(function () { heavens(); look(); }, 30000); // the clock's sky first; the person's switches when they are read
})();
