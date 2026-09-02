/**
 * Platform Sync module
 */
export function createPlatformSync(state) {
  const {
    API_BASE,
    COMMON_OPTIONS_SESSION_KEY,
    FALLBACK_FILTER_TAB_PLATFORMS,
    HARDWARE_TOTAL_KEY,
    PLATFORM_COUNTS_KEY,
    READY_STATUS_SESSION_KEY,
    SIDEBAR_STATS_KEY,
    activeGame,
    apiFailMsg,
    applyCommonCatalog,
    authPlatformTab,
    axios,
    catalogDefault,
    catalogDefaults,
    catalogList,
    closeAllDrawers,
    collectionPlatformsForFilter,
    commonCatalog,
    computed,
    currentView,
    defaultFilterTab,
    games,
    getInitialRouteState,
    hardwareCategoryAll,
    hardwareTotalCount,
    initialRouteState,
    loadCommonOptions,
    loading,
    nextTick,
    onMounted,
    onceInflight,
    platformNavCounts,
    platformNavTotal,
    previewImageUrl,
    readJsonCache,
    ref,
    refreshIcons,
    removeToast,
    resolveFilterTab,
    resolveSyncPlatformCode,
    searchQuery,
    selectedMedia,
    selectedPlatform,
    selectedSort,
    showAddDrawer,
    showAddHardwareDrawer,
    showGameCalibrationDrawer,
    showHardwareCalibrationDrawer,
    showToast,
    toasts,
    watch,
    writeJsonCache
  } = state;

  // fetchGames / fetchStats 由后续 games 模块挂到 state，同步完成回调里再取。
  const fetchGames = (...args) => state.fetchGames(...args);
  const fetchStats = (...args) => state.fetchStats(...args);

// ==================== 多主机与 PC 数字版游戏库增量对账同步模块 ====================
const showPlatformSyncModal = ref(false);
const platformSyncModalLoading = ref(false);
const steamIdInput = ref('');
const steamApiKeyInput = ref('');
const steamConnecting = ref(false);
const psnConnecting = ref(false);
const xboxConnecting = ref(false);
const steamAuthorizationFeedback = ref(null);
const epicAuthorizationCode = ref('');
const epicAuthorizationInput = ref(null);
const epicConnecting = ref(false);
const epicAuthorizationFeedback = ref(null);
const nintendoAuthorizationUrl = ref('');
const nintendoSessionId = ref('');
const nintendoRedirectUrl = ref('');
const nintendoAuthorizationLoading = ref(false);
const nintendoConnecting = ref(false);
const nintendoAuthorizationFeedback = ref(null);
const confirmation = ref(null);
const requestConfirmation = (message) => new Promise(resolve => { confirmation.value = { message, resolve }; nextTick(() => refreshIcons()); });
const resolveConfirmation = (approved) => {
  const pending = confirmation.value;
  confirmation.value = null;
  if (pending) pending.resolve(approved);
};
const currentPlatformSessionError = ref('');
let platformSyncTimer = null;
let platformSyncPollInFlight = false;
// 按平台标记：仅对本次点击「立即同步」发起的任务展示完成 Toast，避免历史完成态误报。
const syncCompletionNotificationArmedMap = Object.create(null);

const isPlatformSyncActiveStatus = (status) => status === 'running' || status === 'syncing';

const listActiveSyncPlatforms = () =>
  Object.entries(platformSyncStatesMap.value || {})
    .filter(([, state]) => isPlatformSyncActiveStatus((state || {}).status))
    .map(([pType]) => pType);

/** 判断指定平台（同步码或 UI tab 标签）是否正在后台同步 */
const isPlatformSyncing = (pTypeOrTab) => {
  const code = resolveSyncPlatformCode(pTypeOrTab) || String(pTypeOrTab || '').toUpperCase();
  return isPlatformSyncActiveStatus((platformSyncStatesMap.value[code] || {}).status);
};

const platformReadyMap = ref({
  STEAM: false,
  EPIC: false,
  PSN: false,
  XBOX: false,
  NINTENDO: false
});

const currentPlatformSyncType = computed(() => {
  const p = (showPlatformSyncModal.value || currentView.value === 'auth_view' ? authPlatformTab.value : selectedPlatform.value) || '';
  return resolveSyncPlatformCode(p) || 'STEAM';
});

const isCurrentPlatformReadyToSync = computed(() => {
  const pType = currentPlatformSyncType.value;
  return !!platformReadyMap.value[pType] || !!platformAccountsMap.value[pType];
});

const isPlatformBindingInProgress = computed(() =>
  steamConnecting.value
  || psnConnecting.value
  || xboxConnecting.value
  || nintendoConnecting.value
  || epicConnecting.value
);

const fetchAllPlatformsReadyStatus = async () => {
  return onceInflight('sync:ready-status', async () => {
    try {
      const res = await axios.get(`${API_BASE}/sync/boards`);
      const items = (res.data && res.data.items) || [];
      items.forEach((card) => applyPlatformAccountEnvelope(card.platform, card));
      try { sessionStorage.setItem(READY_STATUS_SESSION_KEY, '1'); } catch (e) {}
    } catch (e) {
      console.error('获取各平台就绪状态失败:', e);
    }
  });
};

const platformAccountsMap = ref({
  STEAM: null,
  PSN: null,
  XBOX: null,
  NINTENDO: null,
  EPIC: null
});
const currentPlatformAccount = computed(() => {
  return platformAccountsMap.value[currentPlatformSyncType.value] || null;
});

const createIdlePlatformSyncState = () => ({
  status: 'idle', total_games: 0, processed: 0, new_added: 0, updated: 0,
  excluded_tools: 0, current_title: '', current_app_name: '', progress_percent: 0, error_msg: ''
});
const platformSyncStatesMap = ref({
  STEAM: createIdlePlatformSyncState(),
  PSN: createIdlePlatformSyncState(),
  XBOX: createIdlePlatformSyncState(),
  NINTENDO: createIdlePlatformSyncState(),
  EPIC: createIdlePlatformSyncState()
});
const platformSyncState = computed({
  get: () => platformSyncStatesMap.value[currentPlatformSyncType.value] || createIdlePlatformSyncState(),
  set: (val) => {
    platformSyncStatesMap.value[currentPlatformSyncType.value] = val;
  }
});
const resetPlatformSyncState = (pType = null) => {
  const target = pType || currentPlatformSyncType.value;
  if (platformSyncStatesMap.value[target]) {
    platformSyncStatesMap.value[target] = createIdlePlatformSyncState();
  }
};
// 完成态代表一次同步流程已完整结束，即使远端清单为空，也应以 100% 呈现。
// 避免后端在“0 款游戏”时没有可累加的处理进度，导致完成提示与 0% 同时出现。
const platformSyncProgressPercent = computed(() => {
  if (platformSyncState.value.status === 'completed') return 100;
  const value = Number(platformSyncState.value.progress_percent);
  return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
});

const platformSyncSummary = computed(() => {
  const state = platformSyncState.value || {};
  const status = state.status || 'idle';
  if (status === 'idle') return null;

  const number = (value) => Number.isFinite(Number(value)) ? Number(value) : 0;
  const total = number(state.total_games);
  const processed = number(state.processed);
  const added = number(state.new_added);
  const updated = number(state.updated);
  const removed = number(state.removed);
  const skipped = number(state.excluded_tools);
  const currentTitle = state.current_title || state.current_app_name;
  const error = String(state.error_msg || '').trim();

  if (status === 'authorization_completed') {
    return {
      title: '账号授权完成',
      toneClass: 'text-emerald-700',
      progress: null,
      metrics: [],
      message: '账号已连接，可点击“立即同步”读取游戏库。'
    };
  }

  if (status === 'failed') {
    return {
      title: '本次同步异常',
      toneClass: 'text-rose-700',
      progress: null,
      metrics: total || processed ? [
        { label: '已处理', value: total ? `${processed}/${total}` : processed },
        { label: '新增', value: added },
        { label: '更新', value: updated }
      ] : [],
      message: error || '同步未完成，请稍后重试。'
    };
  }

  if (status === 'running' || status === 'syncing') {
    return {
      title: '正在同步',
      toneClass: 'text-blue-700',
      progress: platformSyncProgressPercent.value,
      metrics: [
        { label: '已处理', value: total ? `${processed}/${total}` : processed },
        { label: '新增', value: added },
        { label: '更新', value: updated }
      ],
      message: currentTitle ? `当前：${currentTitle}` : '正在读取游戏库…'
    };
  }

  const metrics = [
    { label: '已处理', value: total || processed },
    { label: '新增', value: added },
    { label: '更新', value: updated }
  ];
  if (removed) metrics[2] = { label: '移除', value: removed };
  if (skipped) metrics[2] = { label: '跳过', value: skipped };
  return {
    title: status === 'cancelled' ? '本次同步已取消' : '本次同步完成',
    toneClass: status === 'cancelled' ? 'text-amber-700' : 'text-emerald-700',
    progress: null,
    metrics,
    message: error || ''
  };
});

const setPlatformSyncFailure = (message) => {
  platformSyncState.value = {
    ...platformSyncState.value,
    status: 'failed',
    error_msg: String(message || '操作未完成，请稍后重试。').trim()
  };
};

const applyPlatformAccountEnvelope = (pType, data) => {
  const payload = data || {};
  if (pType === currentPlatformSyncType.value) {
    currentPlatformSessionError.value = payload.session_error || '';
  }
  platformAccountsMap.value = { ...platformAccountsMap.value, [pType]: payload.account || null };
  platformReadyMap.value = { ...platformReadyMap.value, [pType]: payload.ready != null ? !!payload.ready : !!payload.has_env_key };
  if (payload.sync_state && payload.sync_state.status) {
    platformSyncStatesMap.value = { ...platformSyncStatesMap.value, [pType]: payload.sync_state };
    if (isPlatformSyncActiveStatus(payload.sync_state.status)) {
      ensureActivePlatformSyncPolling();
    }
  }
};

const fetchCurrentPlatformAccount = async (targetPlatformType = null) => {
  const pType = targetPlatformType || currentPlatformSyncType.value;
  return onceInflight(`sync:account:${pType}`, async () => {
    try {
    const res = await axios.get(`${API_BASE}/sync/boards`, { params: { platform: pType } });
    const card = (res.data && res.data.items && res.data.items[0]) || {};
    applyPlatformAccountEnvelope(pType, card);
  } catch (e) {
    console.error('获取平台绑定账号失败:', e);
    platformAccountsMap.value[pType] = null;
    if (pType === currentPlatformSyncType.value) {
      currentPlatformSessionError.value = '无法获取授权状态，请稍后重试。';
    }
    platformReadyMap.value[pType] = false;
  }
  });
};

const getPlatformDisplayLabel = (p) => {
  const v = p || selectedPlatform.value || defaultFilterTab();
  return resolveFilterTab(v) || v;
};

const loadAuthSurface = async (force = false) => {
  const tasks = [fetchCurrentPlatformAccount()];
  if (force || !sessionStorage.getItem(READY_STATUS_SESSION_KEY)) {
    tasks.push(fetchAllPlatformsReadyStatus());
  }
  await Promise.all(tasks);
};

const openAuthViewForPlatform = (targetPlatform) => {
  closeAllDrawers();
  showPlatformSyncModal.value = false;
  const p = getPlatformDisplayLabel(targetPlatform || selectedPlatform.value || defaultFilterTab());
  authPlatformTab.value = p;
  currentView.value = 'auth_view';
  state.syncRouteHash();
  loadAuthSurface().finally(() => nextTick(() => refreshIcons()));
};

const openCurrentPlatformSyncModal = (targetPlatform) => {
  closeAllDrawers();
  const p = getPlatformDisplayLabel(targetPlatform || selectedPlatform.value || 'Steam');
  authPlatformTab.value = p;
  steamIdInput.value = '';
  steamApiKeyInput.value = '';
  steamAuthorizationFeedback.value = null;
  epicAuthorizationFeedback.value = null;
  nintendoAuthorizationUrl.value = '';
  nintendoSessionId.value = '';
  nintendoRedirectUrl.value = '';
  nintendoAuthorizationFeedback.value = null;
  // 1. 先立即打开弹窗并激活加载状态
  showPlatformSyncModal.value = true;
  platformSyncModalLoading.value = true;
  nextTick(() => refreshIcons());

  // 2. 再异步请求该平台的授权与账号信息（其它平台若在同步，轮询继续跑）
  Promise.all([fetchCurrentPlatformAccount()])
    .finally(() => {
      platformSyncModalLoading.value = false;
      if (listActiveSyncPlatforms().length) ensureActivePlatformSyncPolling();
      nextTick(() => refreshIcons());
    });
};

const closePlatformSyncModal = () => {
  showPlatformSyncModal.value = false;
  // 关闭弹窗不打断各平台后台同步，也不清空进度状态；轮询继续直到全部结束
};

const psnTokenInput = ref('');
const xboxApiKeyInput = ref('');
const nintendoSessionInput = ref('');

const openExternalAuthorization = (url, blockedMessage) => {
  const authWindow = window.open(url, '_blank', 'noopener');
  if (!authWindow) {
    setPlatformSyncFailure(blockedMessage);
    return false;
  }
  nextTick(() => refreshIcons());
  return true;
};

const authorizeAndOpenExternal = async (platform, blockedMessage) => {
  const res = await axios.post(`${API_BASE}/sync/authorize`, { platform });
  const prepare = (res.data && res.data.prepare) || {};
  if (!prepare.auth_url) {
    setPlatformSyncFailure('未能获取授权链接，请稍后重试。');
    return null;
  }
  if (!openExternalAuthorization(prepare.auth_url, blockedMessage)) return null;
  return prepare;
};

const openXboxAuthorization = async () => {
  try {
    await authorizeAndOpenExternal('XBOX', '请允许浏览器打开 OpenXBL 授权页面。');
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, '打开 Xbox 授权页面失败。'));
  }
};

