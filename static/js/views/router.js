/**
 * Router module
 */
import { buildGamesNavQuery } from '../lib/cache.js';

export function createRouter(state) {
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
    applyGameCalibration,
    applyHardwareCalibration,
    applyPlatformAccountEnvelope,
    authPlatformTab,
    authorizeAndOpenExternal,
    axios,
    backToHardwareHome,
    backToHome,
    cachedStats,
    calibrationKeyword,
    calibrationLoading,
    calibrationResults,
    calibrationSaving,
    calibrationSearched,
    calibrationSource,
    cancelEditGameTitle,
    cancelInlineCollectionEdit,
    cancelInlineHardwareAssetEdit,
    cancelInlineHardwareProfileEdit,
    catalogDefault,
    catalogDefaults,
    catalogList,
    clearSearch,
    closeAllDrawers,
    closePlatformSyncModal,
    collectionPlatformOptions,
    collectionPlatformsForFilter,
    collectionRegionOptions,
    commonCatalog,
    computed,
    confirmDeleteScreenshot,
    confirmation,
    connectEpicAccount,
    connectNintendoAccount,
    connectSteamAccount,
    copiedText,
    copyText,
    createIdlePlatformSyncState,
    currentAvailableMediaTypes,
    currentAvailablePurchaseChannels,
    currentDetailScreenshotIndex,
    currentGamesQueryKey,
    currentHardwareQueryKey,
    currentHardwareStatusLabel,
    currentPage,
    currentPlatformAccount,
    currentPlatformSessionError,
    currentPlatformSyncType,
    currentSortLabel,
    currentView,
    customHwChannel,
    customPurchaseChannel,
    debounceSearch,
    defaultFilterTab,
    deleteCollection,
    deleteHardware,
    deleteInlineHardwareAsset,
    detailScreenshotLoading,
    detailScreenshotPending,
    editingGameTitle,
    epicAuthorizationCode,
    epicAuthorizationFeedback,
    epicAuthorizationInput,
    epicConnecting,
    extractCnyPrice,
    fetchAllPlatformsReadyStatus,
    fetchCurrentPlatformAccount,
    fetchCurrentPlatformSyncStatus,
    fetchGameCounts,
    fetchGames,
    fetchHardware,
    fetchHardwareCounts,
    fetchSeq,
    fetchSidebarCounts,
    fetchStats,
    formData,
    formatCoverSource,
    formatSyncDate,
    gameDetailNeedsMediaRefresh,
    gameListScrollTop,
    gameTitleDraft,
    games,
    getCardRatingBadgeClass,
    getChannelsForPlatform,
    getCollectionBusinessFields,
    getDisplayCollection,
    getGamePlatformStyle,
    getGameScreenshots,
    getHardwareStatusBadgeClass,
    getHardwareStatusDotClass,
    getHardwareStatusLabel,
    getHardwareTotalValue,
    getHeroBanner,
    getInitialRouteState,
    getMediaTypeIcon,
    getMediaTypesForPlatform,
    getPlatformAvatarBgClass,
    getPlatformBadgeClass,
    getPlatformBadgeLabel,
    getPlatformCount,
    getPlatformDisplayLabel,
    getPlatformIcon,
    getPlayStatusColor,
    getPlayStatusLabel,
    getRatingBadgeClass,
    getRegionFlag,
    getScrapeSourceBadgeClass,
    getScrapeSourceLabel,
    handleContainerScroll,
    handleHardwareContainerScroll,
    handleScrapeKeydown,
    handleSearchKeydown,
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
    hasMore,
    hasMoreHardware,
    initFormData,
    initHardwareFormData,
    initialRouteState,
    inlineCollectionForm,
    inlineCustomHwChannel,
    inlineEditingCollectionId,
    inlineEditingHardwareAssetId,
    inlineEditingHardwareProfile,
    inlineHardwareAssetForm,
    inlineHardwareProfileForm,
    inlineSelectedHwChannel,
    instantSearch,
    isCurrentPlatformReadyToSync,
    isDetailScreenshotLoading,
    isGamePassCollection,
    isPlatformBindingInProgress,
    isPsPlusCollection,
    lastGamesQueryKey,
    lastHardwareQueryKey,
    loadAuthSurface,
    loadCommonOptions,
    loadMoreGames,
    loadMoreHardware,
    loading,
    loadingMore,
    markDetailScreenshotLoaded,
    mediaFilterOptions,
    nextTick,
    nintendoAuthorizationFeedback,
    nintendoAuthorizationLoading,
    nintendoAuthorizationUrl,
    nintendoConnecting,
    nintendoRedirectUrl,
    nintendoSessionId,
    nintendoSessionInput,
    observer,
    onInlineCollectionPlatformChange,
    onMediaTypeChange,
    onMounted,
    onPlatformChange,
    onPurchaseChannelSelectChange,
    onSelectAuthPlatform,
    onSelectHardwareCategory,
    onSelectPlatform,
    onSortDropdownChange,
    onceInflight,
    openAddDrawer,
    openAddHardwareDrawer,
    openAuthViewForPlatform,
    openCurrentPlatformSyncModal,
    openEpicAuthorization,
    openExternalAuthorization,
    openGameCalibrationDrawer,
    openGameDetail,
    openHardwareCalibrationDrawer,
    openHardwareDetail,
    openNintendoAuthorization,
    openPreviewImage,
    openXboxAuthorization,
    otherPlatformCollectionEntries,
    pageSize,
    platformAccountsMap,
    platformDistributionTotal,
    platformNavCounts,
    platformNavTotal,
    platformReadyMap,
    platformSyncModalLoading,
    platformSyncProgressPercent,
    platformSyncState,
    platformSyncStatesMap,
    platformSyncSummary,
    platformSyncTimer,
    platformTabs,
    pollCurrentPlatformSyncStatus,
    prepareInlineSelect,
    previewImageUrl,
    psnConnecting,
    psnTokenInput,
    readJsonCache,
    ref,
    refreshActiveGameDetail,
    refreshAll,
    refreshCurrentView,
    refreshIcons,
    removeToast,
    requestConfirmation,
    resetPlatformSyncState,
    resolveConfirmation,
    resolveFilterTab,
    resolveSyncPlatformCode,
    saveGameTitle,
    saveInlineCollection,
    saveInlineHardwareAsset,
    saveInlineHardwareProfile,
    savingGameTitle,
    savingInlineCollection,
    savingInlineHardwareAsset,
    savingInlineHardwareProfile,
    scheduleDetailMediaRefresh,
    scrapeKeyword,
    scrapeLoading,
    scrapeResults,
    scrapeSearched,
    scrapeSource,
    scrapeSourceOptions,
    scrollContainer,
    scrollSentinel,
    searchCalibrationGames,
    searchHardwareCalibration,
    searchHardwareScrape,
    searchQuery,
    searchScrape,
    searchTimer,
    selectHardwareScrapeItem,
    selectHardwareStatus,
    selectMediaFilter,
    selectScrapeItem,
    selectSort,
    selectedCalibrationItem,
    selectedDetailScreenshot,
    selectedHardwareCalibrationItem,
    selectedHardwareCategory,
    selectedHardwareStatus,
    selectedHwChannel,
    selectedMedia,
    selectedPlatform,
    selectedPurchaseChannel,
    selectedScrapeItem,
    selectedSort,
    selectedSubTab,
    setPlatformSyncFailure,
    setupHardwareIntersectionObserver,
    setupIntersectionObserver,
    showAddDrawer,
    showAddHardwareDrawer,
    showAllScrapeResults,
    showGameCalibrationDrawer,
    showGuideScrapeDrawer,
    showHardwareCalibrationDrawer,
    showHardwareStatusDropdown,
    showNextDetailScreenshot,
    showPlatformSyncModal,
    showPreviousDetailScreenshot,
    showSortDropdown,
    showToast,
    sidebarGamesTotal,
    sortOptions,
    startCurrentPlatformSync,
    startEditGameTitle,
    startInlineCollectionEdit,
    startInlineHardwareAssetEdit,
    startInlineHardwareProfileEdit,
    stats,
    statsDefaults,
    steamApiKeyInput,
    steamAuthorizationFeedback,
    steamConnecting,
    steamIdInput,
    submitCreateGame,
    submitCreateHardware,
    submitNintendoTokenAndSync,
    submitPsnTokenAndSync,
    submitSteamIdAndSync,
    submitXboxKeyAndSync,
    submitting,
    switchDetailScreenshot,
    syncCompletionNotificationArmed,
    toastTimer,
    toasts,
    toggleHardwareStatusDropdown,
    toggleSortDropdown,
    totalGames,
    totalHardware,
    totalHardwarePages,
    totalPages,
    unbindCurrentPlatformAccount,
    validateAndCorrectChannel,
    watch,
    writeJsonCache,
    xboxApiKeyInput,
    xboxConnecting
  } = state;

