// The page's part of the sound. Loaded only when the person has put lines or music in their .office folder. Off until the
// person turns it on; remembered for this browser tab only. A line is put on the page as text and spoken as text.
(function () {
  var doc = document, store = sessionStorage, KEY = store.getItem('office-key') || '';
  var on = { sound: store.getItem('office-sound') === '1', music: store.getItem('office-music') === '1' };
  var S = null, heard = null, queue = [], busy = false, gone = {}, audio = null, loop = null, asked = false, buttons = {};
  function make(tag, cls, text) { var e = doc.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  var note = make('div', 'soundnote'); note.setAttribute('aria-live', 'polite'); note.hidden = true;
  // two lines: what is wrong with a file stays; what was said goes after a few seconds
  var wrongLine = make('p', 'soundwrong'), saidLine = make('p', 'soundsaid'), failed = '', fade = 0; note.append(wrongLine, saidLine);
  var main = doc.querySelector('main') || doc.body; main.insertBefore(note, main.firstChild);
  // in the top bar on a wide screen, above the panels on a phone
  var row = make('p', 'soundrow'), phone = window.matchMedia && matchMedia('(max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px),(pointer:coarse) and (max-width:999px) and (orientation:landscape),(pointer:coarse) and (max-width:1100px) and (min-aspect-ratio:4/5) and (max-aspect-ratio:5/4),(pointer:coarse) and (max-width:1100px) and (max-height:599px)');
  function seat() { var top = doc.querySelector('#top .right'); if (top && !(phone && phone.matches)) top.insertBefore(row, top.firstChild); else main.insertBefore(row, main.firstChild); }
  if (phone) phone.addEventListener('change', seat);
  seat();
  function context() { if (!audio && window.AudioContext) audio = new AudioContext(); if (audio && audio.state === 'suspended') audio.resume(); return audio; }
  function bytes(where, name) { return officeFetch('/sound/' + where + '/' + encodeURIComponent(name), { headers: { 'x-office-key': KEY } }).then(function (r) { if (!r.ok) throw 0; return r.arrayBuffer(); }).then(function (b) { return context().decodeAudioData(b); }); }
  var said = '';
  function show() {
    var w = (S ? S.wrong : []).concat(failed && on.music ? [failed] : []).join(' '), t = said && on.sound ? 'Said: ' + said : '';
    wrongLine.textContent = w; wrongLine.hidden = !w; saidLine.textContent = t; saidLine.hidden = !t; note.hidden = !w && !t;
  }
  function say(text) { said = text; clearTimeout(fade); fade = setTimeout(function () { said = ''; show(); }, 6000); show(); }
  function label(which, word) {
    var b = buttons[which];
    if (!b) {
      b = buttons[which] = make('button', 'btn soundbtn'); b.type = 'button'; row.append(b);
      b.addEventListener('click', function () {
        on[which] = !on[which]; store.setItem('office-' + which, on[which] ? '1' : '');
        if (on[which]) context();
        if (which === 'sound') { queue = []; heard = null; said = ''; if (!on.sound) { over(); asks = []; if (window.speechSynthesis) speechSynthesis.cancel(); } if (on.sound) mark(); }
        label(which, word); play(); show();
      });
    }
    b.textContent = word + (on[which] ? ' on' : ' off'); b.setAttribute('aria-pressed', on[which] ? 'true' : 'false');
  }
  // the computer's own voices only: some browsers' other voices send the words away
  function speak(text, done) {
    var all = window.speechSynthesis ? speechSynthesis.getVoices() : [], mine = all.filter(function (v) { return v.localService; });
    if (!window.speechSynthesis || (all.length && !mine.length)) return done();
    var u = new SpeechSynthesisUtterance(text);
    if (mine.length) u.voice = mine.filter(function (v) { return v.default; })[0] || mine[0];
    u.onend = u.onerror = done; speechSynthesis.speak(u);
  }
  function next() {
    if (busy || !on.sound || !queue.length) return;
    var e = queue.shift(), over = false, t = setTimeout(done, 20000);
    function done() { if (over) return; over = true; clearTimeout(t); busy = false; next(); }
    busy = true; say(e.say);
    if (!e.sound) return speak(e.say, done);
    bytes('voices', e.sound).then(function (buf) { var s = context().createBufferSource(); s.buffer = buf; s.connect(audio.destination); s.onended = done; s.start(); }).catch(function () { speak(e.say, done); });
  }
  // everything that has happened so far counts as heard
  function mark() { if (!S) return; heard = {}; S.events.forEach(function (e) { heard[e.id] = 1; }); }
  function take() {
    if (!heard) return mark();
    var now = {};
    S.events.forEach(function (e) { now[e.id] = 1; delete gone[e.id]; if (!heard[e.id]) { heard[e.id] = 1; if (on.sound && queue.length < 5) queue.push(e); } });
    S.working.forEach(function (id) { delete heard[id]; });
    // a question that has been gone for three looks may be asked again
    Object.keys(heard).forEach(function (id) { if (id.indexOf('needs:') === 0 && !now[id] && (gone[id] = (gone[id] || 0) + 1) >= 3) { delete heard[id]; delete gone[id]; } });
    next();
  }
  function play() {
    if (loop && (!on.music || loop.name !== S.music)) { if (loop.node) loop.node.stop(); loop = null; }
    if (!on.music || !S || !S.music || loop || !window.AudioContext) return;
    var mine = loop = { name: S.music };
    bytes('music', S.music).then(function (buf) {
      if (loop !== mine) return;
      var s = context().createBufferSource(), g = audio.createGain(); s.buffer = buf; s.loop = true; g.gain.value = 0.2;
      s.connect(g); g.connect(audio.destination); s.start(); mine.node = s;
    }).catch(function () { failed = 'The music file could not be played by this browser.'; show(); });
  }
  // another player was opened: the person's own music stops
  window.officeMusicOff = function () { if (on.music && buttons.music) buttons.music.click(); };
  function look() {
    if (asked) return; asked = true;
    officeFetch('/sound.json', { cache: 'no-store', headers: { 'x-office-key': KEY } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      asked = false; if (!j) return; S = j;
      if (j.voices) label('sound', 'Sound'); if (j.music) label('music', 'Music');
      take(); play(); show();
    }).catch(function () { asked = false; });
  }
  // The building's movements: one place for each, the person's own file <place>.mp3, .wav or .ogg. No file: no sound.
  // What happens at one moment makes one sound, the greatest of it; a lift that moves with it stays quiet.
  var RANK = ['skyscraper', 'building', 'floor', 'floor-away', 'lift-arrive', 'lift-call', 'lift-start'];
  var asks = [], gather = 0, trip = null;
  function load(place, kinds) {
    if (!kinds.length) return Promise.reject();
    return bytes('voices', place + '.' + kinds[0]).catch(function () { return load(place, kinds.slice(1)); });
  }
  // done is called when the sound is over, and at once when there is none
  function play1(place, done) {
    load(place, ['mp3', 'wav', 'ogg']).then(function (buf) { if (!on.sound) return; var s = context().createBufferSource(); s.buffer = buf; s.connect(audio.destination); s.onended = done || null; s.start(); })
      .catch(function () { if (done) done(); });
  }
  function ride(t) {
    load('lift-ride', ['mp3', 'wav', 'ogg']).then(function (buf) {
      if (trip !== t || t.quiet || !on.sound) return;
      var s = context().createBufferSource(); s.buffer = buf; s.loop = true; s.connect(audio.destination); s.start(); t.node = s;
    }).catch(function () {});
  }
  function hush(t) { t.quiet = true; if (t.node) { t.node.stop(); t.node = null; } }
  function over() { if (!trip) return; clearTimeout(trip.landing); clearTimeout(trip.most); hush(trip); trip = null; }
  function ask(place) { if (!on.sound) return; asks.push(place); if (!gather) gather = setTimeout(one, 80); }
  function one() {
    gather = 0;
    var got = asks, best = RANK.filter(function (p) { return got.indexOf(p) >= 0; })[0]; asks = [];
    if (!best || !on.sound) return;
    if (best.indexOf('lift-') !== 0 && trip) hush(trip);
    var t = trip, moves = best === 'lift-start' || (best === 'lift-call' && got.indexOf('lift-start') >= 0);
    if (!moves) return play1(best);
    // the ride is heard after the sound that began it, never on top of it
    if (t && !t.quiet) play1(best, function () { if (trip === t && !t.quiet) ride(t); });
  }
  // once for one event. An event is noted even with the sound off, so that turning it on later plays nothing old.
  function once(key, forget) {
    var old = JSON.parse(store.getItem('office-floors') || '[]');
    if (forget) old = old.filter(function (k) { return !forget(k); });
    if (old.indexOf(key) >= 0) return false;
    store.setItem('office-floors', JSON.stringify(old.concat(key).slice(-200)));
    return true;
  }
  doc.addEventListener('office:grew', function (e) {
    var d = e.detail;
    if (once(d.id + ':' + d.floors)) ask(d.kind === 'building' || d.kind === 'skyscraper' ? d.kind : 'floor');
  });
  doc.addEventListener('office:shrank', function (e) {
    var d = e.detail;
    // the floors that are gone may be built again, and are then news again
    if (once('away:' + d.id + ':' + d.at, function (k) { var p = k.lastIndexOf(':'); return k.slice(0, p) === d.id && +k.slice(p + 1) > d.floors; })) ask('floor-away');
  });
  // the lift: it starts, rides until it lands, arrives. Setting off again straight away is the same ride going on.
  doc.addEventListener('office:lift', function (e) {
    var phase = e.detail.phase;
    if (phase === 'stop') return over();
    if (phase === 'call') return ask('lift-call');
    if (phase === 'start') {
      if (trip) { clearTimeout(trip.landing); return; }
      if (!on.sound) return;
      trip = { quiet: false, node: null, landing: 0, most: setTimeout(over, 60000) };
      return ask('lift-start');
    }
    if (!trip) return;
    clearTimeout(trip.landing);
    trip.landing = setTimeout(function () { var quiet = trip.quiet; over(); if (!quiet) ask('lift-arrive'); }, 200);
  });
  // a browser holds sound back until the page has been clicked once, as after a reload
  doc.addEventListener('click', function () { if (on.sound || on.music) context(); });
  if (window.speechSynthesis) speechSynthesis.getVoices();
  setInterval(look, 1000); look();
})();
