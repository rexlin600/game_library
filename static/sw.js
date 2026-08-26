// 自动注销与清理旧版 ServiceWorker 缓存，防止本地开发端口变更或网络请求被异常拦截
self.addEventListener('install', (e) => {
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k))))
      .then(() => self.registration.unregister())
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  // 直接直通网络，不拦截不阻塞
  return;
});
