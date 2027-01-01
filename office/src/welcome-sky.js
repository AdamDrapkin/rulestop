// The welcome's ground: the office's own sky by day under snow, drawn with fixed figures. No place, no weather and nothing of the
// person's is asked for it. The floor behind the card is painted as at noon, and the glass takes the colour light.js gives it.
(function () {
  var noon = new Date(); noon.setHours(12, 0, 0, 0); window.__skyMs = noon.getTime();
  var st = document.createElement('style'); st.textContent = window.skyCss; document.head.appendChild(st);
  var sky = document.getElementById('lifesky'), draw = window.skyMaker(sky), AL = 25;
  function paint() {
    var c = window.__skyAt(AL);
    sky.style.background = 'linear-gradient(rgb(' + c.top + '),rgb(' + c.foot + '))';
    sky.__wx = { sky: 'snow', time: new Date().toISOString() };
    draw(AL, { up: false });
    window.__glass(AL, sky.dataset.wx);
  }
  // the sky is lightened a little over all of it but the card's own place, so that the glass keeps its blue
  var card = document.getElementById('card'), light = document.createElement('style'); document.head.appendChild(light);
  function lighten() {
    var r = card.getBoundingClientRect(), k = 28, x = r.left, y = r.top, X = r.right, Y = r.bottom;
    light.textContent = "#lifesky::after{content:'';position:absolute;inset:0;background:rgb(28,56,90);mix-blend-mode:screen;clip-path:path(evenodd,'M0 0H" + innerWidth + 'V' + innerHeight + 'H0Z M' + (x + k) + ' ' + y + 'H' + (X - k) + 'A28 28 0 0 1 ' + X + ' ' + (y + k) + 'V' + (Y - k) + 'A28 28 0 0 1 ' + (X - k) + ' ' + Y + 'H' + (x + k) + 'A28 28 0 0 1 ' + x + ' ' + (Y - k) + 'V' + (y + k) + 'A28 28 0 0 1 ' + (x + k) + ' ' + y + "Z')}";
  }
  new ResizeObserver(lighten).observe(card); addEventListener('scroll', lighten, { passive: true }); addEventListener('resize', lighten);
  addEventListener('resize', paint); paint();
  window.welcomePaint = function () { window.__paint(); paint(); };
})();
