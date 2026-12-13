/* COP30 service worker.
 *
 * - index.html (the app, about 17 MB with its embedded data) is served from the cache at once,
 *   then checked against the network in the background (stale-while-revalidate). When a new copy
 *   has been stored, open pages are told so they can offer a reload.
 * - Icons, manifest and the JSZip script are cached at install and served cache-first.
 * - Bump VERSION when this file or any cached asset other than index.html changes.
 */
'use strict';

const VERSION = '1.0.0';
const PREFIX = 'cop30-';
const CACHE = PREFIX + VERSION;
const SCOPE = self.registration.scope;                 // ends with "/", e.g. https://user.github.io/COP30/
const PAGE = new URL('index.html', SCOPE).href;
const JSZIP = 'https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js';
const ASSETS = [
  'manifest.webmanifest',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/icon-maskable-512.png',
  'icons/apple-touch-icon.png',
  'icons/favicon.svg',
].map(p => new URL(p, SCOPE).href);

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.add(new Request(PAGE, { cache: 'reload' }));      // install fails if the app cannot be fetched
    await cache.addAll(ASSETS);
    try { await cache.add(new Request(JSZIP, { mode: 'cors', credentials: 'omit' })); } catch (_) { /* optional */ }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(PREFIX) && name !== CACHE) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) {
    if (req.mode === 'navigate' || url.href === PAGE) {
      event.respondWith(appPage(event));
    } else {
      event.respondWith(cacheFirst(req));
    }
  } else if (url.href === JSZIP) {
    event.respondWith(cacheFirst(new Request(JSZIP, { mode: 'cors', credentials: 'omit' })));
  }
});

async function appPage(event) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(PAGE);
  const refresh = fetch(PAGE, { cache: 'no-cache' }).then(async res => {
    if (!res || !res.ok) return res;
    if (!sameVersion(cached, res)) {
      await cache.put(PAGE, res.clone());
      if (cached) await tellPages();
    }
    return res;
  }).catch(() => null);
  if (cached) {
    event.waitUntil(refresh);
    return cached;
  }
  return (await refresh) || new Response('Offline, and the app has not been stored yet. Open it once while online.',
    { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}

function sameVersion(a, b) {
  if (!a) return false;
  const ea = a.headers.get('etag'), eb = b.headers.get('etag');
  if (ea && eb) return ea === eb;
  const la = a.headers.get('last-modified'), lb = b.headers.get('last-modified');
  return !!(la && lb && la === lb);
}

async function tellPages() {
  for (const client of await self.clients.matchAll({ type: 'window' })) client.postMessage({ type: 'updated' });
}

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  try {
    const res = await fetch(req);
    if (res && res.ok && (res.type === 'basic' || res.type === 'cors')) await cache.put(req, res.clone());
    return res;
  } catch (err) {
    return Response.error();
  }
}
