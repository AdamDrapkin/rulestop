// The question and the switches, in the office and on the welcome page. Every change is one press, posted to /sky.
(function () {
  var KEY = sessionStorage.getItem('office-key') || '';
  var Q = 'May the office use your place, so its sky matches yours?';
  var NAMES = { sun: 'Sun and shadow by your place', moon: 'Moon', stars: 'Stars', weather: 'Weather', fm: 'Claude FM button' };
  var SAYS = { weather: 'Nothing is sent until this is on. Every 15 minutes the office program on this computer asks the US National Weather Service (api.weather.gov), sending your rounded place and a program name.', fm: 'Opens Claude FM in a tab of its own. Nothing is asked of YouTube before you press it.' };
  var btn = function (a, t, on) { return '<button type="button" data-s="' + a + '"' + (on === undefined ? '' : ' aria-pressed="' + on + '"') + '>' + t + '</button>'; };
  // what each choice does, in plain words. Every sentence is proved in test/sky-choice.test.mjs, and is on docs/office-weather.md
  var KEPT = [
    'Used for: your sun, moon and stars, and the weather if you switch it on.',
    'Sent: nothing until the Weather switch is on.',
    'Then, while the office runs, every 15 minutes the US National Weather Service (api.weather.gov) is asked about your place, rounded to a tenth of a degree (about seven miles), with the program name rulestop-office.',
    'It is asked directly, so it also sees your internet address.',
    'The city\'s name is not sent.',
    'The weather covers the United States only.',
    'Kept: the city\'s name, its rounded place and your switches in .office/settings.json, and the last weather reading, with that place, in .office/weather.json.',
    'Not recorded: what you type to search, and any earlier place.',
    'A new choice or Off deletes the old place at once.'];
  var SAID = {
    off: ['Used for: nothing; the sky goes by this computer\'s clock.', 'Sent: nothing.', 'Kept: your answer, no, and the Claude FM switch, in .office/settings.json.', 'Your old place is deleted at once, with the last weather reading and spare copies.', 'Not recorded: any earlier place.'],
    big: ['A state or country you type is looked up in a list inside the office, and you pick one of its largest cities.'].concat(KEPT),
    town: ['The town you type is looked up in a list inside the office: towns of the United States with 1,000 people or more, and cities of 100,000 or more elsewhere.', 'Zip codes are not known yet.'].concat(KEPT),
    other: ['These have the same use, sending and files, with no city name: your numbers are rounded to a tenth of a degree before they are kept.', 'Your browser is asked where you are only after you press its button.'],
  };
  var choice = function (k, title) { return '<h4 style="margin:20px 0 4px">' + title + '</h4><p class="skysays"><small>' + SAID[k].join(' ').replace(/ (Used for|Sent|Kept|Not recorded):/g, '<br>$1:') + '</small></p>'; };
  var ask = function (off) {
    return '<p><b>' + Q + '</b></p>'
      + choice('off', 'Off') + btn('no', 'Off') + (off ? ' <small>Off now.</small>' : '')
      + choice('big', 'A big city near me') + '<label>State or country<input id="skyarea" autocomplete="off" maxlength="80" placeholder="Texas"></label>' + btn('bigs', 'Show its largest cities') + '<div class="skyfound" role="status"></div>'
      + choice('town', 'My town') + '<label>Town<input id="skycity" autocomplete="off" maxlength="80" placeholder="Bend, Oregon"></label>' + btn('find', 'Find my town') + '<div class="skyfound" role="status"></div><p><small>The list is from GeoNames (CC BY 4.0).</small></p>'
      + choice('other', 'Other ways') + '<label>Latitude<input id="skylat" inputmode="decimal" autocomplete="off" placeholder="39.7"></label><label>Longitude<input id="skylon" inputmode="decimal" autocomplete="off" placeholder="-105.0"></label>' + btn('yes', 'Yes, use these numbers') + btn('browser', 'Ask my browser');
  };
  var clean = function (t) { return String(t).replace(/[<>&"]/g, ''); }, found = [];
  var where = function (s) { return s.city ? clean(s.city) + ' (' + s.place.join(', ') + ')' : s.place.join(', '); };
  // the person's place first; then, in small, where each thing was measured, how far off and when. A station is an airfield or the like.
  function say(w, s) {
    if (!w) return '';
    // the reading is kept in a file of the project: nothing of it, a number either, goes in as markup
    var plain = function (t) { return String(t).replace(/[<>&]/g, ''); };
    var when = function (at) { var d = new Date(at); return at && !isNaN(d) ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : ''; };
    var station = function (m) { var t = when(m.at); return (m.name ? plain(m.name) : 'a station') + ', ' + (m.miles < 1 ? 'less than a mile' : m.miles === 1 ? '1 mile' : plain(m.miles) + ' miles') + ' off' + (t ? ', at ' + t : ''); };
    var sky = w.words || (w.sky === 'unknown' ? '' : w.sky), wind = w.wind && w.wind.mph != null ? 'wind ' + (w.wind.from ? plain(w.wind.from) + ' ' : '') + plain(w.wind.mph) + ' mph' : '';
    var head = [sky && plain(sky), w.tempF != null && plain(w.tempF) + '°F', wind].filter(Boolean).join(', ');
    var t = when(w.observedAt), small = [];
    if (w.seen) small.push('Sky: seen at ' + station(w.seen) + '.');
    else if (w.from === 'forecast') small.push('Sky: the forecast for ' + (t ? 'the hour from ' + t : 'this hour') + '.');
    else if (t) small.push('Sky: seen at ' + t + '.');
    if (w.measured) small.push('Temperature and wind: measured at ' + station(w.measured) + '.');
    else if (w.measured === null && w.tempF != null) small.push('No station within ten miles has a temperature, so temperature and wind are the forecast\'s too.');
    return '<p>' + (s.city ? clean(s.city) : s.place.join(', ')) + ': ' + head + '<br><small>' + small.join(' ') + '</small></p>';
  }
  // a preview is this page's alone: nothing is kept, sent or asked. suits: the hour used when none is chosen
  var KINDS = { sun: ['the sun', 12], moon: ['the moon', 22], stars: ['stars', 23], cloudy: ['clouds', 14], fog: ['fog', 8], rain: ['rain', 14], 'heavy-rain': ['heavy rain', 14], thunder: ['a thunderstorm', 20], snow: ['snow', 14] };
  var hourSay = function (h) { return h === 0 ? 'midnight' : h === 12 ? 'noon' : h % 12 + (h < 12 ? ' am' : ' pm'); };
  function preview() {
    var hours = ''; for (var h = 0; h < 24; h++) hours += '<option value="' + h + '">' + hourSay(h) + '</option>';
    return '<h4>Preview</h4><p>See one kind of sky at one hour, on this page only. It is marked as a preview, and your own sky stays as it is.</p><label>Hour<select id="skyhour"><option value="">One that suits it</option>' + hours + '</select></label>'
      + Object.keys(KINDS).map(function (k) { var t = KINDS[k][0].replace(/^(the|a) /, ''); return btn('see-' + k, t[0].toUpperCase() + t.slice(1)); }).join('');
  }
  // change: the person asked to give a place again
  function html(s, change) {
    if (!s.can) return '<p>' + (s.answer === 'yes' ? 'Your place: ' + where(s) + '. On: ' + (Object.keys(NAMES).filter(function (k) { return s.on[k]; }).map(function (k) { return NAMES[k]; }).join(', ') || 'nothing') + '.' : 'No place is used.') + ' ' + (s.how || 'This is changed on the computer that runs the office.') + '</p>' + preview();
    var row = function (k) { return '<p>' + NAMES[k] + ' ' + btn(k, s.on[k] ? 'On' : 'Off', !!s.on[k]) + (SAYS[k] ? '<br><small>' + SAYS[k] + '</small>' : '') + '</p>'; };
    if (s.answer !== 'yes') return ask(s.answer === 'no') + row('fm') + preview();
    return '<p>Your place: ' + where(s) + ' ' + btn('change', 'Change') + btn('forget', 'Delete my place') + '</p>' + (change ? ask(false) : '') + Object.keys(NAMES).map(row).join('') + (s.note ? '<p role="status">' + s.note + '</p>' : say(s.weather, s)) + preview();
  }
  function call(body) {
    return officeFetch(body ? '/sky' : '/sky.json', { method: body ? 'POST' : 'GET', cache: 'no-store', headers: body ? { 'content-type': 'application/json', 'x-office-key': KEY } : { 'x-office-key': KEY }, body: body && JSON.stringify(body) })
      .then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
  }
  var tenth = function (v) { return Math.round(v * 10) / 10; };
  // one press inside `root`; then(state) once it is kept
  function press(a, root, s, then, fail) {
    var send = function (body) { call(body).then(function (got) { if (got) then(got); else fail('That could not be done. Two numbers are needed: latitude and longitude.'); }); };
    if (a === 'no') return send({ no: true });
    if (a === 'find' || a === 'bigs') {
      var big = a === 'bigs', input = root.querySelector(big ? '#skyarea' : '#skycity'), typed = input.value.trim();
      if (!typed) return fail(big ? 'Type a state or a country first.' : 'Type the name of a town first.');
      return call(big ? { big: typed } : { find: typed }).then(function (got) {
        if (!got) return fail('That could not be done.');
        found = got.found || []; fail('');
        // one list at a time: a button's number must mean the list that is shown
        [].forEach.call(root.querySelectorAll('.skyfound'), function (b) { b.innerHTML = ''; });
        var box = root.querySelectorAll('.skyfound')[big ? 0 : 1];
        box.innerHTML = found.length ? '<p>' + (found.length === 1 ? 'One city by that name. Press it to use it.' : 'Which one?') + '</p>' + found.map(function (c, i) { return btn('pick' + i, clean(c.label)); }).join('')
          : '<p>' + (got.why || (big ? 'No large city for that. Type a state, such as Texas or TX, or a country, such as France.'
            : 'No city by that name in the list. It holds towns of the United States with 1,000 people or more, and cities of 100,000 or more elsewhere. Try the next larger town, or type two numbers.')) + '</p>';
      });
    }
    if (/^pick\d+$/.test(a)) return found[+a.slice(4)] && send({ yes: { city: found[+a.slice(4)].id } });
    if (a === 'forget') return send({ forget: true });
    if (a === 'yes') { var la = root.querySelector('#skylat').value.trim(), lo = root.querySelector('#skylon').value.trim(); return send({ yes: { lat: la && tenth(+la), lon: lo && tenth(+lo) } }); }
    // the browser's own question, only after this press
    if (a === 'browser') return navigator.geolocation.getCurrentPosition(function (p) { send({ yes: { lat: tenth(p.coords.latitude), lon: tenth(p.coords.longitude) } }); }, function () { fail('The browser gave no place. You can type the two numbers.'); });
    send({ on: a, value: !s.on[a] });
  }
  // Return in a search field presses its button
  function enter(e) { if (e.key === 'Enter' && /^sky(city|area)$/.test(e.target.id)) { e.preventDefault(); e.target.closest('label').nextElementSibling.click(); } }
  window.skyAsk = { html: html, says: SAID, kinds: KINDS, hourSay: hourSay, enter: enter, call: call, press: press, key: function (k) { if (k) KEY = k; } };
  // on the welcome page: asked at the fourth step, once, and gone when it is answered
  var seen = false;
  window.skyStep = function (step) {
    var box = document.getElementById('skyq'); if (!box) return;
    if (step !== 'office') { box.innerHTML = ''; seen = false; return; }
    if (seen) return; seen = true; KEY = sessionStorage.getItem('office-key') || '';
    call().then(function (s) {
      if (!s || s.answer !== null) return;
      box.innerHTML = s.can ? ask(false) + '<p class="skywrong" role="status"></p>' : '<p><b>' + Q + '</b></p><p>' + (s.how || 'Answer this on the computer that runs the office.') + '</p>';
      box.onclick = function (e) { var b = e.target.closest('[data-s]'); if (!b) return; press(b.dataset.s, box, s, function (got) { box.innerHTML = got.answer === 'yes' ? (got.city ? '<p>Kept: ' + clean(got.city) + '. Your office has its sun, moon and stars. The weather has a switch of its own under "The sky".</p>' : '<p>Kept. Pick what is on under "The sky" in your office. All is off until you do.</p>') : ''; }, function (why) { box.querySelector('.skywrong').textContent = why; }); };
      box.onkeydown = enter;
    });
  };
})();
