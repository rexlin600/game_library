/**
 * Hardware module
 */
export function createHardware(state) {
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
    apiFailMsg,
    applyCommonCatalog,
    applyPlatformAccountEnvelope,
    authPlatformTab,
    authorizeAndOpenExternal,
    axios,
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
    currentPlatformAccount,
    currentPlatformSessionError,
    currentPlatformSyncType,
    currentView,
    defaultFilterTab,
    epicAuthorizationCode,
    epicAuthorizationFeedback,
    epicAuthorizationInput,
    epicConnecting,
    fetchAllPlatformsReadyStatus,
    fetchCurrentPlatformAccount,
    fetchCurrentPlatformSyncStatus,
    formatSyncDate,
    games,
    getInitialRouteState,
    getPlatformDisplayLabel,
    hardwareCategoryAll,
    hardwareTotalCount,
    initialRouteState,
    isCurrentPlatformReadyToSync,
    isPlatformBindingInProgress,
    loadAuthSurface,
    loadCommonOptions,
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
    onceInflight,
    openAuthViewForPlatform,
    openCurrentPlatformSyncModal,
    openEpicAuthorization,
    openExternalAuthorization,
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
    searchQuery,
    selectedMedia,
    selectedPlatform,
    selectedSort,
    setPlatformSyncFailure,
    showAddDrawer,
    showAddHardwareDrawer,
    showGameCalibrationDrawer,
    showHardwareCalibrationDrawer,
    showPlatformSyncModal,
    showToast,
    startCurrentPlatformSync,
    steamApiKeyInput,
    steamAuthorizationFeedback,
    steamConnecting,
    steamIdInput,
    submitNintendoTokenAndSync,
    submitPsnTokenAndSync,
    submitSteamIdAndSync,
    submitXboxKeyAndSync,
    syncCompletionNotificationArmed,
    toasts,
    unbindCurrentPlatformAccount,
    watch,
    writeJsonCache,
    xboxApiKeyInput,
    xboxConnecting
  } = state;

  // fetchStats 由 games 模块后置挂到 state，保存/删除时再取，避免初始化时未定义。
  const fetchStats = (...args) => state.fetchStats(...args);

// ==================== 硬件资产管理模块 (Hardware Assets) ====================
const hardwareCategoryOptions = computed(() => (
  commonCatalog.value?.hardware_categories?.length
    ? commonCatalog.value.hardware_categories
    : [
        { value: '游戏主机', label: '游戏主机 (PS / Switch / Xbox 等)' },
        { value: '游戏外设', label: '游戏外设 (手柄 / 键鼠 / 摇杆 等)' },
        { value: 'PC / 掌机', label: 'PC / 掌机 (Steam Deck / 掌机 / PC)' },
        { value: '其他配件', label: '其他配件 (VR / 耳机 / 拓展坞 等)' }
      ]
));

const hardwareStatusOptions = computed(() => (
  commonCatalog.value?.hardware_statuses?.length
    ? commonCatalog.value.hardware_statuses
    : [
        { value: 'active', label: '主力服役中', dot: 'bg-emerald-500' },
        { value: 'idle', label: '闲置备用', dot: 'bg-amber-500' },
        { value: 'collected', label: '收藏封箱', dot: 'bg-blue-500' },
        { value: 'repairing', label: '故障保修', dot: 'bg-rose-500' },
        { value: 'sold', label: '已转手回血', dot: 'bg-slate-400' }
      ]
));

const hardwareConditionOptions = computed(() => (
  commonCatalog.value?.hardware_conditions?.length
    ? commonCatalog.value.hardware_conditions
    : [
        { value: '全新未拆', label: '全新未拆 (Sealed)' },
        { value: '99新/仅拆封', label: '99新 / 仅拆封' },
        { value: '95新/微瑕', label: '95新 / 微瑕' },
        { value: '9成新/正常成色', label: '9成新 / 正常使用' },
        { value: '战损/功能完好', label: '战损 / 功能完好' }
      ]
));

