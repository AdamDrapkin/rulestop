// The office on a home screen, and opening without a connection. Kept only where it is wanted: in the home screen app by
// itself, in a browser tab after "Keep a copy on this phone". Never on the computer's own address, where the office runs.
// The copy opens only where the key is held, and it covers only silence: no answer, a cut or hanging one, a network sign-in.
(function () {
  // an iPhone home screen app paints its own strip behind the clock unless the page holds that edge (look.css)
  if (navigator.standalone === true) {
    document.documentElement.classList.add('ios-app');
    // opened from the icon with the edge held from the start, the iPhone counts the strip behind the clock twice (iOS 27.2):
    // a touch and the room lights land that much too low until the page is measured anew
    var port = document.querySelector('meta[name=viewport]'), whole = port.content;
    port.content = whole.replace(/,\s*viewport-fit=cover/, '');
    requestAnimationFrame(function () { requestAnimationFrame(function () { port.content = whole; }); });
  }
  if (location.search === '?now') history.replaceState(null, '', location.pathname + location.hash);
  if (!window.isSecureContext || !window.caches || !navigator.serviceWorker) return;
  var SHELL = 'office-shell-2', COPY = 'office-kept-2', AT = '/kept-state', MOST = 2000000, WAIT = 7000;
  var read = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } };
  var write = function (k, v) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} };
  var drop = function (names) { return Promise.all(names.map(function (n) { return caches.delete(n); })).catch(function () {}); };
  // what an earlier version kept
  drop(['office-shell', 'office-kept']);
  if (/^(127(\.\d+){3}|localhost|\[::1\])$/.test(location.hostname)) {
    drop([SHELL, COPY]); write('office-app-key', null);
    navigator.serviceWorker.getRegistration().then(function (r) { if (r) return r.update(); }).catch(function () {});
    return;
  }
  var had = false, copied = false, state = '', ask = window.officeFetch, line, said, look, wipe, home, at = '';
  // a home screen app has storage of its own, and may be opened with no key in the address: the key is stored only there
  var app = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  var keeping = function () { var k = read('office-keep'); return app ? k !== 'off' : k === 'on'; };
  // a tab that shares the app's storage (Android) offers to wipe the app's copy too
  var held = function () { return keeping() || !!read('office-app-key'); };
  window.officeKeeps = keeping();
  var found = location.hash.match(/^#k=([0-9a-f]+)$/);
  if (app && !found && read('office-app-key')) try { if (!sessionStorage.getItem('office-key')) sessionStorage.setItem('office-key', read('office-app-key')); } catch (e) {}

  function forget() { had = false; return drop([COPY, SHELL]); }
  // in a tab that shares the app's storage (Android), the app's copy is left alone
  if (!keeping() && (app || !read('office-app-key'))) { forget(); write('office-app-key', null); }
  // which key a copy was made with, told apart without keeping the key in it
  function mark(key) {
    return crypto.subtle.digest('SHA-256', new TextEncoder().encode('office-kept\n' + key)).then(function (b) {
      return Array.prototype.map.call(new Uint8Array(b), function (x) { return (x < 16 ? '0' : '') + x.toString(16); }).join('');
    });
  }
  var copy = function () { return caches.open(COPY).then(function (c) { return c.match(AT); }); };
  function keep(text, key) {
    if (!keeping() || !key) return;
    if (app) write('office-app-key', key);
    Promise.all([caches.open(COPY), mark(key)]).then(function (got) {
      var c = got[0];
      if (text.length > MOST) return c.delete(AT);
      return c.put(AT, new Response(text, { headers: { 'x-kept-at': String(Date.now()), 'x-kept-for': got[1] } })).then(function () { if (!keeping()) return forget(); });
    }).catch(function () {});
  }
  // the office refuses this key, or may no longer read: only an answer to the key the copy was made with takes it away
  function refused(key) {
    if (!key) return Promise.resolve();
    return Promise.all([copy(), mark(key)]).then(function (got) {
      var stored = read('office-app-key') === key;
      if (stored) write('office-app-key', null);
      if (stored || (got[0] && got[0].headers.get('x-kept-for') === got[1])) return forget();
    }).catch(function () {});
  }
  var SAYS = {
    copy: 'This is a copy, as it was at ', old: 'What you see is as it was at ', none: '',
    needs: 'To see what was kept, open the office with the address that has the key, all of it.',
    odd: 'Your computer answers, but not right.', other: 'This address answers, but not as your office.',
    unread: 'Your computer answers, but it may not read your work now. The copy kept here was wiped.'
  };
  function show() {
    if (!line) return;
    var silent = state === 'copy' || state === 'old' || state === 'none' || state === 'needs';
    line.hidden = !state;
    said.textContent = (silent ? 'No connection to your computer. ' : '') + (SAYS[state] || '') + (state === 'copy' || state === 'old' ? at + '.' : '');
    look.hidden = !(silent || state === 'other');
    wipe.textContent = held() ? 'Wipe the copy kept here' : 'Keep a copy on this phone';
  }
  function say(now) { state = now; show(); }
  // a time with no day would pass an old copy off as today's
  function day(t) { var then = new Date(t); return !t || then.toDateString() === new Date().toDateString() ? '' : ' on ' + then.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }); }
  function gone(key) {
    var none = function () { throw new Error('no office'); };
    // what is on the screen already stays there
    if (had) { say(copied ? 'copy' : 'old'); return Promise.reject(new Error('no office')); }
    return Promise.all([copy(), key ? mark(key) : '']).then(function (got) {
      var r = got[0];
      if (!r) { say('none'); return none(); }
      if (r.headers.get('x-kept-for') !== got[1]) { say('needs'); return none(); }
      return r.text().then(function (text) {
        var d = JSON.parse(text);
        at = d.clock + day(Number(r.headers.get('x-kept-at'))); had = true; copied = true; d.kept = true;
        say('copy');
        return new Response(JSON.stringify(d), { status: 200 });
      });
    });
  }
  // the request is ended, not only given up on: a browser holds few lines to one address
  function timed(url, opts) {
    var stop = new AbortController(), t = setTimeout(function () { stop.abort(); }, WAIT);
    return ask(url, Object.assign({}, opts, { signal: stop.signal })).then(function (r) { return r.text().then(function (text) { clearTimeout(t); return [r, text]; }); })
      .catch(function (e) { clearTimeout(t); throw e; });
  }
  // a relay that reaches nothing, or a network that wants a sign-in first: the office has not answered
  var SILENT = [502, 504, 511];
  window.officeFetch = function (url, opts) {
    var post = opts && opts.method === 'POST';
    if (post && state) { said.textContent = 'That needs your computer. It cannot be done now.'; return Promise.reject(new Error('no office')); }
    if (url !== '/state.json') return ask(url, opts);
    var key = (opts.headers || {})['x-office-key'] || '';
    var other = function () { say('other'); throw new Error('not the office'); };
    return timed(url, opts).then(function (got) {
      var r = got[0], text = got[1], pass = function () { return new Response(text, { status: r.status }); };
      if (r.headers.get('x-office') !== '1') return SILENT.indexOf(r.status) >= 0 ? gone(key) : other();
      if (r.status === 403) return refused(key).then(function () { say(''); return pass(); });
      if (r.status === 409) return refused(key).then(function () { say('unread'); return pass(); });
      if (!r.ok) { say('odd'); return pass(); }
      at = JSON.parse(text).clock; keep(text, key); had = true; copied = false; say('');
      return pass();
    }, function (e) {
      // key.js asks who is there first: a status or words that are not ours mean something answered
      if ((e.status && SILENT.indexOf(e.status) < 0 && e.name !== 'TypeError' && e.name !== 'AbortError')) return other();
      return gone(key);
    });
  };

  addEventListener('DOMContentLoaded', function () {
    var make = function (tag, id, text) { var e = document.createElement(tag); e.id = id; if (text) e.textContent = text; if (tag === 'button') e.type = 'button'; return e; };
    line = make('div', 'kept-line'); said = make('span', 'kept-said'); line.appendChild(said); line.hidden = true;
    look = make('a', 'kept-look', 'See what is there now'); look.href = '/?now'; line.appendChild(look);
    var foot = make('div', 'kept-foot'); wipe = make('button', 'kept-wipe'); foot.appendChild(wipe);
    wipe.onclick = function () {
      if (held()) { write('office-keep', 'off'); write('office-app-key', null); forget(); } else { write('office-keep', 'on'); shell(); }
      window.officeKeeps = keeping();
      show();
    };
    if (!app && matchMedia('(pointer:coarse)').matches) {
      home = make('button', 'kept-home', 'Put the office on your home screen'); foot.appendChild(home);
      home.onclick = function () {
        var key = ''; try { key = sessionStorage.getItem('office-key') || ''; } catch (e) {}
        if (key) history.replaceState(null, '', location.pathname + '#k=' + key);
        home.textContent = 'Now use Share or the menu, then Add to Home Screen. The icon will hold your key.';
      };
    }
    document.body.insertBefore(line, document.body.firstChild); document.body.appendChild(foot); show();
  });
  // the worker keeps the page's own files, so that it opens with no connection
  function shell() {
    if (!keeping()) return;
    navigator.serviceWorker.register('/notice-worker.js').then(function () { return navigator.serviceWorker.ready; }).then(function (r) {
      var files = ['/', '/archivo-var-latin.woff2'].concat(Array.prototype.map.call(document.querySelectorAll('script[src],link[rel=stylesheet]'),
        function (e) { return new URL(e.src || e.href).pathname; }))
        // and what the page's scripts fetched for themselves
        .concat(performance.getEntriesByType('resource').map(function (e) { return new URL(e.name).pathname; }));
      r.active.postMessage({ keep: files.filter(function (f, i) { return files.indexOf(f) === i; }) });
    }).catch(function () {});
  }
  addEventListener('load', shell);
})();
