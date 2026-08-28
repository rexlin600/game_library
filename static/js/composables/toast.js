import { ref, nextTick } from 'vue';

export function createToast(refreshIcons) {
const toasts = ref([]);
let toastSeq = 0;

const showToast = (message, type = 'success', duration = 2800) => {
  const id = ++toastSeq;
  toasts.value.push({ id, message, type });
  nextTick(() => refreshIcons());
  setTimeout(() => {
    removeToast(id);
  }, duration);
};

const removeToast = (id) => {
  toasts.value = toasts.value.filter(t => t.id !== id);
  nextTick(() => refreshIcons());
};


  return { toasts, showToast, removeToast };
}