const loadPageData = async (view, { force = false } = {}) => {
  if (view === 'home') {
    const tasks = [];
    if (force || !games.value.length || lastGamesQueryKey !== currentGamesQueryKey()) {
      tasks.push(fetchGames());
    }
    if (!sessionStorage.getItem(READY_STATUS_SESSION_KEY)) {
      tasks.push(fetchAllPlatformsReadyStatus());
    }
    if (tasks.length) await Promise.all(tasks);
    return;
  }
  if (view === 'hardware_home') {
    if (force || !hardwareList.value.length || lastHardwareQueryKey !== currentHardwareQueryKey()) {
      await fetchHardware();
    }
    return;
  }
  if (view === 'stats_view') {
    await fetchStats();
    return;
  }
  if (view === 'auth_view') {
    await loadAuthSurface(force);
  }
};

// 更新浏览器 Hash 及本地持久化，确保刷新或前进后退（包括 macOS 触控板手势返回）保持历史记录
const syncRouteHash = (isPush = false) => {
  let hash = '#/games';
  if (currentView.value === 'detail' && activeGame.value) {
    const queryStr = buildGamesNavQuery({
      platform: selectedPlatform.value || '',
      media: selectedMedia.value || '',
      sub: selectedSubTab.value || '',
    });
    hash = queryStr ? `#/game/${activeGame.value.id}?${queryStr}` : `#/game/${activeGame.value.id}`;
  } else if (currentView.value === 'hardware_detail' && activeHardware.value) {
    hash = `#/hardware/${activeHardware.value.id}`;
  } else if (currentView.value === 'hardware_home') {
    const params = new URLSearchParams();
    if (selectedHardwareCategory.value && selectedHardwareCategory.value !== hardwareCategoryAll()) {
      params.set('category', selectedHardwareCategory.value);
    }
    if (selectedHardwareStatus.value) params.set('status', selectedHardwareStatus.value);
    const queryStr = params.toString();
    hash = queryStr ? `#/hardware?${queryStr}` : '#/hardware';
  } else if (currentView.value === 'stats_view') {
    hash = '#/stats';
  } else if (currentView.value === 'auth_view') {
    const params = new URLSearchParams();
    if (authPlatformTab.value) params.set('platform', authPlatformTab.value);
    const queryStr = params.toString();
    hash = queryStr ? `#/auth?${queryStr}` : '#/auth';
  } else {
    // home (games list)
    const queryStr = buildGamesNavQuery({
      platform: selectedPlatform.value || '',
      media: selectedMedia.value || '',
      sub: selectedSubTab.value || '',
    });
    hash = queryStr ? `#/games?${queryStr}` : '#/games';
  }

  if (window.location.hash !== hash) {
    const stateObj = { inApp: true, hash, view: currentView.value };
    if (isPush) {
      history.pushState(stateObj, '', hash);
    } else {
      history.replaceState(stateObj, '', hash);
    }
  }
  try {
    localStorage.setItem('game_vault_last_hash', hash);
  } catch (e) {}
};