const hardwarePurchaseChannels = computed(() => (
  commonCatalog.value?.hardware_purchase_channels?.length
    ? commonCatalog.value.hardware_purchase_channels
    : [
  {
    group: '品牌官方旗舰店 / 官网',
    options: [
      { value: '索尼官方旗舰店', label: '索尼 PlayStation 官方店' },
      { value: '任天堂官方旗舰店', label: '任天堂官方旗舰店 / 授权店' },
      { value: '微软官方商城', label: '微软 Microsoft 官方商城' },
      { value: 'ROG 玩家国度官方', label: 'ROG 玩家国度官方旗舰店' },
      { value: 'Steam 硬件商店', label: 'Steam 硬件官方直邮' },
      { value: '雷蛇/罗技官方店', label: '雷蛇 / 罗技官方旗舰店' },
      { value: '八位堂/飞智官方店', label: '八位堂 / 飞智官方店' }
    ]
  },
  {
    group: '主流电商零售平台',
    options: [
      { value: '京东自营', label: '京东自营 (次日达)' },
      { value: '拼多多', label: '拼多多 (百亿补贴)' },
      { value: '淘宝/天猫', label: '淘宝 / 天猫精选' },
      { value: '抖音电商', label: '抖音电商 / 直播间' },
      { value: '闲鱼', label: '闲鱼 (个人二手/转让)' }
    ]
  },
  {
    group: '海外海淘与线下数码店',
    options: [
      { value: '海外海淘', label: '海外海淘 (日亚 / 美亚 / B&H)' },
      { value: '线下数码电玩店', label: '线下数码城 / 电玩专卖店' },
      { value: '朋友赠送', label: '朋友赠送 / 礼品' },
      { value: '其他', label: '其他渠道 (手动备注)' }
    ]
  }
]
));

const hardwareList = ref([]);
const hardwareCurrentPage = ref(1);
const hardwarePageSize = ref(24);
const totalHardware = ref(0);
const totalHardwarePages = ref(1);
const hardwareLoading = ref(initialRouteState.view === 'hardware_home');
const hardwareLoadingMore = ref(false);
const hasMoreHardware = computed(() => hardwareList.value.length < totalHardware.value);
const hardwareScrollContainer = ref(null);
const hardwareScrollSentinel = ref(null);
let hardwareObserver = null;
let hardwareFetchSeq = 0;
let lastHardwareQueryKey = '';
const selectedHardwareCategory = ref(initialRouteState.hardwareCategory);
const selectedHardwareStatus = ref(initialRouteState.hardwareStatus);
const showHardwareStatusDropdown = ref(false);
const currentHardwareStatusLabel = computed(() => {
  const opt = hardwareStatusOptions.value.find(o => o.value === selectedHardwareStatus.value);
  return opt ? opt.label : '全部状态';
});

const toggleHardwareStatusDropdown = () => {
  showHardwareStatusDropdown.value = !showHardwareStatusDropdown.value;
  if (showHardwareStatusDropdown.value) {
    setTimeout(() => refreshIcons(), 50);
  }
};

const selectHardwareStatus = (val) => {
  selectedHardwareStatus.value = val;
  showHardwareStatusDropdown.value = false;
  state.syncRouteHash();
  fetchHardware();
  setTimeout(() => refreshIcons(), 50);
};
const activeHardware = ref(null);
const hardwareScrapeKeyword = ref('');
const hardwareScrapeLoading = ref(false);
const hardwareScrapeSearched = ref(false);
const hardwareScrapeResults = ref([]);
const hardwareCalibrationKeyword = ref('');
const hardwareCalibrationLoading = ref(false);
const hardwareCalibrationSearched = ref(false);
const hardwareCalibrationResults = ref([]);
const selectedHardwareCalibrationItem = ref(null);
const hardwareCalibrationSaving = ref(false);
const selectedHwChannel = ref('京东自营');
const customHwChannel = ref('');
const hardwareSubmitting = ref(false);

const inlineEditingHardwareProfile = ref(false);
const inlineHardwareProfileForm = ref(null);
const savingInlineHardwareProfile = ref(false);
const inlineEditingHardwareAssetId = ref(null);
const inlineHardwareAssetForm = ref(null);
const inlineSelectedHwChannel = ref('京东自营');
const inlineCustomHwChannel = ref('');
const savingInlineHardwareAsset = ref(false);

