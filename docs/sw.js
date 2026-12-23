const APP_VERSION = '3.1.0';
const CACHE_NAME = `jdw-${APP_VERSION}`;
const MAX_RUNTIME_ENTRIES = 40;
const SHELL = [
  './',
  './index.html',
  `./style.css?v=${APP_VERSION}`,
  `./logic.js?v=${APP_VERSION}`,
  `./app.js?v=${APP_VERSION}`,
  './manifest.json',
  './icons/icon-192.svg',
  './assets/images/placeholder.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name))))
      .then(() => self.clients.claim())
  );
});

async function trimCache(cache) {
  const keys = await cache.keys();
  const shellUrls = new Set(SHELL.map((path) => new URL(path, self.registration.scope).href));
  const removable = keys.filter((request) => !shellUrls.has(request.url));
  const excess = removable.length - MAX_RUNTIME_ENTRIES;
  await Promise.all(removable.slice(0, Math.max(0, excess)).map((request) => cache.delete(request)));
}

async function networkFirstFeed(request) {
  const cache = await caches.open(CACHE_NAME);
  const key = new URL(request.url);
  key.search = '';
  try {
    const response = await fetch(request, { cache: 'no-store' });
    if (response.ok) await cache.put(key.href, response.clone());
    return response;
  } catch (error) {
    const cached = await cache.match(key.href);
    if (cached) return cached;
    throw error;
  }
}

async function cacheFirstSameOrigin(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok && response.type === 'basic') {
    await cache.put(request, response.clone());
    await trimCache(cache);
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('/data/deals.json') || url.pathname.endsWith('/data/finished_auctions.json')) {
    event.respondWith(networkFirstFeed(event.request));
    return;
  }
  event.respondWith(cacheFirstSameOrigin(event.request));
});