const openEpicAuthorization = async () => {
  try {
    await authorizeAndOpenExternal('EPIC', '请允许浏览器打开 Epic 官方授权页面。');
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, '打开 Epic 授权页面失败。'));
  }
};

const connectSteamAccount = async () => {
  try {
    await authorizeAndOpenExternal('STEAM', '请允许浏览器打开 Steam 授权登录窗口。');
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, '打开 Steam 授权登录窗口失败。'));
  }
};

const submitSteamIdAndSync = async () => {
  if (steamConnecting.value) return;
  if (!steamIdInput.value.trim() || !steamApiKeyInput.value.trim()) {
    setPlatformSyncFailure('请同时填写 SteamID 与 Steam Web API Key。');
    return;
  }
  try {
    steamConnecting.value = true;
    const res = await axios.post(`${API_BASE}/sync/authorize`, {
      platform: 'STEAM',
      steam_id: steamIdInput.value.trim(),
      api_key: steamApiKeyInput.value.trim()
    });
    if (res.data && res.data.action === 'bound' && res.data.board) {
      applyPlatformAccountEnvelope('STEAM', res.data.board);
    }
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, 'Steam 绑定失败，请在弹窗重新授权。'));
  } finally {
    steamConnecting.value = false;
    nextTick(() => refreshIcons());
  }
};

