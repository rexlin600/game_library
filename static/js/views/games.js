/**
 * Games module
 */
export function createGames(state) {
  const {
    API_BASE,
    COMMON_OPTIONS_SESSION_KEY,
    FALLBACK_FILTER_TAB_PLATFORMS,
    HARDWARE_TOTAL_KEY,
    PLATFORM_COUNTS_KEY,
    READY_STATUS_SESSION_KEY,
    SIDEBAR_STATS_KEY,
    accountInitial,
    accountNumber,
    accountText,
    activeGame,
    activeHardware,
    apiFailMsg,
    applyCommonCatalog,
    applyHardwareCalibration,
    applyPlatformAccountEnvelope,
    authPlatformTab,
    authorizeAndOpenExternal,
    axios,
    backToHardwareHome,
    cancelInlineHardwareAssetEdit,
    cancelInlineHardwareProfileEdit,
    catalogDefault,
    catalogDefaults,
    catalogList,
    closeAllDrawers,
    closePlatformSyncModal,
    collectionPlatformsForFilter,
    commonCatalog,
    computed,
    confirmation,
    connectEpicAccount,
    connectNintendoAccount,
    connectSteamAccount,
    createIdlePlatformSyncState,
    currentHardwareQueryKey,
    currentHardwareStatusLabel,
    currentPlatformAccount,
    currentPlatformSessionError,
    currentPlatformSyncType,
    currentView,
    customHwChannel,
    defaultFilterTab,
    deleteHardware,
    deleteInlineHardwareAsset,
    epicAuthorizationCode,
    epicAuthorizationFeedback,
    epicAuthorizationInput,
    epicConnecting,
    fetchAllPlatformsReadyStatus,
    fetchCurrentPlatformAccount,
    fetchCurrentPlatformSyncStatus,
    fetchHardware,
    formatSyncDate,
    games,
    getHardwareStatusBadgeClass,
    getHardwareStatusDotClass,
    getHardwareStatusLabel,
    getHardwareTotalValue,
    getInitialRouteState,
    getPlatformDisplayLabel,
    handleHardwareContainerScroll,
    hardwareCalibrationKeyword,
    hardwareCalibrationLoading,
    hardwareCalibrationResults,
    hardwareCalibrationSaving,
    hardwareCalibrationSearched,
    hardwareCategoryAll,
    hardwareCategoryOptions,
    hardwareConditionOptions,
    hardwareCurrentPage,
    hardwareFetchSeq,
    hardwareFormData,
    hardwareList,
    hardwareLoading,
    hardwareLoadingMore,
    hardwareObserver,
    hardwarePageSize,
    hardwarePurchaseChannels,
    hardwareScrapeKeyword,
    hardwareScrapeLoading,
    hardwareScrapeResults,
    hardwareScrapeSearched,
    hardwareScrollContainer,
    hardwareScrollSentinel,
    hardwareStatusOptions,
    hardwareSubmitting,
    hardwareTotalCount,
    hasMoreHardware,
    initHardwareFormData,
    initialRouteState,
    inlineCustomHwChannel,
    inlineEditingHardwareAssetId,
    inlineEditingHardwareProfile,
    inlineHardwareAssetForm,
    inlineHardwareProfileForm,
    inlineSelectedHwChannel,
    isCurrentPlatformReadyToSync,
    isPlatformBindingInProgress,
    lastHardwareQueryKey,
    loadAuthSurface,
    loadCommonOptions,
    loadMoreHardware,
    loading,
    nextTick,
    nintendoAuthorizationFeedback,
    nintendoAuthorizationLoading,
    nintendoAuthorizationUrl,
    nintendoConnecting,
    nintendoRedirectUrl,
    nintendoSessionId,
    nintendoSessionInput,
    onMounted,
    onSelectHardwareCategory,
    onceInflight,
    openAddHardwareDrawer,
    openAuthViewForPlatform,
    openCurrentPlatformSyncModal,
    openEpicAuthorization,
    openExternalAuthorization,
    openHardwareCalibrationDrawer,
    openHardwareDetail,
    openNintendoAuthorization,
    openXboxAuthorization,
    platformAccountsMap,
    platformNavCounts,
    platformNavTotal,
    platformReadyMap,
    platformSyncModalLoading,
    platformSyncProgressPercent,
    platformSyncState,
    platformSyncStatesMap,
    platformSyncSummary,
    platformSyncTimer,
    pollCurrentPlatformSyncStatus,
    previewImageUrl,
    psnConnecting,
    psnTokenInput,
    readJsonCache,
    ref,
    refreshIcons,
    removeToast,
    requestConfirmation,
    resetPlatformSyncState,
    resolveConfirmation,
    resolveFilterTab,
    resolveSyncPlatformCode,
    saveInlineHardwareAsset,
    saveInlineHardwareProfile,
    savingInlineHardwareAsset,
    savingInlineHardwareProfile,
    searchHardwareCalibration,
    searchHardwareScrape,
    searchQuery,
    selectHardwareScrapeItem,
    selectHardwareStatus,
    selectedHardwareCalibrationItem,
    selectedHardwareCategory,
    selectedHardwareStatus,
    selectedHwChannel,
    selectedMedia,
    selectedPlatform,
    selectedSort,
    selectedSubTab,
    setPlatformSyncFailure,
    setupHardwareIntersectionObserver,
    showAddDrawer,
    showAddHardwareDrawer,
    showGameCalibrationDrawer,
    showGuideScrapeDrawer,
    showHardwareCalibrationDrawer,
    showHardwareStatusDropdown,
    showPlatformSyncModal,
    showToast,
    startCurrentPlatformSync,
    startInlineHardwareAssetEdit,
    startInlineHardwareProfileEdit,
    steamApiKeyInput,
    steamAuthorizationFeedback,
    steamConnecting,
    steamIdInput,
    submitCreateHardware,
    submitNintendoTokenAndSync,
    submitPsnTokenAndSync,
    submitSteamIdAndSync,
    submitXboxKeyAndSync,
    syncCompletionNotificationArmed,
    toasts,
    toggleHardwareStatusDropdown,
    totalHardware,
    totalHardwarePages,
    unbindCurrentPlatformAccount,
    watch,
    writeJsonCache,
    xboxApiKeyInput,
    xboxConnecting
  } = state;

const statsDefaults = { global_total_games: 0, global_total_collections: 0, physical_count: 0, digital_count: 0, total_games: 0, total_cost_cny: 0, game_cost_cny: 0, hardware_cost_cny: 0, total_hardware_count: 0, total_hardware_assets: 0, total_play_hours: 0, hardware_status_distribution: {}, hardware_active_count: 0, hardware_idle_count: 0, hardware_collected_count: 0, hardware_repairing_count: 0, hardware_sold_count: 0, platform_distribution: {}, media_distribution: {} };
const cachedStats = readJsonCache(SIDEBAR_STATS_KEY);
const stats = ref(cachedStats && typeof cachedStats === 'object' ? { ...statsDefaults, ...cachedStats } : statsDefaults);
if (!hardwareTotalCount.value && stats.value.total_hardware_count) {
  hardwareTotalCount.value = Number(stats.value.total_hardware_count) || 0;
}

// 滚动分页状态 (每排8个，每次查询3排，共24个)
const currentPage = ref(1);
const pageSize = ref(24);
const totalGames = ref(0);
const totalPages = ref(1);
const loadingMore = ref(false);
const scrollContainer = ref(null);
const scrollSentinel = ref(null);
const gameListScrollTop = ref(0);
let observer = null;
let fetchSeq = 0;

const hasMore = computed(() => {
  return games.value.length < totalGames.value;
});

const platformTabs = computed(() => catalogList('filter_tabs', [
  { label: 'PSN', value: 'PSN' },
  { label: 'Switch', value: 'Switch' },
  { label: 'Steam', value: 'Steam' },
  { label: 'Xbox', value: 'Xbox' },
  { label: 'Epic', value: 'Epic' },
]));

const isAllGamesNav = computed(() => {
  const onGamesSurface = currentView.value === 'home' || currentView.value === 'detail';
  return onGamesSurface && !(selectedPlatform.value && String(selectedPlatform.value).trim());
});

const mediaFilterOptions = computed(() => {
  const filters = commonCatalog.value && commonCatalog.value.media_filters_by_tab;
  const p = (selectedPlatform.value || '').trim();
  if (!p) {
    if (filters && filters.all) return filters.all;
    return [
      { label: '全部介质', value: '' },
      { label: '实体光盘', value: '实体光盘' },
      { label: '实体卡带', value: '实体卡带' },
      { label: '数字版', value: '数字版' },
      { label: '典藏限定', value: '典藏限定' }
    ];
  }
  const tab = resolveFilterTab(p) || p;
  if (filters) {
    return filters[tab] || filters.all;
  }
  if (tab === 'Switch') {
    return [
      { label: '全部介质', value: '' },
      { label: '实体卡带', value: '实体卡带' },
      { label: '数字版', value: '数字版' },
      { label: '典藏限定', value: '典藏限定' }
    ];
  } else if (tab === 'PSN' || tab === 'Xbox') {
    return [
      { label: '全部介质', value: '' },
      { label: '实体光盘', value: '实体光盘' },
      { label: '数字版', value: '数字版' },
      { label: '典藏限定', value: '典藏限定' }
    ];
  } else if (tab === 'Steam' || tab === 'Epic') {
    return [
      { label: '全部介质', value: '' },
      { label: '数字版', value: '数字版' }
    ];
  }
  return [
    { label: '全部介质', value: '' },
    { label: '实体光盘', value: '实体光盘' },
    { label: '实体卡带', value: '实体卡带' },
    { label: '数字版', value: '数字版' },
    { label: '典藏限定', value: '典藏限定' }
  ];
});

// 平台内二级 Tab：PSN 区分 PS4/PS5/Plus+ 会员库，Switch 区分 NS/NS2 机型
const SUB_TAB_RESOLVERS = {
  PS4: { label: 'PS4', value: 'PS4', platform: 'PlayStation 4' },
  PS5: { label: 'PS5', value: 'PS5', platform: 'PlayStation 5' },
  Plus: { label: 'Plus+', value: 'Plus', channel: 'PlayStation Plus' },
  XB_OWNED: { label: '已购买', value: 'Owned', channel: 'Xbox Store' },
  XGP: { label: 'XGP', value: 'XGP', channel: 'Xbox Game Pass' },
  NS: { label: 'NS', value: 'NS', platform: 'Nintendo Switch' },
  NS2: { label: 'NS2', value: 'NS2', platform: 'Nintendo Switch 2' }
};

const subTabOptions = computed(() => {
  const tab = resolveFilterTab(selectedPlatform.value || '');
  if (tab === 'PSN') {
    return [
      { label: '全部', value: '' },
      SUB_TAB_RESOLVERS.PS4,
      SUB_TAB_RESOLVERS.PS5,
      SUB_TAB_RESOLVERS.Plus
    ];
  }
  if (tab === 'Xbox') {
    return [
      { label: '全部', value: '' },
      SUB_TAB_RESOLVERS.XB_OWNED,
      SUB_TAB_RESOLVERS.XGP
    ];
  }
  if (tab === 'Switch') {
    return [
      { label: '全部', value: '' },
      SUB_TAB_RESOLVERS.NS,
      SUB_TAB_RESOLVERS.NS2
    ];
  }
  return [];
});

const copiedText = ref('');
const editingGameTitle = ref(false);
const gameTitleDraft = ref('');
const savingGameTitle = ref(false);
let toastTimer = null;

const calibrationKeyword = ref('');
const calibrationLoading = ref(false);
const calibrationSaving = ref(false);
const calibrationSearched = ref(false);
const calibrationSource = ref(catalogDefault('scrape_source', 'ALL'));
const calibrationResults = ref([]);
const selectedCalibrationItem = ref(null);

const scrapeKeyword = ref('');
const scrapeLoading = ref(false);
const scrapeSearched = ref(false);
const scrapeSource = ref(catalogDefault('scrape_source', 'ALL'));
const scrapeSourceOptions = computed(() => catalogList('scrape_sources', [
  { label: '智能聚合', value: 'ALL' },
  { label: 'IGDB', value: 'IGDB' },
  { label: 'RAWG', value: 'RAWG' },
  { label: '索尼 PlayStation', value: 'PLAYSTATION' },
  { label: '任天堂 Nintendo', value: 'NINTENDO' },
  { label: '微软 Xbox', value: 'XBOX' },
  { label: 'Steam', value: 'STEAM' }
]));

const scrapeResults = ref([]);
const showAllScrapeResults = ref(false);
const selectedScrapeItem = ref(null);
const submitting = ref(false);

const selectedPurchaseChannel = ref(catalogDefault('purchase_channel', '拼多多'));
const customPurchaseChannel = ref('');

const initFormData = () => {
  const d = catalogDefaults();
  return {
  title: '',
  original_title: '',
  summary: '',
  cover_url: '',
  banner_url: '',
  release_date: null,
  developer: '',
  publisher: '',
  genres: '',
  critic_rating: null,
  igdb_id: null,
  director: '',
  protagonist: '',
  franchise: '',
  story_duration: '',
  completion_duration: '',
  age_rating: '',
  official_price: '',
  screenshots: '',
  collection: {
    platform: d.platform || 'PlayStation 5',
    media_type: d.media_type || '实体光盘',
    region: d.region || '港区',
    reference_price: '',
    purchase_currency: d.currency || 'CNY',
    purchase_platform: d.purchase_channel || '拼多多',
    purchase_date: new Date().toISOString().split('T')[0]
  }
};
};

const formData = ref(initFormData());

// 新增和详情内联编辑共用同一套枚举显示，避免图标、顺序或取值出现分叉。
const collectionPlatformOptions = computed(() => catalogList('platforms', [
  { value: 'PlayStation 5', label: '🎮 PlayStation 5' },
  { value: 'PlayStation 4', label: '🎮 PlayStation 4' },
  { value: 'Nintendo Switch', label: '🔴 Nintendo Switch' },
  { value: 'Nintendo Switch 2', label: '🔴 Nintendo Switch 2' },
  { value: 'Xbox Series X|S', label: '🟢 Xbox Series X|S' },
  { value: 'PC / Steam', label: '🖥️ PC / Steam' },
  { value: 'PC / Epic', label: '🖥️ PC / Epic' }
]));
const collectionRegionOptions = computed(() => catalogList('regions', [
  { value: '港区', label: '🇭🇰 港区' },
  { value: '日区', label: '🇯🇵 日区' },
  { value: '国行', label: '🇨🇳 国行' },
  { value: '台区', label: '🇨🇳 台区' },
  { value: '美区', label: '🇺🇸 美区' },
  { value: '欧区', label: '🇪🇺 欧区' },
  { value: '韩区', label: '🇰🇷 韩区' },
  { value: '全区', label: '🌐 全区' }
]));

const inlineEditingCollectionId = ref(null);
const inlineCollectionForm = ref(null);
const savingInlineCollection = ref(false);

const getPlatformIcon = (p) => {
  if (!p) return 'layout-grid';
  if (p.includes('PlayStation') || p.includes('PS')) return 'gamepad-2';
  if (p.includes('Switch') || p.includes('NS')) return 'layers';
  if (p.includes('Xbox')) return 'box';
  if (p.includes('PC') || p.includes('Steam')) return 'monitor';
  return 'disc';
};

const selectMediaFilter = (val) => {
  closeAllDrawers();
  selectedMedia.value = val;
  currentPage.value = 1;
  const viewChanged = currentView.value === 'detail';
  if (viewChanged) currentView.value = 'home';
  state.syncRouteHash(viewChanged);
  fetchGames();
};

const selectSubTab = (val) => {
  closeAllDrawers();
  selectedSubTab.value = val;
  currentPage.value = 1;
  const viewChanged = currentView.value === 'detail';
  if (viewChanged) currentView.value = 'home';
  state.syncRouteHash(viewChanged);
  fetchGames();
};

const onSelectPlatform = (platform) => {
  closeAllDrawers();
  const viewChanged = currentView.value !== 'home';
  selectedPlatform.value = platform || defaultFilterTab();
  selectedMedia.value = '';
  selectedSubTab.value = '';
  searchQuery.value = '';
  selectedHardwareCategory.value = '';
  selectedHardwareStatus.value = '';
  currentPage.value = 1;
  if (viewChanged) currentView.value = 'home';
  state.syncRouteHash(viewChanged);
  fetchGames();
  refreshIcons();
};

const onSelectAllGames = () => {
  closeAllDrawers();
  const viewChanged = currentView.value !== 'home';
  selectedPlatform.value = '';
  selectedMedia.value = '';
  selectedSubTab.value = '';
  searchQuery.value = '';
  selectedHardwareCategory.value = '';
  selectedHardwareStatus.value = '';
  currentPage.value = 1;
  if (viewChanged) currentView.value = 'home';
  state.syncRouteHash(viewChanged);
  fetchGames();
  refreshIcons();
};

const showSortDropdown = ref(false);
const sortOptions = computed(() => catalogList('sort_options', [
  { label: '游玩时间', value: 'play_hours_desc' },
  { label: '最新入库', value: 'created_at_desc' },
  { label: '发售时间', value: 'release_date_desc' },
  { label: '参考价格', value: 'price_desc' },
  { label: '名称 (A-Z)', value: 'title_asc' },
  { label: '名称 (Z-A)', value: 'title_desc' }
]));

const currentSortLabel = computed(() => {
  const opt = sortOptions.value.find(o => o.value === selectedSort.value);
  return opt ? opt.label : '游玩时间';
});

const toggleSortDropdown = () => {
  showSortDropdown.value = !showSortDropdown.value;
  if (showSortDropdown.value) {
    setTimeout(() => refreshIcons(), 50);
  }
};

const selectSort = (val) => {
  selectedSort.value = val;
  showSortDropdown.value = false;
  onSortDropdownChange();
  setTimeout(() => refreshIcons(), 50);
};

const onSortDropdownChange = () => {
  closeAllDrawers();
  currentPage.value = 1;
  if (currentView.value === 'detail') currentView.value = 'home';
  fetchGames();
};

const handleSearchKeydown = (e) => {
  if (e.key === 'Enter') {
    e.preventDefault();
    instantSearch();
  }
};

const handleScrapeKeydown = (e) => {
  if (e.key === 'Enter') {
    e.preventDefault();
    searchScrape();
  }
};

const instantSearch = () => {
  clearTimeout(searchTimer);
  currentPage.value = 1;
  if (currentView.value === 'detail') currentView.value = 'home';
  if (currentView.value === 'hardware_home') {
    fetchHardware();
  } else {
    fetchGames();
  }
};

const clearSearch = () => {
  searchQuery.value = '';
  currentPage.value = 1;
  if (currentView.value === 'detail') currentView.value = 'home';
  if (currentView.value === 'hardware_home') {
    fetchHardware();
  } else {
    fetchGames();
  }
};

const refreshAll = () => refreshCurrentView();

const refreshCurrentView = async () => {
  if (currentView.value === 'hardware_home' || currentView.value === 'hardware_detail') {
    await fetchHardware();
  } else if (currentView.value === 'stats_view') {
    await fetchStats();
  } else if (currentView.value === 'auth_view') {
    await loadAuthSurface(true);
  } else if (currentView.value === 'home') {
    await fetchGames();
  }
};

const getMediaTypesForPlatform = (p) => {
  p = p || '';
  const tab = resolveFilterTab(p);
  const types = commonCatalog.value && commonCatalog.value.media_types;
  if (types) {
    if (tab === 'Switch') return types.cartridge_family || types.all || [];
    if (tab === 'PSN' || tab === 'Xbox') return types.disc_family || types.all || [];
    if (tab === 'Steam' || tab === 'Epic') return types.digital_only || types.all || [];
    return types.all || [];
  }
  if (tab === 'Switch') {
    return [
      { value: '实体卡带', label: '🕹️ 实体卡带' },
      { value: '数字版', label: '☁️ 数字版' },
      { value: '典藏限定', label: '✨ 典藏限定' }
    ];
  } else if (tab === 'PSN' || tab === 'Xbox') {
    return [
      { value: '实体光盘', label: '💿 实体光盘' },
      { value: '数字版', label: '☁️ 数字版' },
      { value: '典藏限定', label: '✨ 典藏限定' }
    ];
  } else if (tab === 'Steam' || tab === 'Epic') {
    return [
      { value: '数字版', label: '☁️ 数字版' }
    ];
  }
  return [
    { value: '实体光盘', label: '💿 实体光盘' },
    { value: '实体卡带', label: '🕹️ 实体卡带' },
    { value: '数字版', label: '☁️ 数字版' },
    { value: '典藏限定', label: '✨ 典藏限定' }
  ];
};

const getChannelsForPlatform = (p) => {
  p = p || '';
  const tab = resolveFilterTab(p);
  const channels = commonCatalog.value && commonCatalog.value.purchase_channels;
  if (channels) {
    if (tab === 'PSN') return channels.playstation || [];
    if (tab === 'Switch') return channels.nintendo || [];
    if (tab === 'Xbox') return channels.xbox || [];
    if (tab === 'Steam' || tab === 'Epic') return channels.pc || [];
  }
  let officialGroup = {
    group: '官方数字商店与平台',
    options: []
  };

  if (tab === 'PSN') {
    officialGroup.options = [
      { value: 'PlayStation Store', label: '🎮 PlayStation Store (PSN 官方商店)' },
      { value: 'PlayStation Plus', label: '🎮 PlayStation Plus (PS+ 会员库 / 会免)' }
    ];
  } else if (tab === 'Switch') {
    officialGroup.options = [
      { value: 'Nintendo eShop', label: '🔴 Nintendo eShop (任天堂官方商店)' }
    ];
  } else if (tab === 'Xbox') {
    officialGroup.options = [
      { value: 'Xbox Store', label: '🟢 Xbox Store (微软官方商店)' },
      { value: 'Xbox Game Pass', label: '🟢 Xbox Game Pass (XGP / XGPU 订阅库)' }
    ];
  } else if (tab === 'Steam' || tab === 'Epic') {
    officialGroup.options = [
      { value: 'Steam', label: '🖥️ Steam (PC 官方商店)' },
      { value: '小黑盒', label: '🖥️ 小黑盒 (Heybox)' },
      { value: '杉果游戏', label: '🖥️ 杉果游戏 (Sonkwo)' },
      { value: 'Epic Games Store', label: '🖥️ Epic Games Store' },
      { value: 'GOG.com', label: '🖥️ GOG.com (CDPR 官方无加密)' },
      { value: 'Ubisoft Connect', label: '🖥️ Ubisoft Connect (育碧官方)' },
      { value: 'EA App', label: '🖥️ EA App (EA 官方)' }
    ];
  }

  const commonRetail = {
    group: '主流电商零售平台',
    options: [
      { value: '拼多多', label: '🛒 拼多多 (百亿补贴)' },
      { value: '京东自营', label: '🛒 京东 (自营 / 旗舰店)' },
      { value: '淘宝/天猫', label: '🛒 淘宝 / 天猫' },
      { value: '闲鱼', label: '🛒 闲鱼 (二手转让)' },
      { value: '抖音电商', label: '🛒 抖音电商' }
    ]
  };

  const overseasAndOffline = {
    group: '海外代购与线下电玩店',
    options: [
      { value: '海外海淘', label: '✈️ 海外海淘 (日亚 / 美亚 / Play-Asia)' },
      { value: '线下电玩实体店', label: '🏪 线下电玩实体店' },
      { value: '其他', label: '➕ 其他渠道' }
    ]
  };

  return [officialGroup, commonRetail, overseasAndOffline].filter(g => g.options.length > 0);
};

const currentAvailableMediaTypes = computed(() => {
  return getMediaTypesForPlatform(formData.value.collection.platform);
});

const currentAvailablePurchaseChannels = computed(() => {
  return getChannelsForPlatform(formData.value.collection.platform);
});

const getPlayStatusLabel = (status) => {
  const list = commonCatalog.value && commonCatalog.value.play_statuses;
  if (Array.isArray(list)) {
    const hit = list.find(s => s.value === status);
    if (hit) return hit.label;
  }
  return ({
    unplayed: '未开始', playing: '游玩中', completed: '已通关', platinum: '已白金 / 全成就', abandoned: '已弃坑', sold: '已出售'
  }[status] || status || '未记录');
};

// 卡片上的游玩状态图标：Lucide 风格内联 SVG（stroke 描边，颜色由 play-status-ico--* 类控制）
const PLAY_STATUS_ICONS = {
  unplayed: '<circle cx="12" cy="12" r="9" stroke-dasharray="1 3"/>',
  playing: '<circle cx="12" cy="12" r="9"/><path d="m10.5 8.5 5.5 3.5-5.5 3.5z" fill="currentColor" stroke="none"/>',
  completed: '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.2 2.4 2.4 4.6-5"/>',
  platinum: '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
  abandoned: '<circle cx="12" cy="12" r="9"/><path d="M10 9v6"/><path d="M14 9v6"/>',
  sold: '<circle cx="12" cy="12" r="9"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 6v2"/><path d="M12 16v2"/>'
};

const getPlayStatusIconSvg = (status) => (
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${PLAY_STATUS_ICONS[status] || PLAY_STATUS_ICONS.unplayed}</svg>`
);

const getPlayStatusIconClass = (status) => `play-status-ico--${status || 'unplayed'}`;

const getPlayStatusColor = (status) => ({
  unplayed: 'collection-status--unplayed', playing: 'collection-status--playing', completed: 'collection-status--completed',
  platinum: 'collection-status--platinum', abandoned: 'collection-status--abandoned', sold: 'collection-status--sold'
}[status] || 'text-slate-800');

// 解析主线时长文案（"约 10 小时" / "约 20-30 小时"）为小时数，范围取中值
const parseStoryHours = (storyDuration) => {
  if (!storyDuration) return null;
  const nums = String(storyDuration).match(/\d+(?:\.\d+)?/g);
  if (!nums || !nums.length) return null;
  const values = nums.map(Number);
  return values.length > 1 ? (values[0] + values[values.length - 1]) / 2 : values[0];
};

// 卡片游玩时长配色：有主线时长按 游玩/主线 占比分档（<50% 淡蓝、<100% 蓝、<200% 橙、≥200% 紫）；
// 无主线时长（多为联机游戏）按绝对时长分档（<10h、<30h、<100h、≥100h）
const getPlayHoursToneClass = (game) => {
  const col = typeof getDisplayCollection === 'function' ? getDisplayCollection(game) : null;
  if (!col) return 'play-hours-tone--none';
  const hours = Number(col.play_hours || 0);
  const story = parseStoryHours(game.story_duration);
  const byRatio = !!(story && story > 0);
  const value = byRatio ? hours / story : hours;
  const tiers = byRatio ? [0.5, 1, 2] : [10, 30, 100];
  if (value < tiers[0]) return 'play-hours-tone--light';
  if (value < tiers[1]) return 'play-hours-tone--blue';
  if (value < tiers[2]) return 'play-hours-tone--orange';
  return 'play-hours-tone--purple';
};

const getEntryTypeLabel = (entryType) => {
  if (entryType === 'sync') return '平台同步';
  if (entryType === 'manual') return '手动录入';
  return entryType || '未记录';
};

const getCollectionBusinessFields = (col) => [
  { key: 'platform', label: '所属平台:', value: col.platform || '未记录', className: 'collection-field--platform' },
  { key: 'region', label: '发行区服:', value: col.region ? `${getRegionFlag(col.region)} ${col.region}` : '未记录', className: 'collection-field--region' },
  { key: 'media_type', label: '介质版本:', value: col.media_type || '未记录', className: 'collection-field--media' },
  { key: 'purchase_date', label: '入手日期:', value: col.purchase_date || '未记录' },
  { key: 'purchase_platform', label: '入手渠道:', value: col.purchase_platform || '未记录', className: 'collection-field--channel' },
  { key: 'reference_price', label: '参考价格:', value: `${col.purchase_currency || 'CNY'} ${Number(col.reference_price || 0).toFixed(2)}`, className: 'collection-field--price' },
  { key: 'purchase_currency', label: '交易币种:', value: col.purchase_currency || '未记录' },
  { key: 'status', label: '游玩状态:', value: getPlayStatusLabel(col.status), className: getPlayStatusColor(col.status) },
  { key: 'play_hours', label: '游玩时长:', value: `${Number(col.play_hours || 0)} 小时`, className: 'collection-field--hours' }
];

const otherPlatformCollectionEntries = computed(() => {
  const relatedGames = activeGame.value?.other_platform_games || [];
  const entries = [];
  for (const game of relatedGames) {
    for (const col of (game.collections || [])) {
      if (col.is_deleted) continue;
      entries.push({ game, col });
    }
  }
  return entries;
});

const getCollectionTabTone = (p) => {
  if (!p) return 'steam';
  if (p.includes('PS5') || p.includes('PlayStation 5')) return 'ps5';
  if (p.includes('PS4') || p.includes('PlayStation 4')) return 'ps4';
  if (p.includes('Switch 2') || p.includes('NS2')) return 'ns2';
  if (p.includes('Switch') || p.includes('NS') || p.includes('Nintendo')) return 'ns';
  if (p.includes('Xbox')) return 'xbox';
  if (p.includes('Steam')) return 'steam';
  if (p.includes('Epic')) return 'epic';
  return 'steam';
};

const getCollectionTabLabel = (p) => {
  if (!p) return '';
  if (p.includes('PlayStation 5') || p.includes('PS5')) return 'PS5';
  if (p.includes('PlayStation 4') || p.includes('PS4')) return 'PS4';
  if (p.includes('Switch 2') || p.includes('NS2')) return 'SWITCH 2';
  if (p.includes('Switch') || p === 'NS' || p.includes('Nintendo')) return 'SWITCH';
  if (p.includes('Steam')) return 'STEAM';
  if (p.includes('Epic')) return 'EPIC';
  if (p.includes('Xbox')) return 'XBOX';
  return String(p).toUpperCase();
};

const collectionTabs = computed(() => {
  const current = (activeGame.value?.collections || [])
    .filter((col) => !col.is_deleted)
    .map((col) => ({
      key: `current-${col.id}`,
      kind: 'current',
      col,
      game: activeGame.value,
      editable: true,
    }));
  const others = otherPlatformCollectionEntries.value.map((entry) => ({
    key: `other-${entry.game.id}-${entry.col.id}`,
    kind: 'other',
    col: entry.col,
    game: entry.game,
    editable: false,
  }));
  const tabs = [...current, ...others];
  const counts = {};
  for (const tab of tabs) {
    const label = getCollectionTabLabel(tab.col.platform);
    counts[label] = (counts[label] || 0) + 1;
  }
  return tabs.map((tab) => {
    const label = getCollectionTabLabel(tab.col.platform);
    return {
      ...tab,
      label: counts[label] > 1 ? `${label} · ${tab.col.media_type || ''}`.trim() : label,
      tone: getCollectionTabTone(tab.col.platform),
    };
  });
});

const selectedCollectionTabKey = ref('');
const selectedCollectionTab = computed(() => {
  const tabs = collectionTabs.value;
  if (!tabs.length) return null;
  return tabs.find((tab) => tab.key === selectedCollectionTabKey.value) || tabs[0];
});

const defaultCollectionTabKey = () => {
  const tabs = collectionTabs.value;
  if (!tabs.length) return '';
  const sp = (selectedPlatform.value || '').trim();
  if (sp) {
    const hit = tabs.find((tab) => {
      const platform = tab.col.platform || '';
      const short = getCollectionTabLabel(platform);
      return platform.includes(sp) || sp.includes(short) || sp.includes(platform);
    });
    if (hit) return hit.key;
  }
  return tabs[0].key;
};

const selectCollectionTab = (tab) => {
  if (!tab) return;
  selectedCollectionTabKey.value = tab.key;
  if (inlineEditingCollectionId.value) cancelInlineCollectionEdit();
  refreshIcons();
};

watch(
  () => [activeGame.value?.id, collectionTabs.value.map((tab) => tab.key).join('|')].join(':'),
  () => {
    const keys = collectionTabs.value.map((tab) => tab.key);
    if (!keys.includes(selectedCollectionTabKey.value)) {
      selectedCollectionTabKey.value = defaultCollectionTabKey();
    }
  }
);

// 详情页影院暗色主题：聚合各版本游玩时长，对照全收集参考时长生成收藏进度（无数据时返回 null 隐藏卡片）
const collectionProgress = computed(() => {
  const cols = (activeGame.value?.collections || []).filter((col) => !col.is_deleted);
  const totalHours = cols.reduce((sum, col) => sum + (Number(col.play_hours) || 0), 0);
  if (!(totalHours > 0)) return null;
  const targetText = String(activeGame.value?.completion_duration || '').trim();
  const targetHours = targetText ? parseStoryHours(targetText) : null;
  const percent = targetHours && targetHours > 0 ? Math.min(100, Math.round((totalHours / targetHours) * 100)) : null;
  return { totalHours, percent, targetText: targetText || null };
});

const startInlineCollectionEdit = (col) => {
  inlineEditingCollectionId.value = col.id;
  const allowedChannels = getChannelsForPlatform(col.platform).flatMap(group => group.options.map(option => option.value));
  inlineCollectionForm.value = {
    platform: col.platform,
    media_type: col.media_type,
    region: col.region,
    reference_price: col.reference_price ?? 0,
    purchase_currency: col.purchase_currency || 'CNY',
    purchase_platform: allowedChannels.includes(col.purchase_platform) ? col.purchase_platform : '其他',
    purchase_date: col.purchase_date || '',
    status: col.status || 'unplayed',
    play_hours: col.play_hours ?? 0,
    storage_box: col.storage_box || '',
    notes: col.notes || ''
  };
  refreshIcons();
};

const cancelInlineCollectionEdit = () => {
  inlineEditingCollectionId.value = null;
  inlineCollectionForm.value = null;
};

const onInlineCollectionPlatformChange = () => {
  const allowedMedia = getMediaTypesForPlatform(inlineCollectionForm.value.platform).map(media => media.value);
  if (!allowedMedia.includes(inlineCollectionForm.value.media_type)) inlineCollectionForm.value.media_type = allowedMedia[0];
  const allowedChannels = getChannelsForPlatform(inlineCollectionForm.value.platform).flatMap(group => group.options.map(option => option.value));
  if (!allowedChannels.includes(inlineCollectionForm.value.purchase_platform)) inlineCollectionForm.value.purchase_platform = '其他';
};

const prepareInlineSelect = (event) => {
  // 原生 select 的展开方向由浏览器决定；先将控件移至可视区域中上部，
  // 使长选项列表优先向下展开，而不是遮挡当前控件。
  event.currentTarget.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'auto' });
};

const saveInlineCollection = async (collectionId) => {
  const form = inlineCollectionForm.value;
  if (!form || form.reference_price === null || form.reference_price === '' || Number(form.reference_price) < 0) return showToast('请填写合法的参考价格', 'warning');
  if (form.play_hours !== null && form.play_hours !== '' && Number(form.play_hours) < 0) return showToast('游玩时长不能小于 0', 'warning');

  savingInlineCollection.value = true;
  try {
    const payload = {
      ...form,
      reference_price: Number(form.reference_price),
      play_hours: form.play_hours === '' || form.play_hours === null ? 0 : Number(form.play_hours),
      purchase_date: form.purchase_date || null,
      purchase_platform: form.purchase_platform || null,
      storage_box: form.storage_box || null,
      notes: form.notes || null
    };
    const res = await axios.patch(`${API_BASE}/games/${activeGame.value.id}/collections/${collectionId}`, payload);
    const index = activeGame.value?.collections?.findIndex(item => item.id === collectionId);
    if (index !== undefined && index !== -1) activeGame.value.collections[index] = res.data;
    await Promise.all([fetchGames(), fetchStats()]);
    cancelInlineCollectionEdit();
    refreshIcons();
  } catch (e) {
    showToast(apiFailMsg(e, '保存藏品版本失败，请检查输入'), 'error');
  } finally {
    savingInlineCollection.value = false;
  }
};

const onPlatformChange = () => {
  const allowed = currentAvailableMediaTypes.value.map(m => m.value);
  if (!allowed.includes(formData.value.collection.media_type)) {
    formData.value.collection.media_type = allowed[0];
  }
  validateAndCorrectChannel();
};

const onMediaTypeChange = () => {
  validateAndCorrectChannel();
};

const validateAndCorrectChannel = () => {
  const allAllowed = [];
  currentAvailablePurchaseChannels.value.forEach(g => {
    g.options.forEach(opt => allAllowed.push(opt.value));
  });
  if (!allAllowed.includes(selectedPurchaseChannel.value)) {
    selectedPurchaseChannel.value = allAllowed[0] || '拼多多';
    formData.value.collection.purchase_platform = selectedPurchaseChannel.value;
  }
};

const onPurchaseChannelSelectChange = () => {
  if (selectedPurchaseChannel.value !== '其他') {
    formData.value.collection.purchase_platform = selectedPurchaseChannel.value;
  } else {
    formData.value.collection.purchase_platform = customPurchaseChannel.value || '其他';
  }
};

const getRegionFlag = (r) => {
  const flags = commonCatalog.value && commonCatalog.value.region_flags;
  if (flags && flags[r]) return flags[r];
  const map = {
    '港区': '🇭🇰',
    '日区': '🇯🇵',
    '国行': '🇨🇳',
    '台区': '🇨🇳',
    '美区': '🇺🇸',
    '欧区': '🇪🇺',
    '韩区': '🇰🇷',
    '全区': '🌐'
  };
  return map[r] || '🌐';
};

const copyText = async (textToCopy, customToast) => {
  if (!textToCopy) return;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(textToCopy);
    } else {
      const textarea = document.createElement('textarea');
      textarea.value = textToCopy;
      textarea.style.position = 'fixed';
      textarea.style.opacity = '0';
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
    }
    copiedText.value = textToCopy;
    showToast(customToast || '已成功复制到剪贴板', 'success');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      copiedText.value = '';
    }, 2000);
    refreshIcons();
  } catch (err) {
    showToast('复制失败，请手动选择复制', 'warning');
  }
};

const startEditGameTitle = () => {
  gameTitleDraft.value = activeGame.value?.title || '';
  editingGameTitle.value = true;
  nextTick(() => refreshIcons());
};

const cancelEditGameTitle = () => {
  editingGameTitle.value = false;
  gameTitleDraft.value = '';
  nextTick(() => refreshIcons());
};

const saveGameTitle = async () => {
  if (!activeGame.value || !gameTitleDraft.value.trim()) return showToast('请填写游戏名称', 'warning');
  savingGameTitle.value = true;
  try {
    await axios.patch(`${API_BASE}/games/${activeGame.value.id}`, {
      title: gameTitleDraft.value.trim()
    });
    await refreshActiveGameDetail(activeGame.value.id);
    editingGameTitle.value = false;
    showToast('显示名称已更新', 'success');
    nextTick(() => refreshIcons());
  } catch (e) {
    showToast('保存游戏名称失败', 'error');
  } finally {
    savingGameTitle.value = false;
  }
};

let lastGamesQueryKey = '';
const currentGamesQueryKey = () => [
  selectedPlatform.value || '',
  selectedMedia.value || '',
  selectedSubTab.value || '',
  selectedSort.value || '',
  (searchQuery.value || '').trim()
].join('|');

const fetchGames = async (isAppend = false) => {
  const pageKey = isAppend ? currentPage.value + 1 : 1;
  const inflightKey = `games:${currentGamesQueryKey()}|${isAppend ? 1 : 0}|${pageKey}`;
  return onceInflight(inflightKey, async () => {
  const currentSeq = ++fetchSeq;

  if (isAppend) {
    if (loadingMore.value || !hasMore.value) return;
    loadingMore.value = true;
    currentPage.value += 1;
  } else {
    loading.value = true;
    currentPage.value = 1;
    games.value = [];
  }

  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    };
    if (selectedPlatform.value && selectedPlatform.value.trim()) {
      params.platform = selectedPlatform.value.trim();
    }
    if (selectedMedia.value && selectedMedia.value.trim()) {
      params.media_type = selectedMedia.value.trim();
    }
    const subValue = (selectedSubTab.value || '').trim();
    const subTab = subValue
      ? Object.values(SUB_TAB_RESOLVERS).find(resolver => resolver.value === subValue)
      : null;
    if (subTab) {
      if (subTab.channel) {
        params.purchase_channel = subTab.channel;
      } else if (subTab.platform) {
        params.platform = subTab.platform;
        params.platform_exact = 'true';
      }
    }
    if (selectedSort.value && selectedSort.value.trim()) {
      params.sort_by = selectedSort.value.trim();
    }
    if (searchQuery.value && searchQuery.value.trim()) {
      params.q = searchQuery.value.trim();
    }

    const res = await axios.get(`${API_BASE}/games`, { params });
    
    if (currentSeq !== fetchSeq) return;

    if (res.data && res.data.items !== undefined) {
      if (isAppend) {
        games.value = [...games.value, ...res.data.items];
      } else {
        games.value = res.data.items;
        lastGamesQueryKey = currentGamesQueryKey();
        if (scrollContainer.value) {
          scrollContainer.value.scrollTop = 0;
        }
      }
      totalGames.value = res.data.total;
      totalPages.value = res.data.total_pages;
      currentPage.value = res.data.page;
    } else if (Array.isArray(res.data)) {
      games.value = res.data;
      totalGames.value = res.data.length;
      totalPages.value = 1;
      lastGamesQueryKey = currentGamesQueryKey();
    }
  } catch (e) {
    if (currentSeq === fetchSeq) {
      console.error('获取游戏失败', e);
      if (isAppend) currentPage.value -= 1;
    }
  } finally {
    if (currentSeq === fetchSeq) {
      loading.value = false;
      loadingMore.value = false;
      refreshIcons();
      setupIntersectionObserver();
    }
  }
  });
};

const loadMoreGames = () => {
  if (currentView.value === 'home' && hasMore.value && !loading.value && !loadingMore.value) {
    fetchGames(true);
  }
};

const handleContainerScroll = (e) => {
  const el = e.target;
  if (!el) return;
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 300) {
    loadMoreGames();
  }
};

const setupIntersectionObserver = () => {
  if (observer) {
    observer.disconnect();
  }
  nextTick(() => {
    if (!scrollSentinel.value) return;
    observer = new IntersectionObserver((entries) => {
      if (entries[0] && entries[0].isIntersecting) {
        loadMoreGames();
      }
    }, {
      root: scrollContainer.value || null,
      rootMargin: '200px',
      threshold: 0.1
    });
    observer.observe(scrollSentinel.value);
  });
};

const fetchGameCounts = async () => {
  return onceInflight('games:counts', async () => {
    try {
      const res = await axios.get(`${API_BASE}/games/counts`);
      const platforms = (res.data && res.data.platforms) || {};
      platformNavCounts.value = platforms;
      platformNavTotal.value = Number(res.data && res.data.total) || 0;
      writeJsonCache(PLATFORM_COUNTS_KEY, { platforms, total: platformNavTotal.value });
    } catch (e) {
      console.error('获取平台数量失败', e);
    }
  });
};

const fetchHardwareCounts = async () => {
  return onceInflight('hardware:counts', async () => {
    try {
      const res = await axios.get(`${API_BASE}/hardware/counts`);
      const total = Number(res.data && res.data.total != null ? res.data.total : 0) || 0;
      hardwareTotalCount.value = total;
      try { localStorage.setItem(HARDWARE_TOTAL_KEY, String(total)); } catch (e) {}
    } catch (e) {
      console.error('获取硬件数量失败', e);
    }
  });
};

const fetchSidebarCounts = () => Promise.all([fetchGameCounts(), fetchHardwareCounts()]);

const fetchStats = async () => {
  return onceInflight('stats:dashboard', async () => {
    try {
      const res = await axios.get(`${API_BASE}/stats/dashboard`, {
        headers: { 'Cache-Control': 'no-cache' },
        params: { _: Date.now() }
      });
      stats.value = res.data;
      writeJsonCache(SIDEBAR_STATS_KEY, res.data);
    } catch (e) {
      console.error('获取统计失败', e);
    } finally {
      await fetchSidebarCounts();
    }
  });
};

const searchScrape = async () => {
  if (!scrapeKeyword.value.trim()) return;
  scrapeLoading.value = true;
  scrapeSearched.value = false;
  scrapeResults.value = []; // 立即清空前一次搜索的内容
  selectedScrapeItem.value = null;
  showAllScrapeResults.value = false;
  try {
    const res = await axios.get(`${API_BASE}/scrape/games`, { 
      params: { query: scrapeKeyword.value.trim(), source: scrapeSource.value } 
    });
    scrapeResults.value = res.data || [];
    scrapeSearched.value = true;
  } catch (e) {
    console.error('刮削接口异常', e);
    scrapeResults.value = [];
    scrapeSearched.value = true;
  } finally {
    scrapeLoading.value = false;
    refreshIcons();
  }
};

const searchCalibrationGames = async () => {
  if (!calibrationKeyword.value.trim()) return;
  calibrationLoading.value = true;
  calibrationSearched.value = false;
  calibrationResults.value = [];
  selectedCalibrationItem.value = null;
  try {
    const res = await axios.get(`${API_BASE}/scrape/games`, {
      params: { query: calibrationKeyword.value.trim(), source: calibrationSource.value }
    });
    calibrationResults.value = res.data || [];
  } catch (e) {
    console.error('校准资料搜索失败:', e);
    showToast('搜索校准资料失败，请稍后重试', 'error');
  } finally {
    calibrationLoading.value = false;
    calibrationSearched.value = true;
    refreshIcons();
  }
};

const openGameCalibrationDrawer = async () => {
  closeAllDrawers();
  calibrationKeyword.value = activeGame.value?.title || '';
  calibrationResults.value = [];
  selectedCalibrationItem.value = null;
  calibrationSearched.value = false;
  calibrationSource.value = catalogDefault('scrape_source', 'ALL');
  showGameCalibrationDrawer.value = true;
  refreshIcons();
  await searchCalibrationGames();
};

const applyGameCalibration = async () => {
  if (!activeGame.value || !selectedCalibrationItem.value) return;
  calibrationSaving.value = true;
  try {
    await axios.post(`${API_BASE}/games/${activeGame.value.id}/calibrate`, selectedCalibrationItem.value);
    await refreshActiveGameDetail(activeGame.value.id);
    closeAllDrawers();
    showToast('游戏公共资料已校准，显示名和原始名称未改动', 'success');
    refreshIcons();
  } catch (e) {
    console.error('校准游戏资料失败:', e);
    showToast('校准失败，请稍后重试', 'error');
  } finally {
    calibrationSaving.value = false;
  }
};

const selectScrapeItem = (item) => {
  selectedScrapeItem.value = item;
  formData.value.title = item.title || '';
  formData.value.original_title = item.title || '';
  formData.value.summary = item.summary || '';
  formData.value.cover_url = item.cover_url || '';
  formData.value.banner_url = item.banner_url || '';
  formData.value.release_date = item.release_date || null;
  formData.value.developer = item.developer || '';
  formData.value.publisher = item.publisher || '';
  formData.value.genres = item.genres || '';
  formData.value.critic_rating = item.critic_rating || null;
  formData.value.igdb_id = item.igdb_id || null;
  
  formData.value.director = item.director || '';
  formData.value.protagonist = item.protagonist || '';
  formData.value.franchise = item.franchise || '';
  formData.value.story_duration = item.story_duration || '';
  formData.value.completion_duration = item.completion_duration || '';
  formData.value.age_rating = item.age_rating || '';
  formData.value.official_price = item.official_price || '';
  formData.value.screenshots = item.screenshots || '';

  // 1. 入手日期默认改为游戏发售日期 (若抓取无发售日则默认今天)
  if (item.release_date) {
    formData.value.collection.purchase_date = item.release_date;
  } else {
    formData.value.collection.purchase_date = new Date().toISOString().split('T')[0];
  }

  // 2. 所属平台智能识别
  const srcUpper = String(item.source || '').toUpperCase();
  const rawPlatStr = (item.platforms && item.platforms.length > 0) ? item.platforms.join(' ') : '';
  if (srcUpper.includes('NINTENDO') || srcUpper.includes('SWITCH') || srcUpper === 'NS' || rawPlatStr.includes('Switch') || rawPlatStr.includes('Nintendo')) {
    formData.value.collection.platform = rawPlatStr.includes('Switch 2') ? 'Nintendo Switch 2' : 'Nintendo Switch';
  } else if (srcUpper.includes('PLAYSTATION') || srcUpper.includes('SONY') || srcUpper === 'PS' || rawPlatStr.includes('PS5') || rawPlatStr.includes('PlayStation 5')) {
    formData.value.collection.platform = 'PlayStation 5';
  } else if (rawPlatStr.includes('PS4') || rawPlatStr.includes('PlayStation 4')) {
    formData.value.collection.platform = 'PlayStation 4';
  } else if (srcUpper.includes('STEAM') || rawPlatStr.includes('PC') || rawPlatStr.includes('Steam')) {
    formData.value.collection.platform = 'PC / Steam';
  } else if (rawPlatStr.includes('Xbox')) {
    formData.value.collection.platform = 'Xbox Series X|S';
  }
  onPlatformChange();

  // 3. 平台专属发行区服、介质版本与入手平台渠道默认规则:
  // - 任天堂游戏: 默认发行区服选择日区、介质版本默认实体卡带、入手平台默认Nintendo eShop
  // - 索尼游戏: 默认发行区服改为港区、介质版本默认实体光盘、入手平台默认拼多多
  // - Steam游戏: 默认区服改为国行(国区)、介质版本默认数字版、入手平台默认Steam (PC 官方商店)
  const currentPlat = formData.value.collection.platform;
  if (currentPlat.includes('Switch') || currentPlat.includes('Nintendo') || srcUpper.includes('NINTENDO') || srcUpper === 'NS') {
    formData.value.collection.region = '日区';
    formData.value.collection.media_type = '实体卡带';
    selectedPurchaseChannel.value = 'Nintendo eShop';
    formData.value.collection.purchase_platform = 'Nintendo eShop';
  } else if (currentPlat.includes('PlayStation') || currentPlat.includes('PS') || srcUpper.includes('PLAYSTATION') || srcUpper === 'PS') {
    formData.value.collection.region = '港区';
    formData.value.collection.media_type = '实体光盘';
    selectedPurchaseChannel.value = '拼多多';
    formData.value.collection.purchase_platform = '拼多多';
  } else if (currentPlat.includes('Steam') || currentPlat.includes('PC') || srcUpper.includes('STEAM')) {
    formData.value.collection.region = '国行';
    formData.value.collection.media_type = '数字版';
    selectedPurchaseChannel.value = 'Steam';
    formData.value.collection.purchase_platform = 'Steam';
  }

  // 4. 自动将官方发售价（换算为人民币 CNY）填入参考价格
  if (item.official_price) {
    const cnyPrice = extractCnyPrice(item.official_price, formData.value.collection.platform);
    if (cnyPrice) {
      formData.value.collection.reference_price = cnyPrice;
    }
  }
};

const submitCreateGame = async () => {
  if (!formData.value.title.trim()) return showToast('请填写游戏名称', 'warning');
  if (selectedPurchaseChannel.value === '其他') {
    formData.value.collection.purchase_platform = customPurchaseChannel.value.trim() || '其他';
  } else {
    formData.value.collection.purchase_platform = selectedPurchaseChannel.value;
  }

  submitting.value = true;
  try {
    const payload = JSON.parse(JSON.stringify(formData.value));
    if (!payload.collection.purchase_date) payload.collection.purchase_date = null;
    if (!payload.release_date) payload.release_date = null;

    await axios.post(`${API_BASE}/games`, payload);
    showAddDrawer.value = false;
    scrapeResults.value = [];
    scrapeKeyword.value = '';
    selectedScrapeItem.value = null;
    formData.value = initFormData();
    await fetchGames();
    await fetchStats();
  } catch (e) {
    showToast('入库失败，请检查输入或查看后台日志', 'error');
  } finally {
    submitting.value = false;
  }
};

const deleteCollection = async (collectionId) => {
  if (!activeGame.value?.id || !collectionId) return;
  const remainingCurrent = (activeGame.value.collections || []).filter(
    (col) => !col.is_deleted && col.id !== collectionId
  );
  const tabLabel = selectedCollectionTab.value?.label || '该平台';
  const message = remainingCurrent.length
    ? `确定要删除「${tabLabel}」这个版本吗？此操作不可逆！`
    : `「${tabLabel}」是该游戏的最后一个版本，删除后游戏档案也会一并移除。确定继续吗？`;
  if (!await requestConfirmation(message)) return;

  const gameId = activeGame.value.id;
  const previousGames = games.value;
  const previousTotal = totalGames.value;
  savingInlineCollection.value = true;
  try {
    await axios.delete(`${API_BASE}/games/${gameId}/collections/${collectionId}`);
    cancelInlineCollectionEdit();
    if (!remainingCurrent.length) {
      games.value = games.value.filter(g => g.id !== gameId);
      if (totalGames.value > 0) totalGames.value -= 1;
      activeGame.value = null;
      backToHome();
      void fetchSidebarCounts();
      void fetchStats();
      return;
    }
    await refreshActiveGameDetail(gameId);
    await Promise.all([fetchGames(), fetchStats()]);
    void fetchSidebarCounts();
  } catch (e) {
    games.value = previousGames;
    totalGames.value = previousTotal;
    showToast('删除版本失败', 'error');
  } finally {
    savingInlineCollection.value = false;
  }
};
state.deleteCollection = deleteCollection;

const openAddDrawer = () => {
  closeAllDrawers();
  formData.value = initFormData();
  selectedScrapeItem.value = null;
  scrapeResults.value = [];
  scrapeKeyword.value = '';
  selectedPurchaseChannel.value = '拼多多';
  customPurchaseChannel.value = '';
  onPlatformChange();
  showAddDrawer.value = true;
  refreshIcons();
};

const currentGamesPlatformParam = () => {
  const platform = (selectedPlatform.value || '').trim();
  return platform ? { platform } : {};
};

const applyDetailPlatform = (detail) => {
  if (!detail || !Object.prototype.hasOwnProperty.call(detail, 'platform')) return;
  selectedPlatform.value = detail.platform || '';
};

const refreshActiveGameDetail = async (gameId) => {
  const res = await axios.get(`${API_BASE}/games/${gameId}`, {
    params: currentGamesPlatformParam(),
  });
  applyDetailPlatform(res.data);
  activeGame.value = res.data;
  detailScreenshotLoading.value = getHeroGallery(res.data).length ? { 0: true } : {};
  currentDetailScreenshotIndex.value = 0;
  const listIndex = games.value.findIndex(item => item.id === gameId);
  if (listIndex >= 0) games.value[listIndex] = res.data;
  fetchGameGuides(gameId);
  refreshIcons();
  return res.data;
};

const gameDetailNeedsMediaRefresh = (game) => {
  if (!game) return false;
  const hasBanner = !!(game.banner_url || game.banner_local_path);
  const hasScreenshots = getGameScreenshots(game).length > 0;
  return !hasBanner && !hasScreenshots;
};

const scheduleDetailMediaRefresh = (gameId) => {
  window.setTimeout(() => {
    if (currentView.value !== 'detail' || activeGame.value?.id !== gameId) return;
    refreshActiveGameDetail(gameId).catch(() => {});
  }, 2500);
};

const openGameDetail = async (game) => {
  closeAllDrawers();
  // v-if 切换到详情页会销毁列表滚动容器，进入前先保存当前位置。
  gameListScrollTop.value = scrollContainer.value?.scrollTop || 0;
  detailScreenshotPending.value = true;
  detailScreenshotLoading.value = {};
  currentDetailScreenshotIndex.value = 0;
  editingGameTitle.value = false;
  gameTitleDraft.value = '';
  activeGame.value = game;
  currentView.value = 'detail';
  state.syncRouteHash(true);
  refreshIcons();
  try {
    // 详情图不落盘，点击详情时才请求完整档案并由浏览器按需加载远程图片。
    const data = await refreshActiveGameDetail(game.id);
    if (gameDetailNeedsMediaRefresh(data)) {
      scheduleDetailMediaRefresh(game.id);
    }
  } catch (e) {
    showToast('详情图片加载失败，已显示基础档案', 'warning');
  } finally {
    detailScreenshotPending.value = false;
  }
};

const backToHome = () => {
  closeAllDrawers();
  editingGameTitle.value = false;
  gameTitleDraft.value = '';
  if (window.history.length > 1 && window.history.state && window.history.state.inApp) {
    window.history.back();
  } else {
    currentView.value = 'home';
    activeGame.value = null;
    state.syncRouteHash(true);
    if (!games.value.length) fetchGames();
    // 等列表容器重新挂载、海报网格完成渲染后再恢复位置。
    nextTick(() => {
      if (scrollContainer.value) {
        scrollContainer.value.scrollTop = gameListScrollTop.value;
      }
      refreshIcons();
    });
  }
};

let searchTimer = null;
const debounceSearch = () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    currentPage.value = 1;
    if (currentView.value === 'hardware_home') {
      fetchHardware();
    } else {
      fetchGames();
    }
  }, 300);
};

const getDisplayCollection = (game) => {
  if (!game || !game.collections || game.collections.length === 0) return null;
  const sp = selectedPlatform.value;
  const names = collectionPlatformsForFilter(sp);
  if (names.length) {
    const matched = game.collections.find(c => names.indexOf(c.platform) !== -1);
    if (matched) return matched;
  } else if (sp) {
    const matched = game.collections.find(c => c.platform === sp);
    if (matched) return matched;
  }
  return game.collections[0];
};

const isPsPlusCollection = (col) => {
  if (!col) return false;
  const p = (col.purchase_platform || '').toLowerCase();
  const m = (col.media_type || '').toLowerCase();
  const notes = (col.notes || '').toLowerCase();
  return p.includes('plus') || p.includes('ps+') || m.includes('plus') || m.includes('ps+') || notes.includes('ps plus') || notes.includes('会免');
};

const isGamePassCollection = (col) => {
  if (!col) return false;
  const p = (col.purchase_platform || '').toLowerCase();
  const m = (col.media_type || '').toLowerCase();
  const notes = (col.notes || '').toLowerCase();
  return p.includes('pass') || p.includes('xgp') || m.includes('pass') || m.includes('xgp') || notes.includes('game pass') || notes.includes('xgpu');
};

const getPlatformBadgeLabel = (p) => {
  if (!p) return '';
  if (p.includes('PlayStation 5') || p === 'PS5') return 'PS5';
  if (p.includes('PlayStation 4') || p === 'PS4') return 'PS4';
  if (p.includes('PlayStation 3') || p === 'PS3') return 'PS3';
  if (p.includes('PlayStation Vita') || p === 'PSV') return 'PSV';
  if (p.includes('Nintendo Switch 2') || p === 'NS2') return 'Switch 2';
  if (p.includes('Nintendo Switch') || p === 'Switch' || p === 'NS') return 'Switch';
  if (p.includes('Steam')) return 'Steam';
  if (p.includes('Epic')) return 'Epic';
  if (p.includes('Xbox Series')) return 'XSX|S';
  if (p.includes('Xbox One')) return 'XOne';
  if (p.includes('Xbox')) return 'Xbox';
  return p;
};

const getPlatformBadgeClass = (p) => {
  if (!p) return 'bg-slate-700 text-white border-slate-600';
  if (p.includes('PS5') || p.includes('PlayStation 5')) return 'bg-blue-600 text-white border-blue-400 font-bold';
  if (p.includes('PS4') || p.includes('PlayStation 4')) return 'bg-sky-600 text-white border-sky-400 font-bold';
  if (p.includes('Switch 2') || p.includes('NS2')) return 'bg-rose-600 text-white border-rose-400 font-bold';
  if (p.includes('Switch') || p.includes('NS') || p.includes('Nintendo')) return 'bg-red-600 text-white border-red-400 font-bold';
  if (p.includes('Xbox')) return 'bg-emerald-600 text-white border-emerald-400 font-bold';
  if (p.includes('Steam')) return 'bg-slate-800 text-white border-slate-600 font-bold';
  // 本项目的预编译 Tailwind 未包含 zinc 色系；使用已收录的 slate 色系，
  // 避免 PC / Epic 徽章退化为白底白字。
  if (p.includes('Epic')) return 'bg-slate-900 text-white border-slate-600 font-bold';
  return 'bg-slate-700 text-white border-slate-600';
};

const getMediaTypeIcon = (m) => {
  if (m.includes('卡带')) return '🎴';
  if (m.includes('光盘')) return '💿';
  if (m.includes('数字')) return '☁️';
  if (m.includes('CDK') || m.includes('兑换码')) return '🔑';
  return '🎁';
};

const extractCnyPrice = (priceStr, platform) => {
  if (!priceStr || typeof priceStr !== 'string') return 299.00;
  const str = priceStr.trim();
  
  // 1. 若为 PC / Steam 且文本中含有 Steam 专属国区价格 (如: "¥268.00 (Steam)" 或 "¥298 (Steam)")
  if (platform && (platform.includes('PC') || platform.includes('Steam'))) {
    const steamMatch = str.match(/¥\s*([\d\.]+)\s*(?:\(Steam|（Steam)/i) || str.match(/(?:Steam[^\d]*)[¥￥]\s*([\d\.]+)/i);
    if (steamMatch) return parseFloat(parseFloat(steamMatch[1]).toFixed(2));
  }
  
  // 2. 匹配明确标有人民币符号或 (约 ¥508.00) 的金额
  const rmbMatch = str.match(/(?:约|约\s*)?[¥￥]\s*([\d\.]+)/) || str.match(/([\d\.]+)\s*(?:元|RMB|CNY)/i);
  if (rmbMatch) {
    return parseFloat(parseFloat(rmbMatch[1]).toFixed(2));
  }

  // 3. 匹配港币 HKD (按当前基准汇率 ~0.92 换算为人民币)
  const hkdMatch = str.match(/([\d\.]+)\s*(?:HKD|港币|HK\$)/i) || str.match(/(?:HKD|港币|HK\$)\s*([\d\.]+)/i);
  if (hkdMatch) {
    const hkd = parseFloat(hkdMatch[1]);
    if (!isNaN(hkd)) return parseFloat((hkd * 0.92).toFixed(2));
  }

  // 4. 匹配美元 USD (按当前基准汇率 ~7.25 换算为人民币)
  const usdMatch = str.match(/\$\s*([\d\.]+)/) || str.match(/([\d\.]+)\s*USD/i);
  if (usdMatch) {
    const usd = parseFloat(usdMatch[1]);
    if (!isNaN(usd)) return parseFloat((usd * 7.25).toFixed(2));
  }

  // 5. 匹配日元 JPY (按当前基准汇率 ~0.048 换算为人民币)
  const jpyMatch = str.match(/([\d\.]+)\s*JPY/i) || str.match(/([\d\.]+)\s*日元/i);
  if (jpyMatch) {
    const jpy = parseFloat(jpyMatch[1]);
    if (!isNaN(jpy)) return parseFloat((jpy * 0.048).toFixed(2));
  }

  // 6. 若为纯数字提取
  const numMatch = str.match(/([\d\.]+)/);
  if (numMatch) {
    return parseFloat(parseFloat(numMatch[1]).toFixed(2));
  }

  return 299.00;
};

const getCardRatingBadgeClass = (rating) => {
  if (!rating) return 'bg-slate-800 text-slate-300 border border-slate-700';
  if (rating >= 90) return 'bg-emerald-600 text-white shadow-emerald-600/40 border border-emerald-400/50';
  if (rating >= 80) return 'bg-blue-600 text-white shadow-blue-600/40 border border-blue-400/50';
  if (rating >= 70) return 'bg-amber-600 text-white shadow-amber-600/40 border border-amber-400/50';
  return 'bg-rose-600 text-white shadow-rose-600/40 border border-rose-400/50';
};

const getGamePlatformStyle = (gameOrItem) => {
  if (!gameOrItem) {
    return {
      bgClass: 'from-slate-800 via-slate-900 to-slate-950 border-slate-700/60',
      textClass: 'text-slate-400',
      tagClass: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
      label: 'PC'
    };
  }
  const col = typeof getDisplayCollection === 'function' ? getDisplayCollection(gameOrItem) : null;
  const p = (col && col.platform) || gameOrItem.platform || (Array.isArray(gameOrItem.platforms) ? gameOrItem.platforms[0] : '') || gameOrItem.source || '';
  const pl = String(p).toLowerCase();
  if (pl.includes('playstation') || pl.includes('ps5') || pl.includes('ps4') || pl === 'ps') {
    return {
      bgClass: 'from-blue-950 via-slate-900 to-indigo-950 border-blue-800/60 shadow-blue-950/40',
      textClass: 'text-blue-400',
      tagClass: 'bg-blue-600/30 text-blue-300 border-blue-500/40',
      label: 'PlayStation'
    };
  }
  if (pl.includes('nintendo') || pl.includes('switch') || pl === 'ns') {
    return {
      bgClass: 'from-red-950 via-slate-900 to-rose-950 border-red-800/60 shadow-rose-950/40',
      textClass: 'text-rose-400',
      tagClass: 'bg-red-600/30 text-red-300 border-red-500/40',
      label: 'Nintendo'
    };
  }
  if (pl.includes('xbox')) {
    return {
      bgClass: 'from-emerald-950 via-slate-900 to-teal-950 border-emerald-800/60 shadow-emerald-950/40',
      textClass: 'text-emerald-400',
      tagClass: 'bg-emerald-600/30 text-emerald-300 border-emerald-500/40',
      label: 'Xbox'
    };
  }
  if (pl.includes('steam')) {
    return {
      bgClass: 'from-slate-950 via-slate-900 to-sky-950 border-sky-900/60 shadow-sky-950/40',
      textClass: 'text-sky-400',
      tagClass: 'bg-sky-600/30 text-sky-300 border-sky-500/40',
      label: 'Steam'
    };
  }
  if (pl.includes('epic')) {
    return {
      bgClass: 'from-zinc-950 via-slate-900 to-stone-950 border-zinc-700/60 shadow-zinc-950/40',
      textClass: 'text-zinc-300',
      tagClass: 'bg-zinc-700/40 text-zinc-200 border-zinc-600/40',
      label: 'Epic Games'
    };
  }
  return {
    bgClass: 'from-slate-800 via-slate-900 to-slate-950 border-slate-700/60',
    textClass: 'text-slate-400',
    tagClass: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
    label: 'PC'
  };
};

const getPlatformAvatarBgClass = (platform) => {
  const p = String(platform || '').toUpperCase();
  if (p.includes('PS') || p.includes('PLAYSTATION')) return 'bg-blue-600';
  if (p.includes('SWITCH') || p.includes('NINTENDO')) return 'bg-rose-600';
  if (p.includes('XBOX')) return 'bg-emerald-600';
  if (p.includes('STEAM')) return 'bg-sky-700';
  if (p.includes('EPIC')) return 'bg-zinc-800';
  return 'bg-slate-900';
};

const formatCoverSource = (src) => {
  if (!src) return 'IGDB';
  const s = String(src).toUpperCase();
  if (s.includes('PLAYSTATION') || s.includes('SONY') || s === 'PS') return 'PS';
  if (s.includes('NINTENDO') || s.includes('SWITCH') || s === 'NS') return 'NS';
  if (s.includes('STEAM') || s === 'PC') return 'STEAM';
  if (s.includes('IGDB')) return 'IGDB';
  if (s.includes('RAWG')) return 'RAWG';
  return s;
};

const getScrapeSourceLabel = (src) => {
  if (!src) return '🟣 IGDB';
  const s = String(src).toUpperCase();
  if (s.includes('BILIBILI')) return 'B 站';
  if (s.includes('GAMERSKY')) return '游民星空';
  if (s === '3DM' || s.includes('3DM')) return '3DM';
  if (s.includes('IGDB')) return '🟣 IGDB';
  if (s.includes('RAWG')) return '⚫ RAWG';
  if (s.includes('PLAYSTATION') || s.includes('SONY') || s === 'PS') return '🔵 PS';
  if (s.includes('NINTENDO') || s.includes('SWITCH') || s === 'NS') return '🔴 任天堂';
  if (s.includes('STEAM') || s.includes('PC')) return '🔷 Steam';
  return s;
};

const getScrapeSourceBadgeClass = (src) => {
  if (!src) return 'bg-purple-50 text-purple-700 border-purple-200';
  const s = String(src).toUpperCase();
  if (s.includes('BILIBILI')) return 'bg-pink-50 text-pink-700 border-pink-200';
  if (s.includes('GAMERSKY')) return 'bg-orange-50 text-orange-700 border-orange-200';
  if (s === '3DM' || s.includes('3DM')) return 'bg-lime-50 text-lime-800 border-lime-200';
  if (s.includes('IGDB')) return 'bg-purple-50 text-purple-700 border-purple-200';
  if (s.includes('RAWG')) return 'bg-slate-100 text-slate-800 border-slate-300';
  if (s.includes('PLAYSTATION') || s.includes('SONY') || s.includes('PS')) return 'bg-blue-50 text-blue-700 border-blue-200';
  if (s.includes('NINTENDO') || s.includes('SWITCH') || s.includes('NS')) return 'bg-rose-50 text-rose-700 border-rose-200';
  if (s.includes('STEAM') || s.includes('PC')) return 'bg-sky-50 text-sky-800 border-sky-200';
  return 'bg-slate-100 text-slate-700 border-slate-200';
};

const getRatingBadgeClass = (rating) => {
  if (!rating) return 'bg-slate-800/90 text-slate-400 border-slate-700';
  if (rating >= 90) return 'bg-emerald-600 text-white border border-emerald-400/50 shadow-sm shadow-emerald-500/30';
  if (rating >= 80) return 'bg-blue-600 text-white border border-blue-400/50 shadow-sm shadow-blue-500/30';
  if (rating >= 70) return 'bg-amber-600 text-white border border-amber-400/50 shadow-sm shadow-amber-500/30';
  return 'bg-rose-600 text-white border border-rose-400/50 shadow-sm shadow-rose-500/30';
};

const getPlatformCount = (p) => Number((platformNavCounts.value || {})[p]) || 0;

const sidebarGamesTotal = computed(() => {
  if (platformNavTotal.value) return platformNavTotal.value;
  const counts = platformNavCounts.value || {};
  return Object.values(counts).reduce((total, count) => total + (Number(count) || 0), 0)
    || Number(stats.value.global_total_games) || 0;
});

const platformDistributionTotal = computed(() => {
  const counts = platformNavCounts.value || {};
  return Object.values(counts).reduce((total, count) => total + (Number(count) || 0), 0);
});

const openPreviewImage = (img) => {
  previewImageUrl.value = img;
  refreshIcons();
};

const getHeroBanner = (game) => {
  if (!game) return '';
  if (game.banner_local_path) return game.banner_local_path;
  if (game.banner_url) return game.banner_url;
  const shots = getGameScreenshots(game);
  if (shots && shots.length > 0) return shots[0];
  return game.cover_local_path || game.cover_url || '';
};

const getHeroGallery = (game) => {
  const shots = getGameScreenshots(game);
  const banner = game?.banner_local_path || game?.banner_url || '';
  const urls = [];
  const seen = new Set();
  for (const url of [banner, ...shots]) {
    if (!url || seen.has(url)) continue;
    seen.add(url);
    urls.push(url);
  }
  return urls;
};

const getGameMaps = () => [];
const detailGalleryMode = ref('shots');
const selectedHeroImage = () => {
  if (detailGalleryMode.value === 'maps') return getGameMaps()[currentDetailScreenshotIndex.value] || '';
  return getHeroGallery(activeGame.value)[currentDetailScreenshotIndex.value] || getHeroBanner(activeGame.value);
};
const currentHeroGallery = () => (detailGalleryMode.value === 'maps' ? getGameMaps() : getHeroGallery(activeGame.value));
const canDeleteHeroImage = () => {
  const url = selectedHeroImage();
  return getGameScreenshots(activeGame.value).includes(url);
};
const archiveValue = (value) => {
  const text = value == null ? '' : String(value).trim();
  return text || '未收录';
};
const switchDetailGalleryMode = (mode) => {
  detailGalleryMode.value = mode;
  currentDetailScreenshotIndex.value = 0;
  refreshIcons();
};

const getGameScreenshots = (game) => {
  if (!game || !game.screenshots) return [];
  try {
    const parsed = JSON.parse(game.screenshots);
    return Array.isArray(parsed) ? parsed : [game.screenshots];
  } catch (e) {
    return [game.screenshots];
  }
};

const detailScreenshotPending = ref(false);
const detailScreenshotLoading = ref({});
const currentDetailScreenshotIndex = ref(0);

const isDetailScreenshotLoading = (index) => !!detailScreenshotLoading.value[index];
const markDetailScreenshotLoaded = (index) => { detailScreenshotLoading.value[index] = false; };
const selectedDetailScreenshot = () => currentHeroGallery()[currentDetailScreenshotIndex.value] || '';
const switchDetailScreenshot = (index) => {
  const total = currentHeroGallery().length;
  if (!total) return;
  currentDetailScreenshotIndex.value = (index + total) % total;
  detailScreenshotLoading.value[currentDetailScreenshotIndex.value] = true;
  refreshIcons();
};
const showPreviousDetailScreenshot = () => switchDetailScreenshot(currentDetailScreenshotIndex.value - 1);
const showNextDetailScreenshot = () => switchDetailScreenshot(currentDetailScreenshotIndex.value + 1);

const confirmDeleteScreenshot = async (index) => {
  if (!await requestConfirmation('确定要从画廊中永久移除该张剧照吗？')) return;
  const currentList = getGameScreenshots(activeGame.value);
  currentList.splice(index, 1);
  const newScreenshotsStr = currentList.length > 0 ? JSON.stringify(currentList) : null;

  try {
    await axios.patch(`${API_BASE}/games/${activeGame.value.id}`, {
      screenshots: newScreenshotsStr
    });
    activeGame.value.screenshots = newScreenshotsStr;
    const target = games.value.find(g => g.id === activeGame.value.id);
    if (target) target.screenshots = newScreenshotsStr;
    const remaining = currentList.length;
    currentDetailScreenshotIndex.value = remaining ? Math.min(currentDetailScreenshotIndex.value, remaining - 1) : 0;
    refreshIcons();
  } catch (e) {
    showToast('移除剧照失败，请稍后重试', 'error');
  }
};

const GUIDE_CATEGORIES = ['全流程', '全收集', '无伤', 'BOSS 战', '地图点位', '结局分支', '新手入门', '速通', '白金/成就', '其他'];
const GUIDE_CATEGORY_TONES = {
  '全流程': 'guide-tag--flow',
  '全收集': 'guide-tag--collect',
  '无伤': 'guide-tag--nofault',
  'BOSS 战': 'guide-tag--boss',
  '地图点位': 'guide-tag--map',
  '结局分支': 'guide-tag--ending',
  '新手入门': 'guide-tag--beginner',
  '速通': 'guide-tag--speed',
  '白金/成就': 'guide-tag--trophy',
  '其他': 'guide-tag--other',
};
const getGuideCategoryClass = (category) => GUIDE_CATEGORY_TONES[category] || 'guide-tag--other';
const getGuideSourceLabel = (src) => {
  const s = String(src || '').toUpperCase();
  if (s.includes('BILIBILI')) return 'B站';
  if (s.includes('GAMERSKY')) return '游民';
  if (s === '3DM' || s.includes('3DM')) return '3DM';
  if (s.includes('STEAM')) return 'Steam';
  if (s.includes('MANUAL')) return '手动';
  return s || '未知';
};
const getGuideSourceClass = (src) => {
  const s = String(src || '').toUpperCase();
  if (s.includes('BILIBILI')) return 'guide-source--bilibili';
  if (s.includes('GAMERSKY')) return 'guide-source--gamersky';
  if (s === '3DM' || s.includes('3DM')) return 'guide-source--threedm';
  if (s.includes('STEAM')) return 'guide-source--steam';
  return 'guide-source--other';
};
const getGuideCoverTone = (src) => {
  const s = String(src || '').toUpperCase();
  if (s.includes('BILIBILI')) return 'guide-cover--bilibili';
  if (s.includes('GAMERSKY')) return 'guide-cover--gamersky';
  if (s === '3DM' || s.includes('3DM')) return 'guide-cover--threedm';
  if (s.includes('STEAM')) return 'guide-cover--steam';
  return 'guide-cover--other';
};
const guideDisplayTitle = (item) => {
  const title = String(item?.title || '').trim();
  if (title) return title;
  const source = getGuideSourceLabel(item?.source);
  const cat = String(item?.category || item?.suggested_category || '').trim();
  if (cat && cat !== '其他') return `${source} · ${cat}`;
  return `${source} 攻略`;
};
const gameGuides = ref([]);
const guideTypeFilter = ref('video');
const guidesLoading = ref(false);
const guideScrapeKeyword = ref('');
const guideScrapeType = ref('video');
const guideScrapeCategory = ref('');
const guideScrapeLoading = ref(false);
const guideScrapeSearched = ref(false);
const guideScrapeResults = ref([]);
const guideScrapeSelected = ref({});
const guideScrapeWarning = ref('');
const guideScrapePage = ref(1);
const guideScrapeHasMore = ref(false);
const guideScrapeLoadingMore = ref(false);
const GUIDE_SCRAPE_PAGE_SIZE = 20;

const guideSharedAcrossPlatforms = computed(() => {
  const related = activeGame.value?.other_platform_games || [];
  return related.length > 0;
});
const visibleGuides = computed(() => {
  const type = guideTypeFilter.value;
  return (gameGuides.value || []).filter((item) => !type || item.item_type === type);
});
const guideTypeCounts = computed(() => {
  const counts = { video: 0, article: 0, other: 0 };
  for (const item of gameGuides.value || []) {
    if (counts[item.item_type] != null) counts[item.item_type] += 1;
  }
  return counts;
});

const formatGuideCount = (n) => {
  const value = Number(n) || 0;
  if (value >= 10000) {
    const wan = value / 10000;
    return `${wan >= 100 ? Math.round(wan) : Number(wan.toFixed(1))} 万`;
  }
  return String(value);
};

const applyGuideList = (data) => {
  gameGuides.value = data?.items || [];
  const counts = data?.counts || guideTypeCounts.value;
  if (counts[guideTypeFilter.value]) return;
  if (counts.video) guideTypeFilter.value = 'video';
  else if (counts.article) guideTypeFilter.value = 'article';
  else if (counts.other) guideTypeFilter.value = 'other';
};

const fetchGameGuides = async (gameId) => {
  if (!gameId) {
    gameGuides.value = [];
    return;
  }
  guidesLoading.value = true;
  try {
    const res = await axios.get(`${API_BASE}/games/${gameId}/guides`);
    applyGuideList(res.data);
  } catch (e) {
    gameGuides.value = [];
  } finally {
    guidesLoading.value = false;
    refreshIcons();
  }
};

const openGuideScrapeDrawer = () => {
  if (!activeGame.value) return;
  closeAllDrawers();
  guideScrapeKeyword.value = activeGame.value.title || '';
  guideScrapeType.value = 'video';
  guideScrapeCategory.value = '';
  guideScrapeResults.value = [];
  guideScrapeSelected.value = {};
  guideScrapeSearched.value = false;
  guideScrapeWarning.value = '';
  guideScrapePage.value = 1;
  guideScrapeHasMore.value = false;
  guideScrapeLoadingMore.value = false;
  showGuideScrapeDrawer.value = true;
  refreshIcons();
  searchGameGuides();
};

const searchGameGuides = async (options) => {
  const append = !!(options && options.append);
  if (!activeGame.value || !guideScrapeKeyword.value.trim()) return;
  if (append && (guideScrapeLoading.value || guideScrapeLoadingMore.value || !guideScrapeHasMore.value)) return;
  const page = append ? guideScrapePage.value + 1 : 1;
  if (append) guideScrapeLoadingMore.value = true;
  else {
    guideScrapeLoading.value = true;
    guideScrapeSearched.value = true;
  }
  try {
    const res = await axios.get(`${API_BASE}/games/${activeGame.value.id}/guides/search`, {
      params: {
        q: guideScrapeKeyword.value.trim(),
        item_type: guideScrapeType.value,
        category: guideScrapeCategory.value || undefined,
        page,
        page_size: GUIDE_SCRAPE_PAGE_SIZE,
      },
    });
    const items = res.data?.items || [];
    if (append) {
      const seen = new Set((guideScrapeResults.value || []).map((row) => `${row.source}:${row.source_id}`));
      guideScrapeResults.value = [
        ...guideScrapeResults.value,
        ...items.filter((row) => !seen.has(`${row.source}:${row.source_id}`)),
      ];
    } else {
      guideScrapeResults.value = items;
      guideScrapeSelected.value = {};
    }
    guideScrapePage.value = page;
    guideScrapeHasMore.value = !!res.data?.has_more;
    guideScrapeWarning.value = res.data?.warning || '';
  } catch (e) {
    if (!append) {
      guideScrapeResults.value = [];
      guideScrapeHasMore.value = false;
    }
    guideScrapeWarning.value = '';
    showToast(apiFailMsg(e, append ? '加载更多攻略失败' : '搜索攻略失败'), 'error');
  } finally {
    guideScrapeLoading.value = false;
    guideScrapeLoadingMore.value = false;
    refreshIcons();
  }
};

const loadMoreGuideScrape = () => searchGameGuides({ append: true });

const onGuideScrapeScroll = (event) => {
  const el = event?.target;
  if (!el || guideScrapeLoading.value || guideScrapeLoadingMore.value || !guideScrapeHasMore.value) return;
  if (el.scrollTop + el.clientHeight >= el.scrollHeight - 96) {
    loadMoreGuideScrape();
  }
};

const setGuideScrapeType = (type) => {
  if (guideScrapeType.value === type) return;
  guideScrapeType.value = type;
  if (guideScrapeKeyword.value.trim()) searchGameGuides();
};

const setGuideScrapeCategory = (category) => {
  if (guideScrapeCategory.value === category) return;
  guideScrapeCategory.value = category;
  if (guideScrapeKeyword.value.trim()) searchGameGuides();
};

const guideCoverSrc = (item) => {
  const local = item?.cover_local_path || '';
  if (local.startsWith('/static/')) return local;
  const url = item?.cover_url || local || '';
  if (!url) return '';
  if (/hdslb\.com|bilibili\.com|gamersky\.com|3dmgame\.com/i.test(url)) {
    return `${API_BASE}/common/image?url=${encodeURIComponent(url)}`;
  }
  return url;
};

const onGuideCoverError = (event) => {
  if (event?.target) event.target.remove();
};

const toggleGuideCandidate = (item) => {
  if (item.already_imported) return;
  const key = `${item.source}:${item.source_id}`;
  const next = { ...guideScrapeSelected.value };
  if (next[key]) delete next[key];
  else next[key] = item;
  guideScrapeSelected.value = next;
};

const importSelectedGuides = async () => {
  const items = Object.values(guideScrapeSelected.value).map((item) => ({
    source: item.source,
    source_id: item.source_id,
    item_type: item.item_type || item.suggested_item_type,
    category: item.category || item.suggested_category,
    title: guideDisplayTitle(item),
    author: item.author,
    canonical_url: item.canonical_url,
    cover_url: item.cover_url,
    duration_sec: item.duration_sec,
    play_count: item.play_count,
    like_count: item.like_count,
    share_count: item.share_count,
    favorite_count: item.favorite_count,
  }));
  if (!items.length || !activeGame.value) return;
  try {
    const res = await axios.post(`${API_BASE}/games/${activeGame.value.id}/guides/import`, { items });
    applyGuideList(res.data);
    showToast(`已录入 ${items.length} 条攻略`, 'success');
    closeAllDrawers();
  } catch (e) {
    showToast(apiFailMsg(e, '录入失败'), 'error');
  }
};

const openGuideLink = (item) => {
  if (!item?.canonical_url) return;
  window.open(item.canonical_url, '_blank', 'noopener');
};

const markGuideCandidateRemoved = (item) => {
  const itemId = item?.id || item?.imported_id;
  guideScrapeResults.value = (guideScrapeResults.value || []).map((row) => {
    const same = (itemId && row.imported_id === itemId)
      || (item.source && item.source_id && row.source === item.source && row.source_id === item.source_id);
    if (!same) return row;
    return { ...row, already_imported: false, imported_id: null };
  });
  const key = item?.source && item?.source_id ? `${item.source}:${item.source_id}` : '';
  if (key && guideScrapeSelected.value[key]) {
    const next = { ...guideScrapeSelected.value };
    delete next[key];
    guideScrapeSelected.value = next;
  }
};

const deleteGameGuide = async (item) => {
  const itemId = item?.id || item?.imported_id;
  if (!itemId || !activeGame.value) return;
  if (!await requestConfirmation(`确定要移除攻略「${guideDisplayTitle(item)}」吗？移除后可重新刮削录入。`)) return;
  try {
    await axios.delete(`${API_BASE}/games/${activeGame.value.id}/guides/${itemId}`);
    const res = await axios.get(`${API_BASE}/games/${activeGame.value.id}/guides`);
    applyGuideList(res.data);
    markGuideCandidateRemoved(item);
    showToast('已移除攻略', 'success');
  } catch (e) {
    showToast(apiFailMsg(e, '移除攻略失败'), 'error');
  } finally {
    refreshIcons();
  }
};

const onSelectAuthPlatform = (p) => {
  if (isPlatformBindingInProgress.value) return;
  if (authPlatformTab.value === p) return;
  authPlatformTab.value = p;
  if (currentView.value === 'auth_view' || showPlatformSyncModal.value) {
    state.syncRouteHash();
  }
  fetchCurrentPlatformAccount().finally(() => nextTick(() => refreshIcons()));
};


  return {
    applyGameCalibration, archiveValue, backToHome, cachedStats, calibrationKeyword, calibrationLoading, calibrationResults, calibrationSaving, calibrationSearched, calibrationSource, canDeleteHeroImage, cancelEditGameTitle, cancelInlineCollectionEdit, clearSearch, collectionPlatformOptions, collectionRegionOptions, collectionProgress, collectionTabs, confirmDeleteScreenshot, copiedText, copyText, currentAvailableMediaTypes, currentAvailablePurchaseChannels, currentDetailScreenshotIndex, currentGamesQueryKey, currentHeroGallery, currentPage, currentSortLabel, customPurchaseChannel, debounceSearch, deleteCollection, deleteGameGuide, detailGalleryMode, detailScreenshotLoading, detailScreenshotPending, editingGameTitle, extractCnyPrice, fetchGameCounts, fetchGameGuides, fetchGames, fetchHardwareCounts, fetchSeq, fetchSidebarCounts, fetchStats, formData, formatCoverSource, formatGuideCount, getGuideCategoryClass, getGuideCoverTone, getGuideSourceClass, getGuideSourceLabel, guideDisplayTitle, gameDetailNeedsMediaRefresh, gameGuides, guideSharedAcrossPlatforms, gameListScrollTop, gameTitleDraft, getCardRatingBadgeClass, getChannelsForPlatform, getCollectionBusinessFields, getCollectionTabTone, getDisplayCollection, getGameMaps, getGamePlatformStyle, getGameScreenshots, guideCoverSrc, getHeroBanner, getHeroGallery, getMediaTypeIcon, getMediaTypesForPlatform, getPlatformAvatarBgClass, getPlatformBadgeClass, getPlatformBadgeLabel, getPlatformCount, getPlatformIcon, getPlayHoursToneClass, getPlayStatusColor, getPlayStatusIconClass, getPlayStatusIconSvg, getPlayStatusLabel, getRatingBadgeClass, getRegionFlag, getScrapeSourceBadgeClass, getScrapeSourceLabel, GUIDE_CATEGORIES, guideScrapeCategory, guideScrapeHasMore, guideScrapeKeyword, guideScrapeLoading, guideScrapeLoadingMore, guideScrapeResults, guideScrapeSearched, guideScrapeSelected, guideScrapeType, guideScrapeWarning, guidesLoading, guideTypeCounts, guideTypeFilter, handleContainerScroll, handleScrapeKeydown, handleSearchKeydown, hasMore, importSelectedGuides, loadMoreGuideScrape, onGuideScrapeScroll, initFormData, inlineCollectionForm, inlineEditingCollectionId, instantSearch, isAllGamesNav, isDetailScreenshotLoading, isGamePassCollection, isPsPlusCollection, lastGamesQueryKey, loadMoreGames, loadingMore, selectSubTab, subTabOptions, markDetailScreenshotLoaded, mediaFilterOptions, observer, onGuideCoverError, onInlineCollectionPlatformChange, onMediaTypeChange, onPlatformChange, onPurchaseChannelSelectChange, onSelectAllGames, onSelectAuthPlatform, onSelectPlatform, onSortDropdownChange, openAddDrawer, openGameCalibrationDrawer, openGameDetail, openGuideLink, openGuideScrapeDrawer, openPreviewImage, otherPlatformCollectionEntries, pageSize, platformDistributionTotal, platformTabs, prepareInlineSelect, refreshActiveGameDetail, refreshAll, refreshCurrentView, saveGameTitle, saveInlineCollection, savingGameTitle, savingInlineCollection, scheduleDetailMediaRefresh, scrapeKeyword, scrapeLoading, scrapeResults, scrapeSearched, scrapeSource, scrapeSourceOptions, scrollContainer, scrollSentinel, searchCalibrationGames, searchGameGuides, searchScrape, searchTimer, selectCollectionTab, selectMediaFilter, selectScrapeItem, selectSort, selectedCalibrationItem, selectedCollectionTab, selectedCollectionTabKey, selectedDetailScreenshot, selectedHeroImage, selectedPurchaseChannel, selectedScrapeItem, setGuideScrapeCategory, setGuideScrapeType, setupIntersectionObserver, showAllScrapeResults, showGuideScrapeDrawer, showNextDetailScreenshot, showPreviousDetailScreenshot, showSortDropdown, sidebarGamesTotal, sortOptions, startEditGameTitle, startInlineCollectionEdit, stats, statsDefaults, submitCreateGame, submitting, switchDetailGalleryMode, switchDetailScreenshot, toastTimer, toggleGuideCandidate, toggleSortDropdown, totalGames, totalPages, validateAndCorrectChannel, visibleGuides
  };
}
