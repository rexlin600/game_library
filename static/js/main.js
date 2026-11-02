import { createApp } from 'vue';
import axios from 'axios';
import { configureAxios } from './lib/api.js';
import { createAppSetup } from './composables/app-setup.js?v=20261102-1';

configureAxios(axios);

const app = createApp({ setup: createAppSetup });
app.mount('#app');

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.getRegistrations().then((registrations) => {
    for (const registration of registrations) registration.unregister();
  }).catch((err) => console.warn('ServiceWorker unregister error:', err));
}
if ('caches' in window) {
  caches.keys().then((keys) => {
    for (const key of keys) caches.delete(key);
  }).catch(() => {});
}