const submitPsnTokenAndSync = async () => {
  if (psnConnecting.value) return;
  if (!psnTokenInput.value.trim()) {
    setPlatformSyncFailure('请输入 64 位 PSN NPSSO Token。');
    return;
  }
  try {
    psnConnecting.value = true;
    const res = await axios.post(`${API_BASE}/sync/bind`, {
      platform: 'PSN',
      token: psnTokenInput.value.trim()
    });
    applyPlatformAccountEnvelope('PSN', res.data);
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, 'PSN 授权验证失败。'));
  } finally {
    psnConnecting.value = false;
    nextTick(() => refreshIcons());
  }
};

const connectEpicAccount = async () => {
  if (epicConnecting.value) return;
  const authorizationCode = (typeof epicAuthorizationInput.value === 'string' ? epicAuthorizationInput.value : epicAuthorizationInput.value?.value || epicAuthorizationCode.value || '').trim();
  if (!authorizationCode) {
    setPlatformSyncFailure('请先输入 Epic Authorization Code。');
    return;
  }
  try {
    epicConnecting.value = true;
    const res = await axios.post(`${API_BASE}/sync/bind`, {
      platform: 'EPIC',
      authorization_code: authorizationCode
    });
    applyPlatformAccountEnvelope('EPIC', res.data);
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, 'Epic 授权码无效或已过期。'));
  } finally {
    epicConnecting.value = false;
    nextTick(() => refreshIcons());
  }
};