const initHardwareFormData = () => ({
  name: '',
  original_name: '',
  category: '游戏主机',
  brand: 'Sony',
  model_version: '',
  color: '',
  release_date: null,
  official_price: '',
  specs: '',
  summary: '',
  cover_url: '',
  banner_url: '',
  photos: null,
  asset: {
    serial_number: '',
    condition: '全新未拆',
    purchase_price: 3999.0,
    purchase_currency: 'CNY',
    purchase_platform: '京东自营',
    purchase_date: new Date().toISOString().split('T')[0],
    status: 'active',
    storage_location: '',
    notes: ''
  }
});

const hardwareFormData = ref(initHardwareFormData());

const currentHardwareQueryKey = () => [
  selectedHardwareCategory.value || '',
  selectedHardwareStatus.value || '',
  (searchQuery.value || '').trim()
].join('|');

const fetchHardware = async (isAppend = false) => {
  const pageKey = isAppend ? hardwareCurrentPage.value + 1 : 1;
  const inflightKey = `hardware:${currentHardwareQueryKey()}|${isAppend ? 1 : 0}|${pageKey}`;
  return onceInflight(inflightKey, async () => {
    const currentSeq = ++hardwareFetchSeq;

    if (isAppend) {
      if (hardwareLoadingMore.value || !hasMoreHardware.value) return;
      hardwareLoadingMore.value = true;
      hardwareCurrentPage.value += 1;
    } else {
      hardwareLoading.value = true;
      hardwareCurrentPage.value = 1;
    }

    try {
      const params = {
        page: hardwareCurrentPage.value,
        page_size: hardwarePageSize.value
      };
      if (selectedHardwareCategory.value && selectedHardwareCategory.value !== hardwareCategoryAll()) {
        params.category = selectedHardwareCategory.value;
      }
      if (selectedHardwareStatus.value && selectedHardwareStatus.value.trim()) {
        params.status = selectedHardwareStatus.value.trim();
      }
      if (searchQuery.value && searchQuery.value.trim()) {
        params.q = searchQuery.value.trim();
      }

      const res = await axios.get(`${API_BASE}/hardware`, { params });
      if (currentSeq !== hardwareFetchSeq) return;

      const items = (res.data && res.data.items) || [];
      if (isAppend) {
        hardwareList.value = [...hardwareList.value, ...items];
      } else {
        hardwareList.value = items;
        lastHardwareQueryKey = currentHardwareQueryKey();
        if (hardwareScrollContainer.value) {
          hardwareScrollContainer.value.scrollTop = 0;
        }
      }
      totalHardware.value = Number(res.data && res.data.total != null ? res.data.total : hardwareList.value.length) || 0;
      totalHardwarePages.value = Number(res.data && res.data.total_pages != null ? res.data.total_pages : 1) || 1;
      if (res.data && res.data.page) hardwareCurrentPage.value = res.data.page;
    } catch (e) {
      if (currentSeq === hardwareFetchSeq) {
        console.error('获取硬件列表失败:', e);
        if (isAppend) hardwareCurrentPage.value -= 1;
      }
    } finally {
      if (currentSeq === hardwareFetchSeq) {
        hardwareLoading.value = false;
        hardwareLoadingMore.value = false;
        refreshIcons();
        setupHardwareIntersectionObserver();
      }
    }
  });
};

const loadMoreHardware = () => {
  if (currentView.value === 'hardware_home' && hasMoreHardware.value && !hardwareLoading.value && !hardwareLoadingMore.value) {
    fetchHardware(true);
  }
};

const handleHardwareContainerScroll = (e) => {
  const el = e.target;
  if (!el) return;
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 300) {
    loadMoreHardware();
  }
};

const setupHardwareIntersectionObserver = () => {
  if (hardwareObserver) {
    hardwareObserver.disconnect();
  }
  nextTick(() => {
    if (!hardwareScrollSentinel.value) return;
    hardwareObserver = new IntersectionObserver((entries) => {
      if (entries[0] && entries[0].isIntersecting) {
        loadMoreHardware();
      }
    }, {
      root: hardwareScrollContainer.value || null,
      rootMargin: '200px',
      threshold: 0.1
    });
    hardwareObserver.observe(hardwareScrollSentinel.value);
  });
};

