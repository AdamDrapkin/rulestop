// The daylight the page adds to the floor: shadows go soft when the sky is closed, and a room's lamp fades when work there starts
// or stops. Nothing runs by the clock: it only answers a change of the weather or a new drawing of the floor.
(function () {
  var doc = document, floor = doc.getElementById('floor');
  if (!floor) return;
  // the page fits the floor to the screen as it opens, shadows and all: they are slow only once the first light has settled
  if (typeof setTimeout === 'function') setTimeout(function () { doc.body.setAttribute('data-slow', ''); }, 5000);
  var SOFT = { cloudy: 1, rain: 1, heavy: 1, storm: 1, snow: 1, fog: 1 };
  var still = matchMedia('(prefers-reduced-motion:reduce)');
  var sky = null, lit = null;
  function soften() { doc.body.toggleAttribute('data-soft', !!SOFT[sky.dataset.wx]); }
  // the sky is made by sky.js a little after the page opens: watch for it, then for its weather
  function findSky() {
    sky = doc.getElementById('lifesky');
    if (!sky) return false;
    new MutationObserver(soften).observe(sky, { attributes: true, attributeFilter: ['data-wx'] });
    soften(); return true;
  }
  if (!findSky()) {
    var wait = new MutationObserver(function () { if (findSky()) wait.disconnect(); });
    wait.observe(floor.parentNode, { childList: true });
  }
  // a new drawing replaces the whole floor, so the fade is played on the new lamp from where the old one stood
  function lamps() {
    var now = {}, quiet = doc.hidden || still.matches;
    var full = parseFloat(doc.body.style.getPropertyValue('--poolo')) || 0;
    floor.querySelectorAll('.roomlamp').forEach(function (el) {
      var id = el.getAttribute('data-lamp'), on = el.getAttribute('data-lit') === '1';
      now[id] = on;
      if (quiet || !full || !lit || !(id in lit) || lit[id] === on) return;
      var frames = [{ opacity: on ? 0 : full }, { opacity: on ? full : 0 }], time = { duration: 4000, easing: 'steps(16,end)' };
      el.animate(frames, time);
      if (on) el.parentNode.querySelectorAll('.pool').forEach(function (p) { p.animate(frames, time); });
    });
    lit = now;
  }
  new MutationObserver(lamps).observe(floor, { childList: true });
  lamps();
})();