const openNintendoAuthorization = async () => {
  if (nintendoAuthorizationLoading.value) return;
  const authWindow = window.open('', '_blank');
  try {
    nintendoAuthorizationLoading.value = true;
    nintendoAuthorizationFeedback.value = null;
    const res = await axios.post(`${API_BASE}/sync/authorize`, { platform: 'NINTENDO' });
    const prepare = (res.data && res.data.prepare) || {};
    nintendoAuthorizationUrl.value = prepare.auth_url || '';
    nintendoSessionId.value = prepare.session_id || '';
    if (!prepare.auth_url) {
      if (authWindow) authWindow.close();
      setPlatformSyncFailure('未能获取 Nintendo 授权链接，请稍后重试。');
      return;
    }
    if (authWindow) authWindow.location.href = prepare.auth_url;
    else window.open(prepare.auth_url, '_blank', 'noopener');
  } catch (e) {
    if (authWindow) authWindow.close();
    setPlatformSyncFailure(apiFailMsg(e, '生成 Nintendo 授权链接失败。'));
  } finally {
    nintendoAuthorizationLoading.value = false;
  }
};

const connectNintendoAccount = async () => {
  if (nintendoConnecting.value) return;
  const token = nintendoSessionInput.value.trim() || nintendoRedirectUrl.value.trim();
  if (!token) {
    setPlatformSyncFailure('请输入 Session Token 或授权代码。');
    return;
  }
  try {
    nintendoConnecting.value = true;
    const res = await axios.post(`${API_BASE}/sync/bind`, {
      platform: 'NINTENDO',
      token: token,
      session_id: nintendoSessionId.value
    });
    applyPlatformAccountEnvelope('NINTENDO', res.data);
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, '任天堂授权验证失败。'));
  } finally {
    nintendoConnecting.value = false;
    nextTick(() => refreshIcons());
  }
};