const onSelectHardwareCategory = (cat) => {
  closeAllDrawers();
  const viewChanged = currentView.value !== 'hardware_home';
  selectedHardwareCategory.value = cat || hardwareCategoryAll();
  selectedHardwareStatus.value = '';
  searchQuery.value = '';
  selectedPlatform.value = '';
  selectedMedia.value = '';
  currentView.value = 'hardware_home';
  activeHardware.value = null;
  state.syncRouteHash(viewChanged);
  fetchHardware();
  refreshIcons();
};

const openHardwareDetail = (hw) => {
  activeHardware.value = hw;
  inlineEditingHardwareProfile.value = false;
  inlineEditingHardwareAssetId.value = null;
  currentView.value = 'hardware_detail';
  state.syncRouteHash(true);
  refreshIcons();
};

const backToHardwareHome = () => {
  inlineEditingHardwareProfile.value = false;
  inlineEditingHardwareAssetId.value = null;
  currentView.value = 'hardware_home';
  activeHardware.value = null;
  if (window.history.length > 1 && window.history.state && window.history.state.inApp) {
    window.history.back();
  } else {
    state.syncRouteHash(true);
  }
  if (!hardwareList.value.length) fetchHardware();
  refreshIcons();
};

const openAddHardwareDrawer = () => {
  hardwareFormData.value = initHardwareFormData();
  hardwareScrapeKeyword.value = '';
  hardwareScrapeResults.value = [];
  hardwareScrapeSearched.value = false;
  selectedHwChannel.value = '京东自营';
  customHwChannel.value = '';
  showAddHardwareDrawer.value = true;
  refreshIcons();
};

const searchHardwareScrape = async () => {
  if (!hardwareScrapeKeyword.value.trim()) return;
  hardwareScrapeLoading.value = true;
  hardwareScrapeSearched.value = false;
  hardwareScrapeResults.value = [];
  try {
    const res = await axios.get(`${API_BASE}/scrape/hardware`, {
      params: { query: hardwareScrapeKeyword.value.trim() }
    });
    hardwareScrapeResults.value = res.data || [];
    hardwareScrapeSearched.value = true;
  } catch (e) {
    console.error('硬件刮削失败:', e);
    hardwareScrapeSearched.value = true;
  } finally {
    hardwareScrapeLoading.value = false;
    refreshIcons();
  }
};

const searchHardwareCalibration = async () => {
  if (!hardwareCalibrationKeyword.value.trim()) return;
  hardwareCalibrationLoading.value = true;
  hardwareCalibrationSearched.value = false;
  hardwareCalibrationResults.value = [];
  selectedHardwareCalibrationItem.value = null;
  try {
    const res = await axios.get(`${API_BASE}/scrape/hardware`, {
      params: { query: hardwareCalibrationKeyword.value.trim() }
    });
    hardwareCalibrationResults.value = res.data || [];
  } catch (e) {
    console.error('硬件资料校准搜索失败:', e);
    showToast('搜索硬件资料失败，请稍后重试', 'error');
  } finally {
    hardwareCalibrationLoading.value = false;
    hardwareCalibrationSearched.value = true;
    refreshIcons();
  }
};

const openHardwareCalibrationDrawer = async () => {
  closeAllDrawers();
  hardwareCalibrationKeyword.value = activeHardware.value?.name || '';
  hardwareCalibrationResults.value = [];
  selectedHardwareCalibrationItem.value = null;
  hardwareCalibrationSearched.value = false;
  showHardwareCalibrationDrawer.value = true;
  refreshIcons();
  await searchHardwareCalibration();
};

const applyHardwareCalibration = async () => {
  if (!activeHardware.value || !selectedHardwareCalibrationItem.value) return;
  hardwareCalibrationSaving.value = true;
  try {
    const res = await axios.post(
      `${API_BASE}/hardware/${activeHardware.value.id}/calibrate`,
      selectedHardwareCalibrationItem.value
    );
    activeHardware.value = res.data;
    const index = hardwareList.value.findIndex(h => h.id === res.data.id);
    if (index !== -1) hardwareList.value[index] = res.data;
    showHardwareCalibrationDrawer.value = false;
    showToast('硬件资料已校准，显示名和原始名称未改动', 'success');
  } catch (e) {
    console.error('应用硬件资料校准失败:', e);
    showToast('应用硬件资料失败，请稍后重试', 'error');
  } finally {
    hardwareCalibrationSaving.value = false;
    refreshIcons();
  }
};

