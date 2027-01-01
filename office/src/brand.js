// The person's own name and logo: in the top bar, in a box opened from it, and once in the welcome. Nothing leaves this computer.
(function () {
  var doc = document, B = null, pop = null, step = '', skipped = false;
  var top = doc.querySelector('[data-brand]'), q = doc.getElementById('brandq');
  var esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var css = doc.createElement('style');
  css.textContent = '.brand{display:flex;min-width:0;flex:0 1 auto;font:inherit;margin:0}.brand button{display:flex;align-items:center;gap:8px;min-width:0;height:36px;padding:0}.brand .name{min-width:0;white-space:nowrap}'
    + '.mark{flex:none;display:grid;place-items:center;min-width:30px;height:30px;padding:0 2px;border-radius:9px;color:#1E1B16;font-weight:700;font-size:13px}.mark[hidden]{display:none}.mark.pic{background:none;padding:0;border-radius:0}.mark img{display:block;height:26px;width:auto;max-width:160px;object-fit:contain}'
    // no plate: only a logo that would be lost on the glass gets a soft edge of light (or of shade on a light sky)
    + '.mark img.dim{filter:drop-shadow(0 0 1px rgb(255 255 255/.95)) drop-shadow(0 0 3px rgb(255 255 255/.7))}html[data-sky=light]:not([data-glass=solid]) .mark img.dim{filter:none}html[data-sky=light]:not([data-glass=solid]) .mark img.pale{filter:drop-shadow(0 0 1px rgb(10 14 40/.9)) drop-shadow(0 0 3px rgb(10 14 40/.55))}'
    + '#brandpop{position:fixed;inset:0;z-index:20;background:rgb(0 0 0/.45);display:flex;align-items:center;justify-content:center;padding:16px}#brandpop>div{width:min(520px,100%);max-height:90vh;overflow:auto;border-radius:16px;background:#FFFDF8;color:#1E1B16;padding:20px;text-align:left}'
    + '.brandbox h3{margin:0 0 8px;font-size:18px;line-height:24px}.brandbox p{margin:8px 0}.brandbox label{display:block;margin:8px 0;font-size:13px}.brandbox input,.brandbox textarea{display:block;width:100%;min-height:44px;font:inherit;padding:6px 10px;border-radius:10px;border:1px solid #5A5245;background:#FFFDF8;color:#1E1B16}'
    + '.brandbox button{min-height:44px;min-width:56px;margin:4px 8px 0 0;padding:6px 12px;border-radius:10px;border:1px solid #1E1B16;background:none;color:#1E1B16;font:inherit;cursor:pointer}.brandbox summary{min-height:44px;line-height:44px;cursor:pointer}.brandbox ol{margin:8px 0;padding-left:20px}.brandbox ol li{list-style:decimal;border:0;padding:2px 0}.brandbox textarea{resize:vertical;font-size:13px}.brandbox [role=status]{overflow-wrap:anywhere}'
    + '@media (max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px){.brand button{height:44px}.mark img{max-width:112px}html:not(.floor) .brand .name{max-width:none}}';
  // a wide bar: the status line gives way, onto a second line, before the office's name does
  css.textContent += '@media (min-width:1000px){#top .said{flex:1 1 0;min-width:0;white-space:normal}}';
  doc.head.appendChild(css);
  function prompt(box) {
    var v = function (k) { return box.querySelector('[data-b="' + k + '"]').value.trim(); };
    return 'Make a logo for "' + (v('name') || '[your company name]') + '", a business that does ' + (v('work') || '[what you do]') + '. Use these colours: ' + (v('colours') || '[your colours]')
      + '. Make it square, on a see-through (transparent) background, with one simple shape that stays clear when very small. No mock-ups or shadows, and do not copy the mark of another company.';
  }
  function fill(box) {
    var file = B.from === 'file' || B.from === 'layout';
    box.className = 'brandbox';
    box.innerHTML = '<h3>Your name and logo</h3><label>Company name<input data-b="name" maxlength="60" autocomplete="organization"' + (file ? ' readonly' : '') + '></label>'
      + (file ? '<p>This name is set in .office/' + (B.from === 'layout' ? 'layout' : 'business') + '.json.</p>' : '<button type="button" data-b="save">Save the name</button>')
      + '<label>Your logo: png, jpg or webp, up to 1 MB<input type="file" data-b="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"></label>'
      + '<button type="button" data-b="remove" hidden>Take the logo away</button>'
      + '<p role="status"></p><p>Both stay on this computer, in your project\'s .office folder.</p>'
      + '<details><summary>No logo yet?</summary><label>What you do<input data-b="work" maxlength="80"></label><label>Your colours<input data-b="colours" maxlength="80"></label>'
      + '<label>The words to give a picture tool<textarea data-b="prompt" rows="5" readonly></textarea></label><button type="button" data-b="copy">Copy the prompt</button>'
      + '<ol><li>Paste it into the picture tool you use.</li><li>Ask for a square with a see-through background.</li><li>Look at it very small: can you still tell what it is?</li><li>Save it and choose the file above.</li></ol>'
      + '<p>Before you use it, check that it is not another company\'s mark.</p></details>'
      + (box === q ? '<button type="button" data-b="skip">Skip this</button>' : '');
    var set = function (k, t) { box.querySelector('[data-b="' + k + '"]').value = t; };
    set('name', B.name || B.folder || ''); set('work', B.work); set('colours', B.colourName + ' and dark navy'); set('prompt', prompt(box));
    have(box);
  }
  // what changes after a press: typed words are left alone
  function have(box) { var r = box.querySelector('[data-b="remove"]'); if (r) r.hidden = !B.logo; }
  var src = '';
  // read from the picture itself: see-through round it, and mostly dark or mostly pale? A picture with its own ground is left alone.
  function tone(img) {
    var c = doc.createElement('canvas'), n = 48; c.width = c.height = n;
    var x = c.getContext('2d'); x.drawImage(img, 0, 0, n, n);
    var d = x.getImageData(0, 0, n, n).data, clear = 0, dark = 0, pale = 0, all = 0;
    for (var i = 0; i < d.length; i += 4) {
      if (d[i + 3] < 128) { clear++; continue; }
      var y = .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]; all++; if (y < 110) dark++; else if (y > 200) pale++;
    }
    if (clear < n * n * .03 || !all) return '';
    return dark > all * .6 ? 'dim' : pale > all * .6 ? 'pale' : '';
  }
  function bar() {
    if (!top) return;
    var name = top.querySelector('.name'), mark = top.querySelector('.mark'), want = (B.logo ? B.logo : '') + '|' + B.letters + B.colour;
    if (name.textContent !== (B.name || 'Office')) name.textContent = B.name || 'Office';
    top.title = (B.name ? B.name + ': ' : '') + 'your name and logo';
    if (mark.dataset.has === want) return;
    mark.dataset.has = want; mark.textContent = ''; mark.hidden = !B.logo && !B.letters; mark.classList.toggle('pic', !!B.logo); mark.style.background = B.logo ? '' : B.colour;
    if (B.logo) { var i = doc.createElement('img'); i.alt = ''; i.onload = function () { var t = tone(i); if (t) i.className = t; }; i.src = src; mark.appendChild(i); } else mark.textContent = B.letters;
  }
  function got(d) {
    if (!d) return;
    if (d.data) src = d.data;
    var first = !B; B = d; bar();
    if (pop) have(pop.firstChild);
    if (q && (first || !q.firstChild)) offer(); else if (q && q.firstChild) have(q);
  }
  var head = function (json) { var h = { 'x-office-key': sessionStorage.getItem('office-key') || '' }; if (json) h['content-type'] = 'application/json'; return h; };
  function load() {
    // without the key, or in the welcome before the office stands, there is nothing this page may ask for
    if (!sessionStorage.getItem('office-key') || (q && step !== 'office')) return Promise.resolve();
    return officeFetch('/brand.json?v=' + (src && B ? B.logo : ''), { cache: 'no-store', headers: head() }).then(function (r) { return r.ok ? r.json() : null; }).then(got).catch(function () {});
  }
  function send(body, box, done) {
    var say = box.querySelector('[role=status]');
    officeFetch('/brand', { method: 'POST', headers: head(true), body: JSON.stringify(body) }).then(function (r) {
      return r.ok ? r.json().then(function (d) { got(d); say.textContent = done; }) : r.text().then(function (t) { say.textContent = t; });
    }).catch(function () { say.textContent = 'That could not be done.'; });
  }
  // in the welcome: shown once the office stands, until skipped
  function offer() {
    if (!q) return;
    q.hidden = step !== 'office' || skipped;
    if (!q.hidden && B && !q.firstChild) fill(q);
  }
  window.brandStep = function (s) { if (s === step) return; step = s; if (s === 'office') load(); offer(); };
  function shut() { if (pop) { pop.remove(); pop = null; if (top) top.focus(); } }
  function open() {
    if (pop || !B) return;
    pop = doc.createElement('div'); pop.id = 'brandpop'; pop.innerHTML = '<div role="dialog" aria-modal="true" aria-label="Your name and logo"></div>'; doc.body.appendChild(pop);
    fill(pop.firstChild); pop.firstChild.insertAdjacentHTML('afterbegin', '<button type="button" data-b="shut" style="float:right">Close</button>'); pop.querySelector('[data-b="name"]').focus();
  }
  doc.addEventListener('click', function (e) {
    if (e.target.closest('[data-brand]')) return open();
    if (e.target === pop) return shut();
    var b = e.target.closest('.brandbox button[data-b]'); if (!b) return;
    var box = b.closest('.brandbox'), a = b.dataset.b;
    if (a === 'shut') return shut();
    if (a === 'skip') { skipped = true; return offer(); }
    if (a === 'remove') { box.tabIndex = -1; box.focus(); }   // the button goes away: the keyboard stays with the box
    if (a === 'save') return send({ a: 'name', name: box.querySelector('[data-b="name"]').value }, box, 'Saved.');
    if (a === 'remove') return send({ a: 'remove' }, box, 'The logo is taken away.');
    if (a === 'copy') {
      var t = box.querySelector('[data-b="prompt"]'), say = box.querySelector('[role=status]'), yes = function () { say.textContent = 'Copied.'; };
      var by = function () { t.focus(); t.select(); if (doc.execCommand('copy')) yes(); else say.textContent = 'It is selected: copy it.'; };
      if (navigator.clipboard) navigator.clipboard.writeText(t.value).then(yes, by); else by();
    }
  });
  doc.addEventListener('input', function (e) { var box = e.target.closest && e.target.closest('.brandbox'); if (box) box.querySelector('[data-b="prompt"]').value = prompt(box); });
  doc.addEventListener('change', function (e) {
    var f = e.target.closest && e.target.closest('.brandbox [data-b="file"]'); if (!f || !f.files[0]) return;
    var box = f.closest('.brandbox'), file = f.files[0];
    if (file.size > 1048576) { box.querySelector('[role=status]').textContent = 'That file is larger than 1 MB. Save a smaller one.'; f.value = ''; return; }
    var r = new FileReader();
    r.onload = function () { send({ a: 'logo', data: String(r.result).split(',')[1] || '' }, box, 'The logo is in.'); f.value = ''; };
    r.readAsDataURL(file);
  });
  doc.addEventListener('keydown', function (e) {
    if (!pop) return;
    if (e.key === 'Escape') return shut();
    if (e.key === 'Enter' && e.target.dataset.b === 'name') { e.preventDefault(); pop.querySelector('[data-b="save"]').click(); }
    if (e.key !== 'Tab') return;
    var all = [].filter.call(pop.querySelectorAll('button,input,textarea,summary'), function (x) { return x.offsetParent !== null; }), end = e.shiftKey ? all[0] : all[all.length - 1];
    if (doc.activeElement === end || !pop.contains(doc.activeElement) || e.shiftKey && doc.activeElement.tabIndex === -1) { e.preventDefault(); (e.shiftKey ? all[all.length - 1] : all[0]).focus(); }
  });
  doc.addEventListener('visibilitychange', function () { if (!doc.hidden) load(); });
  load(); setInterval(function () { if (!doc.hidden) load(); }, 5000);
})();
