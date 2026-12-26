/**
 * docs/sw.js — Service Worker for Offline Reading & Auto-Update Caching
 *
 * Strategy:
 * - App Shell (index.html, style.css, markdown.js, app.js, icons): Cached immediately
 *   so the app opens instantaneously even with zero signal.
 * - News Data (index.json & *.md articles): Network-First! Always fetches the newest
 *   push from GitHub when online, while saving a copy to cache for offline MRT/flight reading.
 */

const CACHE_NAME = "malaysian-news-pwa-v1";
const APP_SHELL = [
  "./",
  "./index.html",
  "./style.css",
  "./markdown.js",
  "./app.js",
  "./manifest.json",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/apple-touch-icon.png",
  "./icons/favicon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL))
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
  const isNewsContent =
    url.pathname.endsWith(".json") || url.pathname.endsWith(".md");

  if (isNewsContent) {
    // Network-First for news catalog & Markdown articles -> always fresh when online!
    event.respondWith(
      fetch(req)
        .then((resp) => {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          return resp;
        })
        .catch(() => caches.match(req, { ignoreSearch: true }))
    );
    return;
  }

  // Stale-While-Revalidate for App Shell UI files
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((resp) => {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          return resp;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