const selectHardwareScrapeItem = (item) => {
  hardwareFormData.value.name = item.name;
  hardwareFormData.value.original_name = item.name;
  hardwareFormData.value.category = item.category || '游戏主机';
  hardwareFormData.value.brand = item.brand || '未知';
  hardwareFormData.value.release_date = item.release_date || null;
  hardwareFormData.value.official_price = item.official_price || '';
  hardwareFormData.value.specs = item.specs || '';
  hardwareFormData.value.summary = item.summary || '';
  hardwareFormData.value.cover_url = item.cover_url || '';
  hardwareFormData.value.banner_url = item.banner_url || '';
  hardwareFormData.value.photos = item.photos || null;

  // 自动设置发售日为默认入手日期
  if (item.release_date) {
    hardwareFormData.value.asset.purchase_date = item.release_date;
  }

  // 自动换算指导售价填入入手价格
  if (item.official_price) {
    const cny = extractCnyPrice(item.official_price);
    if (cny) hardwareFormData.value.asset.purchase_price = cny;
  }

  // 默认品牌渠道预设
  if ((item.brand || '').includes('Sony') || (item.brand || '').includes('索尼')) {
    selectedHwChannel.value = '索尼官方旗舰店';
  } else if ((item.brand || '').includes('Nintendo') || (item.brand || '').includes('任天堂')) {
    selectedHwChannel.value = '任天堂官方旗舰店';
  } else if ((item.brand || '').includes('Microsoft') || (item.brand || '').includes('微软')) {
    selectedHwChannel.value = '微软官方商城';
  } else {
    selectedHwChannel.value = '京东自营';
  }
  hardwareFormData.value.asset.purchase_platform = selectedHwChannel.value;
};

const submitCreateHardware = async () => {
  if (!hardwareFormData.value.name.trim()) return showToast('请填写设备名称', 'warning');
  if (selectedHwChannel.value === '其他') {
    hardwareFormData.value.asset.purchase_platform = customHwChannel.value.trim() || '其他';
  } else {
    hardwareFormData.value.asset.purchase_platform = selectedHwChannel.value;
  }

  hardwareSubmitting.value = true;
  try {
    const payload = JSON.parse(JSON.stringify(hardwareFormData.value));
    if (!payload.release_date) payload.release_date = null;
    if (!payload.asset.purchase_date) payload.asset.purchase_date = null;
    if (!payload.asset.purchase_price || isNaN(payload.asset.purchase_price)) payload.asset.purchase_price = 0;

    const res = await axios.post(`${API_BASE}/hardware`, payload);
    showAddHardwareDrawer.value = false;
    await fetchHardware();
    await fetchStats();
    openHardwareDetail(res.data);
  } catch (e) {
    showToast('录入硬件失败，请检查输入', 'error');
  } finally {
    hardwareSubmitting.value = false;
  }
};

const deleteHardware = async (id) => {
  if (!await requestConfirmation('确定要删除该硬件档案及其所有资产记录吗？此操作不可恢复。')) return;
  try {
    await axios.delete(`${API_BASE}/hardware/${id}`);
    await fetchHardware();
    await fetchStats();
    backToHardwareHome();
  } catch (e) {
    showToast('删除硬件失败', 'error');
  }
};

const startInlineHardwareProfileEdit = () => {
  inlineHardwareProfileForm.value = {
    name: activeHardware.value.name || '', original_name: activeHardware.value.original_name || '',
    category: activeHardware.value.category || '游戏主机', brand: activeHardware.value.brand || '',
    model_version: activeHardware.value.model_version || '', color: activeHardware.value.color || '',
    release_date: activeHardware.value.release_date || '', official_price: activeHardware.value.official_price || '',
    specs: activeHardware.value.specs || '', summary: activeHardware.value.summary || '',
    cover_url: activeHardware.value.cover_url || '', banner_url: activeHardware.value.banner_url || '',
    photos: activeHardware.value.photos || '', source: activeHardware.value.source || 'MANUAL', source_id: activeHardware.value.source_id || ''
  };
  inlineEditingHardwareProfile.value = true;
  refreshIcons();
};

