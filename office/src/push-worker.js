// The worker for alerts while the page is closed (push.mjs). A worker of its own, under a scope with no page in it: it
// answers no request and stores nothing, and the worker of the page's own notices stays as it was.
self.addEventListener('push', (e) => {
  let body = 'Something waits for you in the office.';
  try { body = e.data.json().body || body; } catch {}
  e.waitUntil(self.registration.showNotification('The office', { body, tag: 'office-closed', renotify: true }));
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((all) => (all[0] ? all[0].focus() : self.clients.openWindow('/'))));
});
