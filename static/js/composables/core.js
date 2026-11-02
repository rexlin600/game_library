/**
 * Core module
 */
export function createCore(state) {
  const {
    API_BASE,
    COMMON_OPTIONS_SESSION_KEY,
    FALLBACK_FILTER_TAB_PLATFORMS,
    HARDWARE_TOTAL_KEY,
    PLATFORM_COUNTS_KEY,
    READY_STATUS_SESSION_KEY,
    SIDEBAR_STATS_KEY,
    apiFailMsg,
    applyCommonCatalog,
    axios,
    catalogDefault,
    catalogDefaults,
    catalogList,
    closeAllDrawers,
    collectionPlatformsForFilter,
    commonCatalog,
    computed,
    defaultFilterTab,
    hardwareCategoryAll,
    hardwareTotalCount,
    loadCommonOptions,
    nextTick,
    onMounted,
    onceInflight,
    platformNavCounts,
    platformNavTotal,
    readJsonCache,
    ref,
    removeToast,
    resolveFilterTab,
    resolveSyncPlatformCode,
    showAddDrawer,
    showAddHardwareDrawer,
    showGameCalibrationDrawer,
    showHardwareCalibrationDrawer,
    writeJsonCache
  } = state;

const refreshIcons = () => {
  nextTick(() => {
    if (window.lucide) lucide.createIcons();
  });
};

// 在 Vue 首次渲染前恢复路由，避免先闪现默认海报墙再跳转到目标页。
const getInitialRouteState = () => {
  let hash = window.location.hash || '';
  if (!hash) {
    try {
      hash = localStorage.getItem('game_vault_last_hash') || '';
    } catch (e) {}
  }

  const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
  const params = new URLSearchParams(queryPart);
  const tab = defaultFilterTab();
  const hwAll = hardwareCategoryAll();
  const sub = params.get('sub') || '';
  if (hash.startsWith('#/stats') || hash === '#stats') {
    return { view: 'stats_view', platform: tab, media: '', sub: '', authPlatform: tab, hardwareCategory: hwAll, hardwareStatus: '' };
  }
  if (hash.startsWith('#/auth') || hash === '#auth') {
    return { view: 'auth_view', platform: tab, media: '', sub: '', authPlatform: params.get('platform') || tab, hardwareCategory: hwAll, hardwareStatus: '' };
  }
  if (hash.startsWith('#/game/') || hash.startsWith('#game-')) {
    return { view: 'detail', platform: params.get('platform') || '', media: params.get('media') || '', sub, authPlatform: tab, hardwareCategory: hwAll, hardwareStatus: '' };
  }
  if (hash.startsWith('#/hardware/') || hash.startsWith('#hardware-')) {
    return { view: 'hardware_detail', platform: '', media: '', sub: '', authPlatform: tab, hardwareCategory: hwAll, hardwareStatus: '' };
  }
  if (hash.startsWith('#/hardware') || hash.startsWith('#hardware')) {
    return { view: 'hardware_home', platform: '', media: '', sub: '', authPlatform: tab, hardwareCategory: params.get('category') || hwAll, hardwareStatus: params.get('status') || '' };
  }
  return { view: 'home', platform: params.get('platform') || '', media: params.get('media') || '', sub, authPlatform: tab, hardwareCategory: hwAll, hardwareStatus: '' };
};

const initialRouteState = getInitialRouteState();

// 核心全局视图与路由筛选状态
const currentView = ref(initialRouteState.view);
const selectedPlatform = ref(initialRouteState.platform);
const selectedMedia = ref(initialRouteState.media);
// 平台内二级 Tab（PSN: PS4/PS5/Plus+，Switch: NS/NS2），随路由 Hash 保持
const selectedSubTab = ref(initialRouteState.sub || '');
const selectedSort = ref(catalogDefault('sort_by', 'play_hours_desc'));
const searchQuery = ref('');
const authPlatformTab = ref(initialRouteState.authPlatform);
const games = ref([]);
const loading = ref(true);
const activeGame = ref(null);
const previewImageUrl = ref(null);


  return {
    activeGame, authPlatformTab, currentView, games, getInitialRouteState, initialRouteState, loading, previewImageUrl, refreshIcons, searchQuery, selectedMedia, selectedPlatform, selectedSort, selectedSubTab
  };
}
