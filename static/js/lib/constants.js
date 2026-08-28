/** 本地缓存键与内置平台映射 fallback */
export const COMMON_OPTIONS_KEY = 'game_vault_common_options';
export const COMMON_OPTIONS_SESSION_KEY = 'game_vault_common_options_loaded';
export const SIDEBAR_STATS_KEY = 'game_vault_sidebar_stats';
export const HARDWARE_TOTAL_KEY = 'game_vault_hardware_total';
export const PLATFORM_COUNTS_KEY = 'game_vault_platform_counts';
export const READY_STATUS_SESSION_KEY = 'game_vault_ready_status_loaded';

export const FALLBACK_FILTER_TAB_PLATFORMS = {
  PSN: ['PlayStation 5', 'PlayStation 4', 'PlayStation', 'PS5', 'PS4', 'PS3', 'PSV', 'PSN', 'PS'],
  Switch: ['Nintendo Switch', 'Nintendo Switch 2', 'NS', 'Switch', 'Nintendo'],
  Steam: ['PC / Steam', 'Steam', 'PC', 'Windows'],
  Xbox: ['Xbox Series X|S', 'Xbox One', 'Xbox 360', 'Xbox'],
  Epic: ['PC / Epic', 'Epic Games', 'Epic']
};
export const FALLBACK_FILTER_TAB_TO_SYNC = {
  PSN: 'PSN', Switch: 'NINTENDO', Steam: 'STEAM', Xbox: 'XBOX', Epic: 'EPIC'
};
export const FALLBACK_FILTER_TAB_ALIASES = {
  psn: 'PSN', playstation: 'PSN', ps: 'PSN',
  switch: 'Switch', 'nintendo switch': 'Switch', ns: 'Switch', nintendo: 'Switch',
  steam: 'Steam', 'pc / steam': 'Steam', 'pc/steam': 'Steam',
  xbox: 'Xbox', 'xbox series x|s': 'Xbox', 'xbox series': 'Xbox', 'xbox one': 'Xbox', 'xbox 360': 'Xbox',
  epic: 'Epic', 'epic games': 'Epic', 'pc / epic': 'Epic', 'pc/epic': 'Epic'
};