let isHandlingRoute = false;
const handleHashRoute = async () => {
  if (isHandlingRoute) return;
  isHandlingRoute = true;
  try {
    closeAllDrawers();
    let hash = window.location.hash || '';
    if (!hash) {
      try {
        hash = localStorage.getItem('game_vault_last_hash') || '';
      } catch (e) {}
    }

    if (hash.startsWith('#/stats') || hash === '#stats') {
      currentView.value = 'stats_view';
      await loadPageData('stats_view');
    } else if (hash.startsWith('#/auth') || hash === '#auth') {
      currentView.value = 'auth_view';
      const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
      const urlParams = new URLSearchParams(queryPart);
      if (urlParams.get('platform')) authPlatformTab.value = urlParams.get('platform');
      await loadPageData('auth_view');
    } else if (hash.startsWith('#/game/') || hash.startsWith('#game-')) {
      const gameIdStr = hash.replace('#/game/', '').replace('#game-', '').split('?')[0];
      const gameId = parseInt(gameIdStr, 10);
      if (gameId) {
        const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
        const urlParams = new URLSearchParams(queryPart);
        selectedPlatform.value = urlParams.get('platform') || '';
        selectedMedia.value = urlParams.get('media') || '';
        selectedSubTab.value = urlParams.get('sub') || '';
        currentView.value = 'detail';
        const found = games.value.find(g => g.id === gameId);
        if (found) {
          activeGame.value = found;
        }
        try {
          await refreshActiveGameDetail(gameId);
        } catch (e) {
          if (!found) {
            currentView.value = 'home';
            syncRouteHash(false);
            await loadPageData('home');
          }
        }
        refreshIcons();
        return;
      }
    } else if (hash.startsWith('#/hardware/') || hash.startsWith('#hardware-')) {
      const hwIdStr = hash.replace('#/hardware/', '').replace('#hardware-', '').split('?')[0];
      const hwId = parseInt(hwIdStr, 10);
      if (hwId) {
        currentView.value = 'hardware_detail';
        const found = hardwareList.value.find(h => h.id === hwId);
        if (found) {
          activeHardware.value = found;
        } else {
          try {
            const res = await axios.get(`${API_BASE}/hardware/${hwId}`);
            activeHardware.value = res.data;
          } catch (e) {
            currentView.value = 'hardware_home';
            syncRouteHash(false);
            await loadPageData('hardware_home');
          }
        }
        refreshIcons();
        return;
      }
    } else if (hash.startsWith('#/hardware') || hash.startsWith('#hardware')) {
      currentView.value = 'hardware_home';
      activeHardware.value = null;
      inlineEditingHardwareProfile.value = false;
      inlineEditingHardwareAssetId.value = null;
      selectedPlatform.value = '';
      selectedMedia.value = '';
      selectedSubTab.value = '';
      const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
      const urlParams = new URLSearchParams(queryPart);
      const rawCat = urlParams.get('category');
      selectedHardwareCategory.value = (rawCat && rawCat.trim()) || hardwareCategoryAll();
      selectedHardwareStatus.value = urlParams.get('status') || '';
      await loadPageData('hardware_home');
      refreshIcons();
      return;
    } else {
      const wasDetail = currentView.value === 'detail';
      currentView.value = 'home';
      activeGame.value = null;
      editingGameTitle.value = false;
      gameTitleDraft.value = '';
      const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
      const urlParams = new URLSearchParams(queryPart);
      const p = urlParams.get('platform') || '';
      const m = urlParams.get('media') || '';
      selectedPlatform.value = p;
      selectedMedia.value = m;
      selectedSubTab.value = urlParams.get('sub') || '';
      selectedHardwareCategory.value = '';
      selectedHardwareStatus.value = '';
      await loadPageData('home');
      if (wasDetail) {
        nextTick(() => {
          if (scrollContainer.value) {
            scrollContainer.value.scrollTop = gameListScrollTop.value;
          }
          refreshIcons();
        });
      }
    }
    refreshIcons();
  } finally {
    isHandlingRoute = false;
  }
};