const submitNintendoTokenAndSync = connectNintendoAccount;

const submitXboxKeyAndSync = async () => {
  if (xboxConnecting.value) return;
  if (!xboxApiKeyInput.value.trim()) {
    setPlatformSyncFailure('请输入 Xbox API Key / Token。');
    return;
  }
  try {
    xboxConnecting.value = true;
    const res = await axios.post(`${API_BASE}/sync/bind`, {
      platform: 'XBOX',
      token: xboxApiKeyInput.value.trim()
    });
    applyPlatformAccountEnvelope('XBOX', res.data);
  } catch (e) {
    setPlatformSyncFailure(apiFailMsg(e, 'Xbox 授权验证失败。'));
  } finally {
    xboxConnecting.value = false;
    nextTick(() => refreshIcons());
  }
};

const unbindCurrentPlatformAccount = async () => {
  if (!await requestConfirmation(`确定要清除当前 ${currentPlatformSyncType.value} 账号的历史同步记录吗？已入库的游戏不会被删除。`)) return;
  try {
    await axios.delete(`${API_BASE}/sync/bindings/${currentPlatformSyncType.value}`);
    currentPlatformAccount.value = null;
    if (currentPlatformSyncType.value === 'NINTENDO') {
      nintendoAuthorizationFeedback.value = null;
      nintendoSessionInput.value = '';
      nintendoRedirectUrl.value = '';
    } else if (currentPlatformSyncType.value === 'EPIC') {
      epicAuthorizationFeedback.value = null;
      epicAuthorizationCode.value = '';
      epicAuthorizationInput.value = '';
    } else if (currentPlatformSyncType.value === 'STEAM') {
      steamAuthorizationFeedback.value = null;
      steamIdInput.value = '';
      steamApiKeyInput.value = '';
    } else if (currentPlatformSyncType.value === 'PSN') {
      psnTokenInput.value = '';
    } else if (currentPlatformSyncType.value === 'XBOX') {
      xboxApiKeyInput.value = '';
    }
    showToast('已成功清除账号授权记录', 'info');
    await fetchCurrentPlatformAccount();
    nextTick(() => refreshIcons());
  } catch (e) {
    showToast('清除失败', 'error');
  }
};

