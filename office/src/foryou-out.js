// The way back around a page "For you". A device that is taken out while it is open stops here too: it asks, and the answer
// that says it is out wipes and leaves (key.js).
(function () {
  var key = ''; try { key = sessionStorage.getItem('office-key') || ''; } catch (e) { }
  if (!key) return;
  setInterval(function () { officeFetch('/devices.json', { cache: 'no-store', headers: { 'x-office-key': key } }).catch(function () { }); }, 2000);
})();
