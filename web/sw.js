/* Service Worker：缓存静态资源，离线也能打开页面外壳 */
const CACHE = 'pork-stall-v1';
const ASSETS = [
  '/web/index.html',
  '/web/order.html',
  '/web/style.css',
  '/web/api.js',
  '/web/vendor/vue.global.prod.js',
  '/web/manifest.json',
  '/web/icon.svg',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  // 只处理静态资源；API 请求永远走网络（数据要实时）
  if (e.request.method === 'GET' && url.pathname.startsWith('/web/')) {
    // 网络优先：在线时永远拿最新版本，断网时用缓存兜底
    e.respondWith(
      fetch(e.request).then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return res;
      }).catch(() => caches.match(e.request))
    );
  }
});
