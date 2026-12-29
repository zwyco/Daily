/**
 * docs/sw.js — Service Worker for Offline Reading & Fresh UI Delivery
 *
 * Key Features:
 * - Live sync probe (`?live=1`): bypasses cache fallback so Wi-Fi/offline errors are detected honestly.
 * - HTML / JS / CSS / JSON / MD: Network-First (`cache: "no-cache"`) so users ALWAYS see the latest
 *   app UI, banners, and news immediately when online, while still falling back to offline cache!
 * - Static icons: Cache-First for instant icon loading.
 */

const CACHE_NAME = "daily-news-pwa-v7";
const APP_SHELL = [
  "./",
  "./index.html",
  "./style.css?v=7",
  "./markdown.js?v=7",
  "./app.js?v=7",
  "./manifest.json",
  "./notice.json",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/apple-touch-icon.png",
  "./icons/favicon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        APP_SHELL.map((url) =>
          fetch(new Request(url, { cache: "no-cache" }))
            .then((resp) => {
              if (resp.ok) return cache.put(url, resp);
            })
            .catch(() => {})
        )
      )
    )
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Live sync probe (`?live=1`): bypass cache fallback so Wi-Fi/offline errors are detected honestly!
  if (url.searchParams.get("live") === "1") {
    event.respondWith(
      fetch(req, { cache: "no-store" }).then((resp) => {
        if (resp.ok) {
          const cleanCopy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put("./index.json", cleanCopy));
        }
        return resp;
      })
    );
    return;
  }

  // Don't pre-cache large streaming MP3 ranges awkwardly in SW
  if (url.pathname.endsWith(".mp3")) {
    return;
  }

  // News content (.json / .md): Network-First, mark offline fallback with X-Served-From: sw-cache
  const isNewsContent = url.pathname.endsWith(".json") || url.pathname.endsWith(".md");
  if (isNewsContent) {
    event.respondWith(
      fetch(req, { cache: "no-cache" })
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(url.pathname, copy));
          }
          return resp;
        })
        .catch(async () => {
          const cached =
            (await caches.match(url.pathname)) || (await caches.match(req, { ignoreSearch: true }));
          if (!cached) throw new Error("Offline and not cached");
          const headers = new Headers(cached.headers);
          headers.set("X-Served-From", "sw-cache");
          return new Response(await cached.blob(), {
            status: cached.status,
            statusText: cached.statusText,
            headers,
          });
        })
    );
    return;
  }

  // App Shell (HTML navigations, JS, CSS): Network-First so app updates appear immediately!
  const isAppCode =
    req.mode === "navigate" ||
    url.pathname === "/" ||
    url.pathname.endsWith(".html") ||
    url.pathname.endsWith(".js") ||
    url.pathname.endsWith(".css");

  if (isAppCode) {
    event.respondWith(
      fetch(req, { cache: "no-cache" })
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return resp;
        })
        .catch(async () => {
          return (
            (await caches.match(req)) ||
            (await caches.match(req, { ignoreSearch: true })) ||
            (req.mode === "navigate" ? await caches.match("./index.html") : undefined)
          );
        })
    );
    return;
  }

  // Static images/icons: Cache-First with background refresh
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return resp;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
