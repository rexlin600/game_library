import { ref } from 'vue';
import axios from 'axios';
import {
  COMMON_OPTIONS_KEY,
  COMMON_OPTIONS_SESSION_KEY,
  FALLBACK_FILTER_TAB_PLATFORMS,
  FALLBACK_FILTER_TAB_TO_SYNC,
  FALLBACK_FILTER_TAB_ALIASES,
  HARDWARE_TOTAL_KEY,
  PLATFORM_COUNTS_KEY,
} from './constants.js';
import { API_BASE, onceInflight } from './api.js';
import { readJsonCache, writeJsonCache } from './cache.js';

export function createCatalogState() {
const commonCatalog = ref(readJsonCache(COMMON_OPTIONS_KEY));
const hardwareTotalCount = ref(Number(localStorage.getItem(HARDWARE_TOTAL_KEY) || 0) || 0);
const cachedPlatformCounts = readJsonCache(PLATFORM_COUNTS_KEY, {}) || {};
const platformNavCounts = ref(
  cachedPlatformCounts.platforms && typeof cachedPlatformCounts.platforms === 'object'
    ? cachedPlatformCounts.platforms
    : cachedPlatformCounts
);
const platformNavTotal = ref(Number(cachedPlatformCounts.total) || 0);

const applyCommonCatalog = (payload) => {
  if (!payload || typeof payload !== 'object') return;
  commonCatalog.value = payload;
  writeJsonCache(COMMON_OPTIONS_KEY, payload);
};

const catalogList = (key, fallback) => {
  const list = commonCatalog.value && commonCatalog.value[key];
  return Array.isArray(list) && list.length ? list : fallback;
};

const catalogDefaults = () => (commonCatalog.value && commonCatalog.value.defaults) || {};
const catalogDefault = (key, fallback) => {
  const value = catalogDefaults()[key];
  return (value !== undefined && value !== null && value !== '') ? value : fallback;
};
const defaultFilterTab = () => catalogDefault('filter_tab', 'PSN');
const hardwareCategoryAll = () => catalogDefault('hardware_category_all', '全部');

const FALLBACK_FILTER_TAB_PLATFORMS = {
  PSN: ['PlayStation 5', 'PlayStation 4', 'PlayStation', 'PS5', 'PS4', 'PS3', 'PSV', 'PSN', 'PS'],
  Switch: ['Nintendo Switch', 'Nintendo Switch 2', 'NS', 'Switch', 'Nintendo'],
  Steam: ['PC / Steam', 'Steam', 'PC', 'Windows'],
  Xbox: ['Xbox Series X|S', 'Xbox One', 'Xbox 360', 'Xbox'],
  Epic: ['PC / Epic', 'Epic Games', 'Epic']
};
const FALLBACK_FILTER_TAB_TO_SYNC = {
  PSN: 'PSN', Switch: 'NINTENDO', Steam: 'STEAM', Xbox: 'XBOX', Epic: 'EPIC'
};
const FALLBACK_FILTER_TAB_ALIASES = {
  psn: 'PSN', playstation: 'PSN', ps: 'PSN',
  switch: 'Switch', 'nintendo switch': 'Switch', ns: 'Switch', nintendo: 'Switch',
  steam: 'Steam', 'pc / steam': 'Steam', 'pc/steam': 'Steam',
  xbox: 'Xbox', 'xbox series x|s': 'Xbox', 'xbox series': 'Xbox', 'xbox one': 'Xbox', 'xbox 360': 'Xbox',
  epic: 'Epic', 'epic games': 'Epic', 'pc / epic': 'Epic', 'pc/epic': 'Epic'
};

const resolveFilterTab = (platformStr) => {
  const raw = String(platformStr || '').trim();
  if (!raw) return null;
  const map = (commonCatalog.value && commonCatalog.value.filter_tab_platforms) || FALLBACK_FILTER_TAB_PLATFORMS;
  if (map[raw]) return raw;
  const aliases = (commonCatalog.value && commonCatalog.value.filter_tab_query_aliases) || FALLBACK_FILTER_TAB_ALIASES;
  if (aliases[raw.toLowerCase()]) return aliases[raw.toLowerCase()];
  for (const [tab, names] of Object.entries(map)) {
    if (Array.isArray(names) && names.indexOf(raw) !== -1) return tab;
  }
  return null;
};

const collectionPlatformsForFilter = (platformStr) => {
  const tab = resolveFilterTab(platformStr);
  const map = (commonCatalog.value && commonCatalog.value.filter_tab_platforms) || FALLBACK_FILTER_TAB_PLATFORMS;
  return (tab && map[tab]) ? map[tab] : [];
};

const resolveSyncPlatformCode = (label) => {
  const raw = String(label || '').trim();
  if (!raw) return null;
  const tabToSync = (commonCatalog.value && commonCatalog.value.filter_tab_to_sync) || FALLBACK_FILTER_TAB_TO_SYNC;
  const upper = raw.toUpperCase();
  const syncCodes = Object.values(tabToSync);
  if (syncCodes.indexOf(upper) !== -1) return upper;
  const extra = (commonCatalog.value && commonCatalog.value.sync_platforms) || ['STEAM', 'EPIC', 'PSN', 'XBOX', 'NINTENDO'];
  if (extra.indexOf(upper) !== -1) return upper;
  const tab = resolveFilterTab(raw);
  if (tab && tabToSync[tab]) return tabToSync[tab];
  return null;
};

const loadCommonOptions = async () => {
  if (sessionStorage.getItem(COMMON_OPTIONS_SESSION_KEY)) return;
  try {
    const res = await onceInflight('common:options', () => axios.get(`${API_BASE}/common/options`));
    if (res && res.data) {
      applyCommonCatalog(res.data);
      try { sessionStorage.setItem(COMMON_OPTIONS_SESSION_KEY, res.data.revision || '1'); } catch (e) {}
    }
  } catch (e) {
    console.warn('公共枚举加载失败，使用本地缓存或内置选项', e);
  }
};

  return {
    commonCatalog,
    hardwareTotalCount,
    platformNavCounts,
    platformNavTotal,
    applyCommonCatalog,
    catalogList,
    catalogDefaults,
    catalogDefault,
    defaultFilterTab,
    hardwareCategoryAll,
    resolveFilterTab,
    collectionPlatformsForFilter,
    resolveSyncPlatformCode,
    loadCommonOptions,
  };
}