const cancelInlineHardwareProfileEdit = () => {
  inlineEditingHardwareProfile.value = false;
  inlineHardwareProfileForm.value = null;
  refreshIcons();
};

const saveInlineHardwareProfile = async () => {
  if (!inlineHardwareProfileForm.value?.name?.trim() || !inlineHardwareProfileForm.value?.brand?.trim()) return showToast('请填写设备名称和品牌', 'warning');
  savingInlineHardwareProfile.value = true;
  try {
    const form = inlineHardwareProfileForm.value;
    const payload = Object.fromEntries(Object.entries(form).map(([key, value]) => [key, value === '' ? null : value]));
    delete payload.original_name;
    const res = await axios.patch(`${API_BASE}/hardware/${activeHardware.value.id}`, payload);
    activeHardware.value = res.data;
    await fetchHardware();
    cancelInlineHardwareProfileEdit();
    showToast('硬件档案已保存', 'success');
    refreshIcons();
  } catch (e) {
    showToast('保存硬件档案失败，请检查输入', 'error');
  } finally {
    savingInlineHardwareProfile.value = false;
  }
};

const startInlineHardwareAssetEdit = (asset) => {
  const knownChannels = hardwarePurchaseChannels.value.flatMap(group => group.options.map(option => option.value));
  inlineEditingHardwareAssetId.value = asset.id;
  inlineSelectedHwChannel.value = knownChannels.includes(asset.purchase_platform) ? asset.purchase_platform : '其他';
  inlineCustomHwChannel.value = knownChannels.includes(asset.purchase_platform) ? '' : (asset.purchase_platform || '');
  inlineHardwareAssetForm.value = {
    serial_number: asset.serial_number || '', condition: asset.condition || '全新未拆', purchase_price: asset.purchase_price ?? 0,
    purchase_currency: asset.purchase_currency || 'CNY', purchase_platform: asset.purchase_platform || '京东自营',
    purchase_date: asset.purchase_date || '', status: asset.status || 'active', storage_location: asset.storage_location || '', notes: asset.notes || ''
  };
  refreshIcons();
};

const cancelInlineHardwareAssetEdit = () => {
  inlineEditingHardwareAssetId.value = null;
  inlineHardwareAssetForm.value = null;
  inlineCustomHwChannel.value = '';
  refreshIcons();
};

const saveInlineHardwareAsset = async (assetId) => {
  const form = inlineHardwareAssetForm.value;
  const price = Number(form?.purchase_price);
  if (!form || !Number.isFinite(price) || price < 0) return showToast('请填写合法的入手价格', 'warning');
  savingInlineHardwareAsset.value = true;
  try {
    const payload = {
      condition: form.condition,
      purchase_price: price,
      purchase_currency: form.purchase_currency || 'CNY',
      purchase_platform: inlineSelectedHwChannel.value === '其他'
        ? (inlineCustomHwChannel.value.trim() || '其他')
        : inlineSelectedHwChannel.value,
      purchase_date: form.purchase_date || null,
      serial_number: form.serial_number || null,
      status: form.status,
      storage_location: form.storage_location || null,
      notes: form.notes || null
    };
    const res = await axios.patch(`${API_BASE}/hardware/${activeHardware.value.id}/assets/${assetId}`, payload);
    const index = activeHardware.value.assets.findIndex(asset => asset.id === assetId);
    if (index !== -1) activeHardware.value.assets[index] = res.data;
    await Promise.all([fetchHardware(), fetchStats()]);
    cancelInlineHardwareAssetEdit();
    showToast('硬件资产已保存', 'success');
    refreshIcons();
  } catch (e) {
    showToast(apiFailMsg(e, '保存硬件资产失败，请检查输入'), 'error');
  } finally {
    savingInlineHardwareAsset.value = false;
  }
};