const startCurrentPlatformSync = async () => {
  if (isPlatformBindingInProgress.value) return;
  if (!isCurrentPlatformReadyToSync.value && !currentPlatformAccount.value) {
    setPlatformSyncFailure('请先完成账号绑定后再同步。');
    return;
  }
  const pType = currentPlatformSyncType.value;
  if (isPlatformSyncActiveStatus((platformSyncStatesMap.value[pType] || {}).status)) {
    ensureActivePlatformSyncPolling();
    return;
  }
  try {
    await axios.post(`${API_BASE}/sync/run`, {
      platform: pType
    });
    platformSyncStatesMap.value = {
      ...platformSyncStatesMap.value,
      [pType]: { ...createIdlePlatformSyncState(), status: 'running' }
    };
    syncCompletionNotificationArmedMap[pType] = true;
    // 多平台可并行：只保证有一个共享轮询覆盖所有 running 平台
    ensureActivePlatformSyncPolling();
  } catch (e) {
    platformSyncStatesMap.value = {
      ...platformSyncStatesMap.value,
      [pType]: {
        ...(platformSyncStatesMap.value[pType] || createIdlePlatformSyncState()),
        status: 'failed',
        error_msg: apiFailMsg(e, '启动同步失败')
      }
    };
  }
};

const fetchCurrentPlatformSyncStatus = async (includeFinished = false, targetPlatformType = null) => {
  try {
    const pType = targetPlatformType || currentPlatformSyncType.value;
    const res = await axios.get(`${API_BASE}/sync/run/${pType}`);
    const isActive = isPlatformSyncActiveStatus(res.data.status);

    if (isActive) {
      ensureActivePlatformSyncPolling();
    }

    if (includeFinished || isActive) {
      const prevStatus = (platformSyncStatesMap.value[pType] || {}).status;
      platformSyncStatesMap.value = { ...platformSyncStatesMap.value, [pType]: res.data };

      if (res.data.status === 'completed' && prevStatus !== 'completed') {
        await fetchCurrentPlatformAccount(pType);
        if (currentView.value === 'home' || currentView.value === 'detail') {
          await fetchGames();
        }
        await fetchStats();
        if (syncCompletionNotificationArmedMap[pType]) {
          delete syncCompletionNotificationArmedMap[pType];
          showToast(`${pType} 游戏库同步完成！`, 'success');
        }
      } else if (res.data.status === 'failed' && prevStatus !== 'failed') {
        delete syncCompletionNotificationArmedMap[pType];
        const err = (res.data.error_msg || '').toLowerCase();
        if (err.includes('token') || err.includes('授权') || err.includes('expired') || err.includes('unauthorized')) {
          await fetchCurrentPlatformAccount(pType);
        }
      } else if (res.data.status === 'cancelled') {
        delete syncCompletionNotificationArmedMap[pType];
      }
    }
    return res.data;
  } catch (e) {
    console.error('获取同步状态失败:', e);
  }
};

