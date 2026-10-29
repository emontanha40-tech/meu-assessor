// Guarda só a "casca" do aplicativo (páginas, estilo, ícone) para abrir rápido.
// Os DADOS (/api) nunca são guardados no aparelho: dado pastoral é sensível.
const CACHE = "pastor-one-v12";
const CASCA = ["./", "index.html", "estilo.css", "app.js", "graficos.js", "icone.svg", "manifest.webmanifest"];

self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CASCA))));
self.addEventListener("activate", (e) => e.waitUntil(
  caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.pathname.startsWith("/api/") || e.request.method !== "GET") return; // dados: sempre da rede
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
