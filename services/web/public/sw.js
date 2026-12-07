// Offline shell only. API calls are never cached: they carry private data.
const CACHE = "fungo-shell-v11";
const SHELL = ["/", "/style.css", "/js/app.js", "/js/ui.js", "/js/api.js", "/js/composer.js", "/js/accounts.js", "/js/cloud.js", "/manifest.webmanifest", "/icons/icon.svg", "/fonts/figtree-latin-wght-normal.woff2"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // Network first, so updates show up; the cache is the fallback when offline.
  e.respondWith(fetch(e.request).then((r) => {
    const copy = r.clone();
    caches.open(CACHE).then((c) => c.put(e.request, copy));
    return r;
  }).catch(() => caches.match(e.request).then((m) => m || caches.match("/"))));
});
