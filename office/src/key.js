// The key goes only to an office that shows it holds the same key. A tab outlives its office, and whatever program takes the
// port next would otherwise be handed the key every second. SHA-256 is written out here because crypto.subtle is missing
// over plain http on a private address, which is how a phone may come in.
(function () {
  var K = [], H = [];
  // the constants are the first 32 bits of the fractions of the roots of the first primes
  for (var p = 2; K.length < 64; p++) {
    for (var d = 2; d * d <= p && p % d; d++);
    if (d * d <= p) continue;
    if (H.length < 8) H.push(Math.sqrt(p) % 1 * 4294967296 | 0);
    K.push(Math.cbrt(p) % 1 * 4294967296 | 0);
  }
  var turn = function (x, n) { return x >>> n | x << 32 - n; };
  function sha(bytes) {
    var len = bytes.length, size = (len + 72 >> 6) << 6, m = new Uint8Array(size), h = H.slice(), w = [];
    m.set(bytes); m[len] = 128;
    for (var i = 0; i < 4; i++) m[size - 1 - i] = len * 8 >>> 8 * i;
    for (var at = 0; at < size; at += 64) {
      var v = h.slice();
      for (var t = 0; t < 64; t++) {
        w[t] = t < 16 ? m[at + 4 * t] << 24 | m[at + 4 * t + 1] << 16 | m[at + 4 * t + 2] << 8 | m[at + 4 * t + 3]
          : w[t - 16] + w[t - 7] + (turn(w[t - 15], 7) ^ turn(w[t - 15], 18) ^ w[t - 15] >>> 3) + (turn(w[t - 2], 17) ^ turn(w[t - 2], 19) ^ w[t - 2] >>> 10) | 0;
        var a = v[0], e = v[4];
        var one = v[7] + (turn(e, 6) ^ turn(e, 11) ^ turn(e, 25)) + (e & v[5] ^ ~e & v[6]) + K[t] + w[t] | 0;
        var two = (turn(a, 2) ^ turn(a, 13) ^ turn(a, 22)) + (a & v[1] ^ a & v[2] ^ v[1] & v[2]) | 0;
        v.pop(); v.unshift(one + two | 0); v[4] = v[4] + one | 0;
      }
      for (var j = 0; j < 8; j++) h[j] = h[j] + v[j] | 0;
    }
    var out = new Uint8Array(32);
    for (var k = 0; k < 32; k++) out[k] = h[k >> 2] >>> 24 - 8 * (k % 4);
    return out;
  }
  var hex = function (b) { return Array.prototype.map.call(b, function (x) { return (x < 16 ? '0' : '') + x.toString(16); }).join(''); };
  function hmac(key, text) {
    var code = new TextEncoder(), k = code.encode(key), words = code.encode(text);
    if (k.length > 64) k = sha(k);
    var inner = new Uint8Array(64 + words.length), outer = new Uint8Array(96);
    for (var i = 0; i < 64; i++) { inner[i] = (k[i] || 0) ^ 0x36; outer[i] = (k[i] || 0) ^ 0x5c; }
    inner.set(words, 64); outer.set(sha(inner), 64);
    return hex(sha(outer));
  }
  // A browser with storage blocked: the code page hands the key over in the tab's name, and it is held in memory only.
  var named = String(window.name).match(/^office-key:([0-9a-f]{48})$/);
  if (named) {
    window.name = '';
    try { sessionStorage.length; } catch (e) {
      var held = { 'office-key': named[1] };
      Object.defineProperty(window, 'sessionStorage', { configurable: true, value: { getItem: function (k) { return Object.prototype.hasOwnProperty.call(held, k) ? held[k] : null; }, setItem: function (k, v) { held[k] = String(v); }, removeItem: function (k) { delete held[k]; }, clear: function () { held = {}; } } });
      // kept across this tab's own pages, "For you" among them
      addEventListener('pagehide', function () { if (held['office-key']) window.name = 'office-key:' + held['office-key']; });
    }
  }
  // A device that was let in by a code (devices.mjs) keeps its own key here. With no key at all, another device is shown
  // the code page. Told that it was taken out, it wipes what this address kept on it.
  try {
    if (!sessionStorage.getItem('office-key')) {
      if (localStorage.getItem('office-device')) sessionStorage.setItem('office-key', localStorage.getItem('office-device'));
      // not where a copy is kept (kept.js): with the computer off the code page cannot be fetched, and the copy would be lost from sight
      else if (location.pathname === '/' && !location.hash && ['127.0.0.1', 'localhost'].indexOf(location.hostname) < 0 && localStorage.getItem('office-keep') !== 'on'
        && !((navigator.standalone === true || matchMedia('(display-mode: standalone)').matches) && localStorage.getItem('office-app-key'))) location.replace('/join');
    }
  } catch (e) { }
  var gone = false;
  function wipe() {
    if (gone) return; gone = true;
    var waits = [];
    try { localStorage.clear(); sessionStorage.clear(); } catch (e) { }
    if (window.caches) waits.push(caches.keys().then(function (all) { return Promise.all(all.map(function (n) { return caches.delete(n); })); }));
    if (window.indexedDB && indexedDB.databases) waits.push(indexedDB.databases().then(function (all) { all.forEach(function (d) { indexedDB.deleteDatabase(d.name); }); }));
    if (navigator.serviceWorker) waits.push(navigator.serviceWorker.getRegistrations().then(function (all) { return Promise.all(all.map(function (r) { return r.unregister(); })); }));
    var leave = function () { location.replace('/join#out'); };
    Promise.all(waits).then(leave, leave);
  }
  function heard(r) { if (r.status === 403 && r.headers.get('x-office-out')) wipe(); return r; }
  // fetch, for every request that carries the key
  window.officeFetch = function (url, opts) {
    var key = opts && opts.headers && opts.headers['x-office-key'];
    if (!key) return fetch(url, opts);
    var n = hex(crypto.getRandomValues(new Uint8Array(16)));
    return fetch('/here?n=' + n, { cache: 'no-store', signal: opts.signal }).then(function (r) {
      // a refusal of this address is the answer the caller would have had
      if (r.status === 403 || (!r.ok && r.headers.get('x-office') === '1')) return r;
      // what answered, if anything did, so that another program is not taken for silence
      var not = function (e) { e.status = r.status; throw e; };
      if (!r.ok) not(new Error('no office here'));
      return r.json().catch(function (e) { if (e.name === 'SyntaxError') not(e); throw e; }).then(function (j) {
        if ([].concat(j.proofs).indexOf(hmac(key, 'page\n' + location.host + '\n' + n)) >= 0) return fetch(url, opts).then(heard);
        return new Response('Open the office with the address shown where it was started.', { status: 403, headers: { 'x-office': '1' } });
      });
    });
  };
})();

// A key held down repeats. A repeat never presses a button, anywhere the office is: one press is one act, so a hand that
// rests on Enter or Space removes, switches off and switches on nothing more. The zoom buttons may repeat.
if (typeof addEventListener === 'function') addEventListener('keydown', function (e) {
  if (!e.repeat || e.key !== 'Enter' && e.key !== ' ' || !e.target.closest) return;
  var b = e.target.closest('button,[role="button"],summary,input[type="checkbox"]');
  if (b && !b.classList.contains('zoom')) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);
