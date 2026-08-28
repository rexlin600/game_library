"""筛选 Tab、同步平台码、藏品 platform 字段的唯一映射。"""

from typing import Optional

from app.common.enums import FilterTabEnum, PlatformEnum, SyncPlatformEnum

# 不进入 PlatformEnum 下拉、但入库/刮削/侧栏计数仍会遇到的历史机型名。
XBOX_ONE_ALIAS = "Xbox One"
XBOX_360_ALIAS = "Xbox 360"
PLAYSTATION_FAMILY_ALIAS = "PlayStation"

# 每个筛选 Tab 对应的藏品 platform 取值（含历史别名，供 SQL IN 与侧栏计数）。
FILTER_TAB_PLATFORMS: dict[str, tuple[str, ...]] = {
    FilterTabEnum.PSN.value: (
        PlatformEnum.PS5.value,
        PlatformEnum.PS4.value,
        PLAYSTATION_FAMILY_ALIAS,
        "PS5",
        "PS4",
        "PS3",
        "PSV",
        FilterTabEnum.PSN.value,
        "PS",
    ),
    FilterTabEnum.SWITCH.value: (
        PlatformEnum.SWITCH.value,
        PlatformEnum.SWITCH2.value,
        "NS",
        FilterTabEnum.SWITCH.value,
        "Nintendo",
    ),
    FilterTabEnum.STEAM.value: (
        PlatformEnum.PC_STEAM.value,
        FilterTabEnum.STEAM.value,
        "PC",
        "Windows",
    ),
    FilterTabEnum.XBOX.value: (
        PlatformEnum.XBOX_SERIES.value,
        XBOX_ONE_ALIAS,
        XBOX_360_ALIAS,
        FilterTabEnum.XBOX.value,
    ),
    FilterTabEnum.EPIC.value: (
        PlatformEnum.PC_EPIC.value,
        "Epic Games",
        FilterTabEnum.EPIC.value,
    ),
}

# 同步 API 平台码 -> 该平台入库/对账使用的藏品 platform（含查询别名）。
SYNC_PLATFORM_PLATFORMS: dict[str, tuple[str, ...]] = {
    SyncPlatformEnum.PSN.value: (PlatformEnum.PS5.value, PlatformEnum.PS4.value),
    SyncPlatformEnum.STEAM.value: (PlatformEnum.PC_STEAM.value,),
    SyncPlatformEnum.EPIC.value: (PlatformEnum.PC_EPIC.value,),
    SyncPlatformEnum.XBOX.value: (
        PlatformEnum.XBOX_SERIES.value,
        XBOX_ONE_ALIAS,
        XBOX_360_ALIAS,
        FilterTabEnum.XBOX.value,
    ),
    SyncPlatformEnum.NINTENDO.value: (PlatformEnum.SWITCH.value, PlatformEnum.SWITCH2.value),
}

# 刮削 Xbox 时使用的平台名（不含 360，避免把老游戏误标成当前机型）。
SCRAPE_XBOX_PLATFORMS: tuple[str, ...] = (
    PlatformEnum.XBOX_SERIES.value,
    XBOX_ONE_ALIAS,
)

FILTER_TAB_TO_SYNC: dict[str, str] = {
    FilterTabEnum.PSN.value: SyncPlatformEnum.PSN.value,
    FilterTabEnum.SWITCH.value: SyncPlatformEnum.NINTENDO.value,
    FilterTabEnum.STEAM.value: SyncPlatformEnum.STEAM.value,
    FilterTabEnum.XBOX.value: SyncPlatformEnum.XBOX.value,
    FilterTabEnum.EPIC.value: SyncPlatformEnum.EPIC.value,
}

FILTER_TAB_QUERY_ALIASES: dict[str, str] = {
    "playstation": FilterTabEnum.PSN.value,
    "ps": FilterTabEnum.PSN.value,
    "nintendo switch": FilterTabEnum.SWITCH.value,
    "nintendo": FilterTabEnum.SWITCH.value,
    "pc/steam": FilterTabEnum.STEAM.value,
    "xbox series": FilterTabEnum.XBOX.value,
    "pc/epic": FilterTabEnum.EPIC.value,
}

for _tab, _names in FILTER_TAB_PLATFORMS.items():
    FILTER_TAB_QUERY_ALIASES.setdefault(_tab.lower(), _tab)
    for _name in _names:
        FILTER_TAB_QUERY_ALIASES.setdefault(_name.lower(), _tab)
for _tab, _sync_code in FILTER_TAB_TO_SYNC.items():
    FILTER_TAB_QUERY_ALIASES.setdefault(_sync_code.lower(), _tab)

DEFAULT_SCRAPE_PLATFORMS: tuple[str, ...] = (
    PlatformEnum.PS5.value,
    PlatformEnum.PC_STEAM.value,
)


def resolve_filter_tab(platform_str: str) -> Optional[str]:
    raw = (platform_str or "").strip()
    if not raw:
        return None
    if raw in FILTER_TAB_PLATFORMS:
        return raw
    return FILTER_TAB_QUERY_ALIASES.get(raw.lower())


def collection_platforms_for_filter(platform_str: str) -> tuple[str, ...]:
    tab = resolve_filter_tab(platform_str)
    if not tab:
        return ()
    return FILTER_TAB_PLATFORMS[tab]


def tab_counts_from_platform_rows(rows) -> dict[str, int]:
    """把 (game_id, platform) 行聚合成侧栏 Tab 计数，同一游戏在同一 Tab 只计一次。"""
    tab_games: dict[str, set] = {}
    for game_id, platform in rows:
        tab = resolve_filter_tab(platform or "")
        if not tab or game_id is None:
            continue
        tab_games.setdefault(tab, set()).add(game_id)
    return {tab: len(ids) for tab, ids in tab_games.items()}


def collection_platforms_for_sync(sync_code: str) -> tuple[str, ...]:
    key = (sync_code or "").strip().upper()
    return SYNC_PLATFORM_PLATFORMS.get(key, ())


def resolve_sync_platform(label: str) -> Optional[str]:
    raw = (label or "").strip()
    if not raw:
        return None
    upper = raw.upper()
    if upper in SYNC_PLATFORM_PLATFORMS:
        return upper
    tab = resolve_filter_tab(raw)
    if tab:
        return FILTER_TAB_TO_SYNC[tab]
    for tab, names in FILTER_TAB_PLATFORMS.items():
        if raw in names:
            return FILTER_TAB_TO_SYNC[tab]
    return None


def normalize_external_platform_name(name: str) -> Optional[str]:
    """把 IGDB / RAWG 等外部平台名规范成藏品 PlatformEnum 取值。"""
    pnl = (name or "").lower()
    if not pnl:
        return None
    if "playstation 5" in pnl:
        return PlatformEnum.PS5.value
    if "playstation 4" in pnl:
        return PlatformEnum.PS4.value
    if "nintendo switch 2" in pnl:
        return PlatformEnum.SWITCH2.value
    if "nintendo switch" in pnl:
        return PlatformEnum.SWITCH.value
    if "xbox series" in pnl:
        return PlatformEnum.XBOX_SERIES.value
    if "epic" in pnl:
        return PlatformEnum.PC_EPIC.value
    if "pc" in pnl or "windows" in pnl or "steam" in pnl:
        return PlatformEnum.PC_STEAM.value
    return None
