/**
 * docs/sw.js — Service Worker for Offline Reading & Honest Sync Verification
 *
 * Key Feature:
 * - When `app.js` checks `./index.json?live=1...`, we go DIRECTLY to the network
 *   without hiding network failures—so the user ALWAYS sees an honest
 *   "🟢 Up to date" vs "🟠 Offline / Wi-Fi Error (Cached)" indicator!
 * - For normal article loads when offline, serves the saved cache with header
 *   `X-Served-From: sw-cache` so the UI clearly tells the user they're viewing a saved copy.
 */

const CACHE_NAME = "daily-news-pwa-v6";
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
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)));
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

  const isNewsContent = url.pathname.endsWith(".json") || url.pathname.endsWith(".md");
  if (isNewsContent) {
    event.respondWith(
      fetch(req)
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
