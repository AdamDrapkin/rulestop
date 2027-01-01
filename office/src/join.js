// The code page: asks for a code, shows it, and waits for the answer said at the computer. The code and the key travel in
// bodies only, never in an address.
(function () {
  var words = document.getElementById('words'), code = document.getElementById('code'), go = document.getElementById('go'), ticket = '', timer = 0;
  if (location.hash === '#out') { words.textContent = 'This device was taken out of the office. To connect it again, ask for a code.'; history.replaceState(null, '', location.pathname); }
  function ask(url, body) { return fetch(url, { method: 'POST', cache: 'no-store', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }); }
  var heard = 0, until = 0, again = false, open = null;
  var THERE = 'On your computer the office shows this same code. Say yes there. It lasts up to three minutes, and ends sooner if this device sleeps or changes app.';
  function over(text) { clearTimeout(timer); ticket = ''; code.hidden = true; code.textContent = ''; go.hidden = false; go.textContent = 'Show a new code'; words.textContent = text; }
  function refused(r) { return r.text().then(function (t) { over(t || 'That could not be done.'); }); }
  // a code is shown only on a page in view that has just heard it still holds
  function show() { code.hidden = !ticket || document.visibilityState === 'hidden' || Date.now() - heard > 15000 || Date.now() >= until; }
  // a code that ended without an answer: a new one is asked for, once the page is in view
  function renew() {
    clearTimeout(timer); ticket = ''; show(); code.textContent = '';
    if (document.visibilityState === 'hidden') { again = true; return; }
    ask_(true);
  }
  // a browser that keeps nothing still gets in, this once: the key goes in the tab's own store, or in the tab's name
  function enter(key) {
    var kept = false;
    try { localStorage.setItem('office-device', key); kept = true; } catch (e) { }
    try { sessionStorage.setItem('office-key', key); } catch (e) { open = 'office-key:' + key; }
    if (kept && !open) return location.replace('/');
    over('This browser keeps nothing, so this device must ask again next time.');
    go.textContent = 'Open the office';
    go.onclick = function () { if (open) window.name = open; location.replace('/'); };
  }
  function wait() {
    var mine = ticket;
    ask('/join/wait', { ticket: mine }).then(function (r) {
      if (mine !== ticket) return;
      if (!r.ok) return refused(r);
      return r.json().then(function (j) {
        if (j.state === 'waiting') { heard = Date.now(); show(); clearTimeout(timer); timer = setTimeout(wait, 2000); return; }
        if (j.state === 'no') return over('The computer said no.');
        if (j.state !== 'yes' || !/^[0-9a-f]{48}$/.test(j.key)) return renew();
        ticket = ''; code.hidden = true; code.textContent = ''; enter(j.key);
      });
    }).catch(function () { show(); clearTimeout(timer); timer = setTimeout(wait, 2000); });
  }
  function ask_(renewed) {
    go.hidden = true; words.textContent = renewed ? 'That code is over. Asking for a new one.' : 'Asking.';
    ask('/join/ask', {}).then(function (r) {
      if (!r.ok) return refused(r);
      return r.json().then(function (j) {
        ticket = j.ticket; heard = Date.now(); until = heard + j.left;
        code.textContent = j.code.slice(0, 3) + ' ' + j.code.slice(3); show();
        words.textContent = (renewed ? 'The last code was over, so this device asked for a new one. ' : '') + THERE;
        wait();
      });
    }).catch(function () { over('The computer does not answer.'); });
  }
  setInterval(function () { if (ticket) show(); }, 500);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') { if (ticket) code.hidden = true; return; }
    if (again) { again = false; return ask_(true); }
    // ask at once whether it still holds, and show it only then
    if (ticket) { heard = 0; show(); clearTimeout(timer); wait(); }
  });
  go.addEventListener('click', function () { if (go.textContent !== 'Open the office') ask_(false); });
})();