onMounted(async () => {
  await Promise.all([loadCommonOptions(), fetchSidebarCounts(), handleHashRoute()]);

  if (window.location.hash.includes('steam_auth_success')) {
    openCurrentPlatformSyncModal('Steam');
    showToast('Steam 官方授权完成，可立即同步游戏库', 'success');
  } else if (window.location.hash.includes('steam_auth_error')) {
    openCurrentPlatformSyncModal('Steam');
    setPlatformSyncFailure('Steam 官方授权验证失败，请重新授权。');
    showToast('Steam 官方授权验证失败，请重新授权', 'error');
  }

  // 初始化当前 history state，为 macOS 触控板手势返回建立基准记录
  if (!history.state || !history.state.inApp) {
    history.replaceState({ inApp: true, hash: window.location.hash || '#/games', view: currentView.value }, '', window.location.hash || '#/games');
  }
  refreshIcons();
  setupIntersectionObserver();
  
  let routeTimer = null;
  const debouncedHandleRoute = () => {
    clearTimeout(routeTimer);
    routeTimer = setTimeout(() => {
      handleHashRoute();
    }, 10);
  };
  window.addEventListener('hashchange', debouncedHandleRoute);
  window.addEventListener('popstate', debouncedHandleRoute);

  window.addEventListener('message', async (e) => {
    if (e.data && e.data.type === 'STEAM_AUTH_SUCCESS') {
      if (e.data.steam_id) steamIdInput.value = e.data.steam_id;
      await fetchCurrentPlatformAccount('STEAM');
      if (!platformReadyMap.value.STEAM) {
        showToast('已取得 SteamID，请填写 Web API Key 后绑定', 'info');
      } else {
        showToast('Steam 官方授权完成！已自动连接账号', 'success');
      }
      nextTick(() => refreshIcons());
    }
  });

  window.addEventListener('click', (e) => {
    if (!e.target.closest('.sort-dropdown-container')) {
      showSortDropdown.value = false;
    }
    if (!e.target.closest('.hw-status-dropdown-container')) {
      showHardwareStatusDropdown.value = false;
    }
  });

  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (previewImageUrl.value) {
        previewImageUrl.value = null;
      } else if (showAddDrawer.value || showAddHardwareDrawer.value || showGameCalibrationDrawer.value || showHardwareCalibrationDrawer.value || showGuideScrapeDrawer.value) {
        closeAllDrawers();
      } else if (showPlatformSyncModal.value) {
        closePlatformSyncModal();
      } else if (currentView.value === 'detail') {
        if (editingGameTitle.value) {
          cancelEditGameTitle();
        } else {
          backToHome();
        }
      } else if (currentView.value === 'hardware_detail') {
        backToHardwareHome();
      }
    }
  });
});


  return {
    handleHashRoute, isHandlingRoute, loadPageData, syncRouteHash
  };
}
