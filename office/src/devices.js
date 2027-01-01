// At the computer only: who asks to connect, with yes and no, and the devices that are in. Anywhere else the first
// question is refused and nothing of this is drawn. Device names are set as text.
(function () {
  var KEY = ''; try { KEY = sessionStorage.getItem('office-key') || ''; } catch (e) { }
  if (!KEY) return;
  var seen = null, drawn = '', open = false, timer = 0, note = '', askBox, listBox, allButton, buttons = [];
  // a card for each request this page has shown, in the order they came. None is rebuilt and none takes another's place
  var cards = [], heard = 0, PAUSE = 1000, unmet = false, opener = null;
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
  function button(text, cls, act) { var b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', act); return b; }
  function call(body) { var head = { 'x-office-key': KEY }; if (body) head['content-type'] = 'application/json'; return officeFetch(body ? '/devices' : '/devices.json', { method: body ? 'POST' : 'GET', cache: 'no-store', headers: head, body: body ? JSON.stringify(body) : undefined }); }
  function act(body, card) {
    call(body).then(function (r) {
      if (r.ok) return r.json().then(function (j) { note = ''; [].concat(card || []).forEach(function (c) { say(c, j.did); }); take(j); });
      return r.text().then(function (t) { if (card) [].concat(card).forEach(function (c) { say(c, t); }); else { note = t; drawn = ''; draw(); } });
    }).catch(function () { [].concat(card || []).forEach(function (c) { say(c, 'The office did not answer. Nothing may have been done.'); }); });
  }
  // yes and no do nothing for a second after their card appears, or anything above it changes
  function hold(from) {
    var t = Date.now();
    cards.slice(from).forEach(function (c) { c.since = t; });
    if (allButton) allButton.since = t;
    setTimeout(arm, PAUSE + 20);
  }
  function arm() {
    var t = Date.now();
    cards.forEach(function (c) { c.yes.setAttribute('aria-disabled', String(c.over || t - c.since < PAUSE)); c.no.setAttribute('aria-disabled', String(t - c.since < PAUSE)); });
  }
  function say(c, text) {
    if (c.said.textContent === text) return;
    c.said.textContent = text; c.said.hidden = !text; hold(cards.indexOf(c) + 1); arm();
  }
  function end(c) {
    if (c.over) return;
    c.over = true; c.box.classList.add('dv-over'); c.code.textContent = '\u00a0'; c.head.textContent = 'This request is over'; c.shut.hidden = false;
    hold(cards.indexOf(c) + 1); arm();
  }
  function card(a) {
    var c = { id: a.id, over: false, since: 0, until: Date.now() + a.left, box: el('div', 'dv-one') };
    c.head = el('h2', '', 'A new device asks to connect');
    c.code = el('p', 'dv-code', a.code.slice(0, 3) + ' ' + a.code.slice(3));
    c.said = el('p', 'dv-wrong'); c.said.hidden = true; c.said.setAttribute('role', 'status');
    var row = el('p', 'dv-row'), ready = function () { return Date.now() - c.since >= PAUSE; };
    c.yes = button('Yes, let it in', 'dv-yes', function () { if (!c.over && ready()) act({ a: 'yes', id: a.id, code: a.code }, c); });
    c.no = button('No', 'dv-no', function () { if (ready()) { askBox.focus(); act({ a: 'no', id: a.id }, c); } });
    c.shut = button('Close', 'dv-no', function () { var i = cards.indexOf(c); cards.splice(i, 1); c.box.remove(); askBox.hidden = !cards.length; if (cards.length) askBox.focus(); hold(i); arm(); allOf(); });
    c.shut.hidden = true;
    row.appendChild(c.yes); row.appendChild(c.no);
    var last = el('p', 'dv-row'); last.appendChild(c.shut);
    [c.head, c.code, el('p', 'dv-what', a.kind + ', ' + time(a.at)), el('p', 'dv-how', 'Say yes only if the device in your hand shows this same code.'), row, c.said, last].forEach(function (e) { c.box.appendChild(e); });
    askBox.insertBefore(c.box, allButton); cards.push(c); askBox.hidden = false; unmet = true;
    hold(cards.length - 1); arm();
  }
  function allOf() { allButton.hidden = cards.filter(function (c) { return !c.over; }).length < 2; }
  // what the office last said of who is asking. A card whose request it no longer names, or whose time is up, is over
  function cardsNow() {
    var ids = seen.asking.map(function (a) { return a.id; }), t = Date.now();
    cards.forEach(function (c) { if (ids.indexOf(c.id) < 0 || t >= c.until) end(c); });
    seen.asking.forEach(function (a) { if (!cards.some(function (c) { return c.id === a.id; })) card(a); });
    allOf();
  }
  // no code stands on a screen that has not heard of late whether it still holds
  function fresh() {
    var stale = Date.now() - heard > 6000;
    cards.forEach(function (c) { c.code.style.visibility = stale ? 'hidden' : ''; });
  }
  function time(ms) { return new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); }
  function visit(ms) { var d = new Date(ms); return (d.toDateString() === new Date().toDateString() ? 'today' : d.toLocaleDateString([], { month: 'short', day: 'numeric' })) + ', ' + time(ms); }
  // opening puts the keyboard into the box, closing gives it back to the button that opened it
  function set(v) {
    var had = document.activeElement === document.body || listBox.contains(document.activeElement);
    open = v; drawn = ''; draw();
    if (v && !listBox.hidden) listBox.querySelector('button').focus(); else if (!v && had && opener) opener.focus();
  }
  function make() {
    askBox = el('div'); askBox.id = 'dv-ask'; askBox.setAttribute('role', 'alertdialog'); askBox.setAttribute('aria-label', 'A new device asks to connect'); askBox.tabIndex = -1;
    listBox = el('div'); listBox.id = 'dv-list'; listBox.setAttribute('role', 'dialog'); listBox.setAttribute('aria-label', 'Devices'); listBox.tabIndex = -1;
    askBox.hidden = listBox.hidden = true; document.body.appendChild(askBox); document.body.appendChild(listBox);
    allButton = button('No to all', 'dv-no', function () {
      if (Date.now() - allButton.since >= PAUSE) { askBox.focus(); act({ a: 'noall' }, cards.filter(function (c) { return !c.over; })); }
    });
    allButton.hidden = true; allButton.since = 0; askBox.appendChild(allButton);
    // whatever moves the cards under a finger holds them again
    askBox.addEventListener('scroll', function () { hold(0); arm(); }); addEventListener('resize', function () { hold(0); arm(); });
    document.addEventListener('visibilitychange', function () { if (!document.hidden) { fresh(); load(); } });
    var press = function (e) { opener = e.currentTarget; set(!open); };
    // A new question never moves the keyboard by itself, so nothing typed lands elsewhere. The next Tab goes to it,
    // from wherever the keyboard is; after that Tab goes its own way again
    addEventListener('keydown', function (e) {
      if (e.key !== 'Tab' || askBox.hidden) return;
      if (askBox.contains(document.activeElement)) { unmet = false; e.stopImmediatePropagation(); return; }
      if (unmet && !e.shiftKey) { unmet = false; e.stopImmediatePropagation(); e.preventDefault(); askBox.focus(); }
    }, true);
    // a round button under the floor's own three, where the top bar has no room left
    var low = document.getElementById('bell2'), a = button('', 'dv-open', press);
    a.setAttribute('aria-label', 'Devices'); a.title = 'Devices';
    a.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2 4h11v3h-2V6H4v6h5v2H2zM11 8h7v9h-7zM13 10v4h3v-4z"/></svg>';
    document.body.appendChild(a); buttons.push(a);
    if (low) { var b = button('Devices', 'phone plain small', press); low.parentNode.insertBefore(b, low.nextSibling); buttons.push(b); }
    addEventListener('keydown', function (e) { if (e.key === 'Escape' && open) { e.stopImmediatePropagation(); e.preventDefault(); set(false); } }, true);
  }
  function draw() {
    if (!seen) return;
    cardsNow();
    var now = JSON.stringify([seen.on, seen.devices, open, note]);
    if (now === drawn || open && listBox.contains(document.activeElement) && document.activeElement.tagName === 'INPUT') return;
    drawn = now;
    // a redraw keeps the keyboard at the same place in the box
    var place = [].indexOf.call(listBox.querySelectorAll('button,input'), document.activeElement);
    listBox.hidden = !open; listBox.textContent = '';
    buttons.forEach(function (b) { b.setAttribute('aria-expanded', String(open)); });
    if (!open) return;
    var head = el('div', 'dv-head'); head.appendChild(el('h2', '', 'Devices')); head.appendChild(button('Close', 'dv-yes', function () { set(false); })); listBox.appendChild(head);
    var row = el('p', 'dv-how', seen.on ? 'Letting a new device in by a code is on until ' + time(seen.on) + '. ' : 'Letting a new device in by a code is off. Turned on, it goes off by itself after ten minutes. ');
    row.appendChild(button(seen.on ? 'Turn off' : 'Turn on', 'dv-no', function () { act({ a: seen.on ? 'off' : 'on' }); })); listBox.appendChild(row);
    listBox.appendChild(el('p', 'dv-how', 'A code lasts up to three minutes, and ends sooner when the device sleeps or changes app. The device then asks for a new one by itself.'));
    if (!seen.devices.length) listBox.appendChild(el('p', 'dv-how', 'No device was let in by a code. To add one, open the office’s address on it and ask for a code. Devices that use the key address or the QR code are not listed.'));
    var ul = el('ul'); seen.devices.forEach(function (d) {
      var li = el('li'), name = el('input'); name.value = d.name; name.maxLength = 40; name.setAttribute('aria-label', 'Name of this device');
      name.addEventListener('change', function () { name.blur(); act({ a: 'name', id: d.id, name: name.value }); });
      name.addEventListener('keydown', function (e) { if (e.key === 'Enter') { name.blur(); listBox.focus(); } });
      li.appendChild(name); li.appendChild(el('span', 'dv-how', d.kind + '. Last visit ' + visit(d.seen) + '.'));
      var sure = false, out = button('Take out', 'dv-no', function () { if (!sure) { sure = true; out.textContent = 'Press again to take out'; return; } listBox.focus(); act({ a: 'out', id: d.id }); });
      li.appendChild(out); ul.appendChild(li);
    }); listBox.appendChild(ul);
    if (note) listBox.appendChild(el('p', 'dv-wrong', note));
    var held = listBox.querySelectorAll('button,input');
    if (place >= 0) held[Math.min(place, held.length - 1)].focus();
  }
  function take(j) { seen = j; heard = Date.now(); draw(); fresh(); }
  function load() {
    fresh();
    call().then(function (r) {
      // not the computer: there is nothing to draw and nothing to ask again
      if (r.status === 403) { clearInterval(timer); return; }
      if (r.ok) return r.json().then(function (j) { if (j.here === false) { clearInterval(timer); return; } if (!askBox) make(); take(j); });
    }).catch(function () { });
  }
  load(); timer = setInterval(load, 2000);
})();
