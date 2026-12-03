/* Sai Agent service worker: network-first for app files, offline fallback from cache.
   Cache "sai-lkg" (last-known-good app.js) is NEVER deleted here. */
const APP_CACHE = 'sai-app-v1';
const KEEP = [APP_CACHE, 'sai-lkg', 'sai-img2'];
const SHELL = ['./', 'index.html', 'app.js', 'manifest.json', 'icon-192.png', 'icon-512.png', 'version.json'];

self.addEventListener('install', (e) => {
  e.waitUntil((async () => {
    const c = await caches.open(APP_CACHE);
    // cache one by one so a single 404 does not break install
    await Promise.all(SHELL.map(async (u) => {
      try { const r = await fetch(u, { cache: 'no-cache' }); if (r.ok) await c.put(u === './' ? './' : u, r); } catch (_) {}
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    const ks = await caches.keys();
    await Promise.all(ks.filter((k) => !KEEP.includes(k)).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

function normKey(url) {
  // ignore query strings like ?t=123 / ?v=1.0.1 for app files
  const u = new URL(url);
  u.search = '';
  return u.href;
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Generated images: cache-first so old chat images work offline
  if (url.hostname === 'image.pollinations.ai') {
    e.respondWith((async () => {
      const c = await caches.open('sai-img2');
      const hit = await c.match(req.url);
      if (hit) return hit;
      try {
        // cors mode so we can SEE the status: limit/error pictures come with 402/429/503 and must not be cached or shown
        const r = await fetch(req.url, { mode: 'cors', credentials: 'omit' });
        if (!r.ok) return new Response('', { status: r.status || 502 });
        if ((r.headers.get('content-type') || '').startsWith('image/')) {
          c.put(req.url, r.clone()).catch(() => {});
          // keep the image cache small
          c.keys().then((ks) => { if (ks.length > 60) ks.slice(0, ks.length - 60).forEach((k) => c.delete(k)); });
        }
        return r;
      } catch (err) { return new Response('', { status: 504 }); }
    })());
    return;
  }

  if (url.origin !== self.location.origin) return; // AI APIs, GitHub API: never intercept

  e.respondWith((async () => {
    const c = await caches.open(APP_CACHE);
    const key = normKey(req.url);
    try {
      const r = await fetch(req, { cache: 'no-cache' });
      if (r.ok && !url.searchParams.has('preview')) c.put(key, r.clone()).catch(() => {});
      return r;
    } catch (err) {
      const hit = (await c.match(key)) || (await c.match(req, { ignoreSearch: true }));
      if (hit) return hit;
      if (req.mode === 'navigate') {
        const idx = (await c.match(new URL('index.html', self.registration.scope).href)) || (await c.match(new URL('./', self.registration.scope).href));
        if (idx) return idx;
      }
      return new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain' } });
    }
  })());
});

self.addEventListener('message', (e) => {
  const d = e.data || {};
  if (d.type === 'SKIP_WAITING') self.skipWaiting();
  if (d.type === 'PING') e.source && e.source.postMessage({ type: 'PONG', cache: APP_CACHE });
});

// Tap on reminder notification -> open/focus the app
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const cs = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of cs) { if ('focus' in c) return c.focus(); }
    return self.clients.openWindow('./');
  })());
});
