// 彻底清理并注销 ServiceWorker，直通所有网络请求
self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      if ('caches' in self) {
        const keys = await caches.keys();
        await Promise.all(keys.map((k) => caches.delete(k)));
      }
      await self.registration.unregister();
      await self.clients.claim();
    })()
  );
});
