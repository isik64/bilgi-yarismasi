// Ağ öncelikli: her açılışta en güncel sürüm gelir; internet yoksa son kayıtlı sürüm açılır.
const C = "bilgi-v1";
self.addEventListener("install", e => { self.skipWaiting(); });
self.addEventListener("activate", e => { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  e.respondWith(
    fetch(r).then(res => { const copy = res.clone(); caches.open(C).then(c => c.put(r, copy)); return res; })
            .catch(() => caches.match(r).then(m => m || caches.match("./")))
  );
});