/**
 * 轮询所有正在同步的平台（互不影响）。
 * 切 tab / 关弹窗都不会中断其它平台的进度跟踪。
 */
const ensureActivePlatformSyncPolling = () => {
  if (platformSyncTimer) return;
  platformSyncTimer = setInterval(async () => {
    if (platformSyncPollInFlight) return;
    platformSyncPollInFlight = true;
    try {
      const active = listActiveSyncPlatforms();
      if (!active.length) {
        clearInterval(platformSyncTimer);
        platformSyncTimer = null;
        refreshIcons();
        return;
      }
      await Promise.all(active.map((pType) => fetchCurrentPlatformSyncStatus(true, pType)));
      if (!listActiveSyncPlatforms().length) {
        clearInterval(platformSyncTimer);
        platformSyncTimer = null;
        refreshIcons();
      }
    } finally {
      platformSyncPollInFlight = false;
    }
  }, 1500);
};

// 兼容旧调用名
const pollCurrentPlatformSyncStatus = ensureActivePlatformSyncPolling;
/** @deprecated 使用 syncCompletionNotificationArmedMap；保留别名避免解构报错 */
const syncCompletionNotificationArmed = syncCompletionNotificationArmedMap;

const formatSyncDate = (dtStr) => {
  if (!dtStr) return '从未同步';
  const str = String(dtStr).trim();
  const digits = str.replace(/\D/g, '');
  if (digits.length >= 8) {
    return digits.slice(0, 8);
  }
  const d = new Date(str);
  if (!isNaN(d.getTime())) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}${m}${day}`;
  }
  return '从未同步';
};

const accountNumber = (value) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
};

const accountText = (value, fallback = '未命名账号') => {
  const text = String(value == null ? '' : value).trim();
  return text || fallback;
};

const accountInitial = (value) => {
  const text = accountText(value, '?');
  return text.charAt(0).toUpperCase();
};


  return {
    accountInitial, accountNumber, accountText, applyPlatformAccountEnvelope, authorizeAndOpenExternal, closePlatformSyncModal, confirmation, connectEpicAccount, connectNintendoAccount, connectSteamAccount, createIdlePlatformSyncState, currentPlatformAccount, currentPlatformSessionError, currentPlatformSyncType, ensureActivePlatformSyncPolling, epicAuthorizationCode, epicAuthorizationFeedback, epicAuthorizationInput, epicConnecting, fetchAllPlatformsReadyStatus, fetchCurrentPlatformAccount, fetchCurrentPlatformSyncStatus, formatSyncDate, getPlatformDisplayLabel, isCurrentPlatformReadyToSync, isPlatformBindingInProgress, isPlatformSyncing, loadAuthSurface, nintendoAuthorizationFeedback, nintendoAuthorizationLoading, nintendoAuthorizationUrl, nintendoConnecting, nintendoRedirectUrl, nintendoSessionId, nintendoSessionInput, openAuthViewForPlatform, openCurrentPlatformSyncModal, openEpicAuthorization, openExternalAuthorization, openNintendoAuthorization, openXboxAuthorization, platformAccountsMap, platformReadyMap, platformSyncModalLoading, platformSyncProgressPercent, platformSyncState, platformSyncStatesMap, platformSyncSummary, platformSyncTimer, pollCurrentPlatformSyncStatus, psnConnecting, psnTokenInput, requestConfirmation, resetPlatformSyncState, resolveConfirmation, setPlatformSyncFailure, showPlatformSyncModal, startCurrentPlatformSync, steamApiKeyInput, steamAuthorizationFeedback, steamConnecting, steamIdInput, submitNintendoTokenAndSync, submitPsnTokenAndSync, submitSteamIdAndSync, submitXboxKeyAndSync, syncCompletionNotificationArmed, syncCompletionNotificationArmedMap, unbindCurrentPlatformAccount, xboxApiKeyInput, xboxConnecting
  };
}