const deleteInlineHardwareAsset = async (assetId) => {
  if (!await requestConfirmation('确定要删除该硬件资产版本吗？')) return;
  savingInlineHardwareAsset.value = true;
  try {
    await axios.delete(`${API_BASE}/hardware/${activeHardware.value.id}/assets/${assetId}`);
    const updated = await axios.get(`${API_BASE}/hardware/${activeHardware.value.id}`);
    activeHardware.value = updated.data;
    if (!activeHardware.value.assets || activeHardware.value.assets.length === 0) {
      backToHardwareHome();
    }
    await fetchHardware();
    await fetchStats();
    cancelInlineHardwareAssetEdit();
    refreshIcons();
  } catch (e) {
    showToast('删除版本失败', 'error');
  } finally {
    savingInlineHardwareAsset.value = false;
  }
};

const getHardwareStatusLabel = (st) => {
  const opt = hardwareStatusOptions.value.find(o => o.value === st);
  if (opt) return opt.label;
  const map = { active: '主力服役中', idle: '闲置备用', collected: '收藏封箱', repairing: '故障保修', sold: '已转手回血' };
  return map[st] || '服役中';
};

const getHardwareStatusDotClass = (st) => {
  const opt = hardwareStatusOptions.value.find(o => o.value === st);
  if (opt && opt.dot) return opt.dot;
  const map = { active: 'bg-emerald-500', idle: 'bg-amber-500', collected: 'bg-blue-500', repairing: 'bg-rose-500', sold: 'bg-slate-400' };
  return map[st] || 'bg-emerald-500';
};

const getHardwareStatusBadgeClass = (st) => {
  const map = {
    active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    idle: 'bg-amber-50 text-amber-700 border-amber-200',
    collected: 'bg-blue-50 text-blue-700 border-blue-200',
    repairing: 'bg-rose-50 text-rose-700 border-rose-200',
    sold: 'bg-slate-100 text-slate-600 border-slate-200'
  };
  return map[st] || 'bg-slate-100 text-slate-700 border-slate-200';
};

const getHardwareTotalValue = (hw) => {
  if (!hw.assets || hw.assets.length === 0) return '0.00';
  const sum = hw.assets.reduce((acc, a) => acc + (a.purchase_price || 0), 0);
  return sum.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};


  return {
    activeHardware, applyHardwareCalibration, backToHardwareHome, cancelInlineHardwareAssetEdit, cancelInlineHardwareProfileEdit, currentHardwareQueryKey, currentHardwareStatusLabel, customHwChannel, deleteHardware, deleteInlineHardwareAsset, fetchHardware, getHardwareStatusBadgeClass, getHardwareStatusDotClass, getHardwareStatusLabel, getHardwareTotalValue, handleHardwareContainerScroll, hardwareCalibrationKeyword, hardwareCalibrationLoading, hardwareCalibrationResults, hardwareCalibrationSaving, hardwareCalibrationSearched, hardwareCategoryOptions, hardwareConditionOptions, hardwareCurrentPage, hardwareFetchSeq, hardwareFormData, hardwareList, hardwareLoading, hardwareLoadingMore, hardwareObserver, hardwarePageSize, hardwarePurchaseChannels, hardwareScrapeKeyword, hardwareScrapeLoading, hardwareScrapeResults, hardwareScrapeSearched, hardwareScrollContainer, hardwareScrollSentinel, hardwareStatusOptions, hardwareSubmitting, hasMoreHardware, initHardwareFormData, inlineCustomHwChannel, inlineEditingHardwareAssetId, inlineEditingHardwareProfile, inlineHardwareAssetForm, inlineHardwareProfileForm, inlineSelectedHwChannel, lastHardwareQueryKey, loadMoreHardware, onSelectHardwareCategory, openAddHardwareDrawer, openHardwareCalibrationDrawer, openHardwareDetail, saveInlineHardwareAsset, saveInlineHardwareProfile, savingInlineHardwareAsset, savingInlineHardwareProfile, searchHardwareCalibration, searchHardwareScrape, selectHardwareScrapeItem, selectHardwareStatus, selectedHardwareCalibrationItem, selectedHardwareCategory, selectedHardwareStatus, selectedHwChannel, setupHardwareIntersectionObserver, showHardwareStatusDropdown, startInlineHardwareAssetEdit, startInlineHardwareProfileEdit, submitCreateHardware, toggleHardwareStatusDropdown, totalHardware, totalHardwarePages
  };
}
