/* COP30 service worker (v2) — berbasis template PWA, prefix cache: cop30-
 *
 * - index.html (~17 MB) dilayani dari cache seketika. Pengecekan versi di latar belakang memakai
 *   permintaan BERSYARAT (If-None-Match / If-Modified-Since): bila tidak berubah, server menjawab 304
 *   tanpa isi, jadi tidak ada unduhan ulang 17 MB.
 * - Ikon/manifest bersifat opsional saat instalasi: satu berkas hilang tidak lagi menggagalkan instalasi.
 * - activate hanya menghapus cache berawalan PREFIX milik sendiri.
 * - Naikkan VERSION_NUM bila sw.js atau berkas selain index.html berubah.
 */
'use strict';

/* ===== KONFIGURASI ===== */
const PREFIX = 'cop30-';
const VERSION_NUM = 2;
const PAGE = new URL('index.html', self.registration.scope).href;
const ASSETS = [
  'manifest.webmanifest',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/icon-maskable-512.png',
  'icons/apple-touch-icon.png',
  'icons/favicon.svg'
].map(p => new URL(p, self.registration.scope).href);
const EXTRA_HOSTS = ['cdnjs.cloudflare.com'];   // JSZip
/* ===== AKHIR KONFIGURASI ===== */

const CACHE = PREFIX + 'v' + VERSION_NUM;

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.add(new Request(PAGE, { cache: 'reload' }));          // wajib
    await Promise.all(ASSETS.map(u => cache.add(new Request(u, { cache: 'reload' })).catch(() => {})));
    try {
      await cache.add(new Request('https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js', { mode: 'no-cors' }));
    } catch (_) { /* opsional */ }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith(PREFIX) && k !== CACHE).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

async function revalidate(cache, cached) {
  if (!cached) return;
  const etag = cached.headers.get('etag');
  const lm = cached.headers.get('last-modified');
  if (!etag && !lm) return;                       // tanpa validator: jangan mengunduh 17 MB tiap buka
  const headers = new Headers();
  if (etag) headers.set('If-None-Match', etag); else headers.set('If-Modified-Since', lm);
  const res = await fetch(PAGE, { headers, cache: 'no-store' });
  if (res.status === 304 || !res.ok) return;     // tidak berubah → tidak ada unduhan isi
  await cache.put(PAGE, res);
  for (const c of await self.clients.matchAll({ type: 'window' })) c.postMessage({ type: 'updated' });
}

async function appPage(event) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(PAGE);
  if (cached) {
    event.waitUntil(revalidate(cache, cached).catch(() => {}));
    return cached;
  }
  try {
    const res = await fetch(PAGE);
    if (res.ok) event.waitUntil(cache.put(PAGE, res.clone()).catch(() => {}));
    return res;
  } catch (_) {
    return new Response('Offline, dan aplikasi belum tersimpan. Buka sekali saat online.',
      { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  }
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const same = url.origin === self.location.origin;
  if (!same && !EXTRA_HOSTS.includes(url.hostname)) return;

  if (same && (req.mode === 'navigate' || url.href === PAGE || url.pathname.endsWith('/'))) {
    event.respondWith(appPage(event));
    return;
  }
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);       // hanya cache milik sendiri
    const hit = await cache.match(req);
    if (hit) return hit;
    try {
      const res = await fetch(req);
      if (res.ok || res.type === 'opaque') event.waitUntil(cache.put(req, res.clone()).catch(() => {}));
      return res;
    } catch (_) {
      return Response.error();
    }
  })());
});
