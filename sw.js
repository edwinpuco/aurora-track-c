/*
 * sw.js · Service worker: la app y el modelo funcionan sin conexión (S5, "offline primero").
 *  - manifest.json: primero la red (para que un kill switch o un rollback llegue), si no hay red, la copia guardada.
 *  - todo lo demás (app, runtime WASM, modelos versionados e inmutables): primero la caché.
 */
const CACHE = "aurora-track-c-v1";
const APP = ["./", "index.html", "app.js", "tokenizer.js"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(APP)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => { e.waitUntil(self.clients.claim()); });

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.pathname.endsWith("/manifest.json")) {
    e.respondWith(fetch(req).then((r) => {
      const copia = r.clone(); caches.open(CACHE).then((c) => c.put(req, copia)); return r;
    }).catch(() => caches.match(req)));
    return;
  }
  e.respondWith(caches.match(req).then((guardada) => guardada || fetch(req).then((r) => {
    if (r.ok || r.type === "opaque") { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(req, copia)); }
    return r;
  })));
});
