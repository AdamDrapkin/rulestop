// Stars and the weather behind the office floor. Cloud, fog and veils are drawn once; only rain and snow move, slid by the style
// sheet. Nothing here is loaded into the sky until the person has turned a part of it on.
window.skyCss = "\n:is(#lifesky,#lifeghost){overflow:hidden}:is(#lifesky,#lifeghost) canvas{position:absolute;left:0;top:0;width:100%;height:100%}\n:is(#lifesky,#lifeghost) .fall{position:absolute;left:-20%;top:-20%;width:140%;height:140%;transform:rotate(var(--lean))}\n:is(#lifesky,#lifeghost) .fall canvas{top:-400px;height:calc(100% + 400px);animation:sky-fall var(--t) linear infinite}\n@keyframes sky-fall{from{transform:translateY(0)}to{transform:translateY(400px)}}\n:is(#lifesky,#lifeghost) .bolt{position:absolute;left:0;top:0;width:100%;height:100%;opacity:.25;animation:sky-flash 9s linear infinite}\n@keyframes sky-flash{0%,5%,100%{opacity:0}1%{opacity:1}2%{opacity:.25}3%{opacity:.9}}\n:is(#lifesky,#lifeghost)[data-wx=fog] .mn,:is(#lifesky,#lifeghost)[data-wx=fog] .sn{opacity:.4;filter:blur(5px)}:is(#lifesky,#lifeghost)[data-wx=fog] .mn svg{filter:none}\n:is(#lifefog,#lifefogghost){display:none;position:fixed;inset:0;z-index:1;pointer-events:none;background:linear-gradient(rgb(150 156 186/0) 6%,rgb(150 156 186/.5) 20%,rgb(150 156 186/.34) 38%,rgb(150 156 186/0) 62%)}\n#lifesky[data-wx=fog]~#lifefog,#lifefogghost{display:block}\n:is(#lifesky,#lifeghost).still *{animation-play-state:paused!important}\n@media (max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px),(pointer:coarse) and (max-width:999px) and (orientation:landscape),(pointer:coarse) and (max-width:1100px) and (min-aspect-ratio:4/5) and (max-aspect-ratio:5/4),(pointer:coarse) and (max-width:1100px) and (max-height:599px){:is(#lifesky,#lifeghost) .mn,:is(#lifesky,#lifeghost) .sn{display:none!important}}\n:is(#lifesky,#lifeghost) .mn .sea{fill:rgb(108 120 168/.34)}\n@media (prefers-reduced-motion:reduce){:is(#lifesky,#lifeghost) *{animation:none!important}}";
function skyKind(r, now) {
  if (!r) return 'plain';
  var at = Date.parse(r.time || ''); if (!at || now - at > 45 * 60000) return 'plain';
  // what a station saw falling, or the fog, over 40 minutes ago is only cloud now (asNow in weather.mjs)
  if (r.from === 'station' && /^(rain|heavy-rain|snow|hail|thunder|fog)$/.test(r.sky) && now - Date.parse(r.observedAt) > 40 * 60000) return 'cloudy';
  if (r.sky === 'cloudy') return /few|partly|scattered|mostly sunny/i.test(r.words || '') ? 'partly' : 'cloudy';
  return { clear: 'clear', rain: 'rain', 'heavy-rain': 'heavy', snow: 'snow', hail: 'snow', fog: 'fog', thunder: 'storm' }[r.sky] || 'plain';
};
function skyMaker(sky) {
  var make = function (tag, cls) { var e = document.createElement(tag); e.className = cls; return e; };
  var stars = make('canvas', 'st'), fogVeil = make('div', ''), air = make('canvas', 'wx'), box = make('div', 'falls'), was = '', wide = 0, high = 0;
  sky.insertBefore(stars, sky.firstChild); sky.appendChild(air); sky.appendChild(box);
  fogVeil.id = 'lifefog'; var floor = document.getElementById('floor'); floor.parentNode.insertBefore(fogVeil, floor.nextSibling);
  var seeded = function (s) { return function () { s = (s * 16807) % 2147483647; return s / 2147483647; }; };
  var pen = function (c, w, h, k) { c.width = Math.round(w * k); c.height = Math.round(h * k); var x = c.getContext('2d'); x.scale(k, k); return x; };
  var soft = function (x, cx, cy, rx, ry, rgb, a) { x.save(); x.translate(cx, cy); x.scale(1, ry / rx); var g = x.createRadialGradient(0, 0, 0, 0, 0, rx); g.addColorStop(0, 'rgba(' + rgb + ',' + a + ')'); g.addColorStop(1, 'rgba(' + rgb + ',0)'); x.fillStyle = g; x.fillRect(-rx, -rx, rx * 2, rx * 2); x.restore(); };
  // a heaped cloud: round tops over one flat foot, so it reads as a cloud and not as a smudge
  function cloud(x, cx, cy, w, rgb, under, a, rnd) {
    // room above and at the sides of the cloud's own box, so that the largest puff is not cut off flat
    var c = document.createElement('canvas'), H = w * 0.62, up = w * 0.08, side = w * 0.05; c.width = Math.ceil(w + 2 * side); c.height = Math.ceil(H + up); var p = c.getContext('2d'), foot = H * 0.82; p.translate(side, up);
    var round = function (u, r) { p.moveTo(u * w + r * w, foot - r * w); p.arc(u * w, foot - r * w, r * w, 0, 7); };
    var shape = [[[0.16, 0.13], [0.34, 0.2], [0.55, 0.23], [0.74, 0.18], [0.86, 0.12]], [[0.2, 0.11], [0.42, 0.24], [0.66, 0.15], [0.8, 0.1]], [[0.14, 0.09], [0.28, 0.15], [0.46, 0.17], [0.62, 0.22], [0.8, 0.14], [0.9, 0.08]]][Math.floor(rnd() * 3)];
    p.beginPath(); shape.forEach(function (b) { round(b[0], b[1] + rnd() * 0.035); }); p.rect(w * 0.16, foot - w * 0.12, w * 0.7, w * 0.12);
    var g = p.createLinearGradient(0, H * 0.1, 0, foot); g.addColorStop(0, 'rgb(' + rgb + ')'); g.addColorStop(1, 'rgb(' + under + ')'); p.fillStyle = g; p.fill();
    var melt = p.createLinearGradient(0, foot - H * 0.3, 0, foot + 1); melt.addColorStop(0, 'rgba(0,0,0,0)'); melt.addColorStop(1, 'rgba(0,0,0,.85)'); p.globalCompositeOperation = 'destination-out'; p.fillStyle = melt; p.fillRect(-side, foot - H * 0.3, w + 2 * side, H);
    x.globalAlpha = a; x.drawImage(c, cx - w / 2 - side, cy - H / 2 - up); x.globalAlpha = 1;
  }
  function drawStars(w, h, dim) {
    var x = pen(stars, w, h, Math.min(2, window.devicePixelRatio || 1)), rnd = seeded(7919), n = Math.round(w * h / 2600 * dim); stars.dataset.n = n;
    for (var i = 0; i < n; i++) { var px = rnd() * w, py = rnd() * h, b = Math.pow(rnd(), 3), r = 0.5 + b * 1.2;
      x.fillStyle = 'rgba(' + (rnd() < 0.2 ? '255,236,200' : '226,233,255') + ',' + (0.3 + b * 0.7).toFixed(2) + ')'; x.beginPath(); x.arc(px, py, r, 0, 7); x.fill();
      if (b > 0.82) soft(x, px, py, r * 5, r * 5, '200,214,255', 0.35); }
  }
  function drawAir(kind, w, h, day) {
    var x = pen(air, w, h, 1), rnd = seeded(104729); if (kind === 'plain' || kind === 'clear') return;
    var veil = function (rgb, a, b) { var g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, 'rgba(' + rgb + ',' + a + ')'); g.addColorStop(1, 'rgba(' + rgb + ',' + b + ')'); x.fillStyle = g; x.fillRect(0, 0, w, h); };
    var many = function (n, y0, y1, size, rgb, under, a) { for (var i = 0; i < n; i++) cloud(x, (i + 0.2 + rnd() * 0.6) / n * w * 1.08 - w * 0.04, y0 + rnd() * (y1 - y0), size * (0.75 + rnd() * 0.5), rgb, under, a, rnd); };
    var s = Math.max(150, w * 0.17), n = Math.max(3, Math.round(w / s) + 1);
    if (kind === 'partly') { many(Math.ceil(n * 0.6), h * 0.12, h * 0.22, s * 0.9, day ? '214,222,240' : '128,136,184', day ? '134,148,186' : '72,78,122', day ? 0.8 : 0.75); many(2, h * 0.55, h * 0.75, s * 0.8, day ? '204,212,232' : '112,120,170', day ? '134,148,186' : '66,72,116', 0.6); return; }
    if (kind === 'fog') { veil(day ? '188,192,204' : '132,138,168', 0.3, 0.85);
      for (var i = 0; i < 26; i++) soft(x, rnd() * w, h * (0.3 + rnd() * 0.7), w * (0.3 + rnd() * 0.3), 36 + rnd() * 50, day ? '226,228,236' : '176,182,212', 0.5);
      return; }
    var dark = kind === 'storm', wet = kind === 'rain' || kind === 'heavy' || dark;
    var rgb = dark ? '98,94,128' : wet ? (day ? '150,160,188' : '108,114,152') : (day ? '206,212,228' : '132,138,180');
    var under = dark ? '38,36,62' : wet ? (day ? '84,94,126' : '54,58,92') : (day ? '124,136,170' : '74,80,120');
    veil(dark ? '30,28,54' : wet ? '70,78,108' : '108,116,146', dark ? 0.82 : kind === 'heavy' ? 0.66 : 0.55, dark ? 0.6 : kind === 'heavy' ? 0.45 : 0.3);
    many(n + 2, h * 0.36, h * 0.6, s * 1.1, rgb, under, 0.5);
    many(n + 1, 60, h * 0.17, s * 1.35, rgb, under, 0.92);
    many(n - 1, h * 0.7, h * 0.92, s, rgb, under, 0.4);
  }
  // one sliding layer: the same drops every 400 px down, so the slide joins up unseen
  function layer(kind, W, H, count, len, wide, a, secs, lean, seed) {
    var d = make('div', 'fall'); d.dataset.kind = kind; d.style.setProperty('--lean', lean + 'deg'); d.style.setProperty('--t', secs + 's');
    var c = document.createElement('canvas'), w = W * 1.4, h = H * 1.4 + 560, x = pen(c, w, h, 1), rnd = seeded(seed), n = Math.round(count * w * 400 / (1440 * 800) * (kind === 'rain' && W < 600 ? 2.2 : 1));
    c.style.width = Math.round(w) + 'px'; c.style.height = Math.round(h) + 'px'; // its own size, so that the slide of 400 always joins up
    x.strokeStyle = x.fillStyle = 'rgb(214 226 255/' + a + ')'; x.lineWidth = wide; x.lineCap = 'round';
    for (var i = 0; i < n; i++) { var px = rnd() * w, py = rnd() * 400, r = wide * (0.5 + rnd() * 0.8), l = len * (0.6 + rnd() * 0.8);
      for (var y = py; y < h + len; y += 400) { x.beginPath(); if (kind === 'snow') { x.arc(px + Math.sin(y * 0.031) * 6, y, r, 0, 7); x.fill(); } else { x.moveTo(px, y); x.lineTo(px, y - l); x.stroke(); } } }
    d.appendChild(c); box.appendChild(d);
  }
  function drawFalls(kind, w, h) {
    box.textContent = '';
    if (kind === 'rain') layer('rain', w, h, 150, 14, w < 600 ? 1.5 : 1.2, 0.75, 0.8, 8, 11);
    if (kind === 'heavy' || kind === 'storm') { layer('heavy', w, h, 330, 30, 1.6, 0.6, 0.42, 14, 13); layer('heavy', w, h, 260, 18, 1, 0.38, 0.6, 14, 17); }
    if (kind === 'snow') { layer('snow', w, h, 170, 0, 2.6, 0.92, 7, 5, 19); layer('snow', w, h, 260, 0, 1.4, 0.7, 11, -4, 23); }
    if (kind === 'storm') { var rnd = seeded(31), px = w * 0.2, py = 40, pts = px + ',' + py; while (py < h * 0.5) { px += (rnd() - 0.45) * 70; py += 22 + rnd() * 30; pts += ' ' + Math.round(px) + ',' + Math.round(py); }
      box.insertAdjacentHTML('beforeend', '<svg class="bolt" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none"><polyline points="' + pts + '" fill="none" stroke="#8E9BFF" stroke-opacity=".4" stroke-width="11" stroke-linejoin="round"/><polyline points="' + pts + '" fill="none" stroke="#F4F1FF" stroke-width="2.5" stroke-linejoin="round"/></svg>'); }
  }
  // al: the sun's height; moon: as moonAt gives it. Redrawn only when something that shows has changed.
  return function (al, moon) {
    var now = Date.now(), kind = skyKind(sky.__wx, now), w = sky.clientWidth, h = sky.clientHeight;
    // a phone's browser bar comes and goes while a person scrolls: that small change of height is no reason to draw all again
    if (w === wide && Math.abs(h - high) <= 150) h = high; else { wide = w; high = h; }
    var night = Math.max(0, Math.min(1, (-al - 4) / 8)), dim = (kind === 'clear' || kind === 'plain' ? 1 : kind === 'partly' ? 0.5 : 0) * night * (1 - 0.6 * (moon.up ? moon.lit : 0)), day = al > -2;
    sky.dataset.wx = kind; var key = [kind, w, h, day, dim.toFixed(2)].join(); stars.style.opacity = night ? 0.35 + 0.65 * night : 0;
    if (key === was || !w) return; var fresh = was.split(',').slice(0, 3).join() !== [kind, w, h].join(); was = key;
    drawStars(w, h, dim); drawAir(kind, w, h, day); if (fresh) drawFalls(kind, w, h);
  };
};
function compass(az) { return ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'][Math.round(az / 45) % 8]; };
