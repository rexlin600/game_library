"""SPA 下拉框 / 筛选 Tab 使用的公共枚举目录。全部取值来自 enums / consts / platforms。"""

from app.common.consts import (
    CURRENCY_EXCHANGE_RATES,
    DEFAULT_CURRENCY,
    DEFAULT_ENTRY_TYPE,
    DEFAULT_FILTER_TAB,
    DEFAULT_HARDWARE_CATEGORY,
    DEFAULT_HARDWARE_CONDITION,
    DEFAULT_HARDWARE_PURCHASE_CHANNEL,
    DEFAULT_HARDWARE_STATUS,
    DEFAULT_MEDIA_TYPE,
    DEFAULT_PLATFORM,
    DEFAULT_PURCHASE_CHANNEL,
    DEFAULT_REGION,
    DEFAULT_SORT,
    DEFAULT_SCRAPE_SOURCE,
    DEFAULT_SOURCE,
    DEFAULT_STATUS,
    HARDWARE_CATEGORY_ALL,
    REGION_FLAGS,
)
from app.common.enums import (
    CurrencyEnum,
    FilterTabEnum,
    HardwareCategoryEnum,
    HardwareConditionEnum,
    HardwareStatusEnum,
    MediaTypeEnum,
    PlatformEnum,
    PlayStatusEnum,
    PurchaseChannelEnum,
    RegionEnum,
    SortByEnum,
    SourceEnum,
    SyncPlatformEnum,
)
from app.common.platforms import FILTER_TAB_PLATFORMS, FILTER_TAB_QUERY_ALIASES, FILTER_TAB_TO_SYNC

# 目录内容变更时递增，前端用它判断 localStorage 是否过期。
OPTIONS_REVISION = "20260828-4"

_DISC_MEDIA = [
    {"value": MediaTypeEnum.PHYSICAL_DISC.value, "label": "💿 实体光盘"},
    {"value": MediaTypeEnum.DIGITAL.value, "label": "☁️ 数字版"},
    {"value": MediaTypeEnum.COLLECTORS_EDITION.value, "label": "✨ 典藏限定"},
]
_CARTRIDGE_MEDIA = [
    {"value": MediaTypeEnum.PHYSICAL_CARTRIDGE.value, "label": "🕹️ 实体卡带"},
    {"value": MediaTypeEnum.DIGITAL.value, "label": "☁️ 数字版"},
    {"value": MediaTypeEnum.COLLECTORS_EDITION.value, "label": "✨ 典藏限定"},
]
_DIGITAL_MEDIA = [
    {"value": MediaTypeEnum.DIGITAL.value, "label": "☁️ 数字版"},
]
_ALL_MEDIA = [
    {"value": MediaTypeEnum.PHYSICAL_DISC.value, "label": "💿 实体光盘"},
    {"value": MediaTypeEnum.PHYSICAL_CARTRIDGE.value, "label": "🕹️ 实体卡带"},
    {"value": MediaTypeEnum.DIGITAL.value, "label": "☁️ 数字版"},
    {"value": MediaTypeEnum.COLLECTORS_EDITION.value, "label": "✨ 典藏限定"},
]

_RETAIL_CHANNELS = {
    "group": "主流电商零售平台",
    "options": [
        {"value": PurchaseChannelEnum.PDD.value, "label": "🛒 拼多多 (百亿补贴)"},
        {"value": PurchaseChannelEnum.JD.value, "label": "🛒 京东 (自营 / 旗舰店)"},
        {"value": PurchaseChannelEnum.TB.value, "label": "🛒 淘宝 / 天猫"},
        {"value": PurchaseChannelEnum.XIANYU.value, "label": "🛒 闲鱼 (二手转让)"},
        {"value": PurchaseChannelEnum.DOUYIN.value, "label": "🛒 抖音电商"},
    ],
}
_OVERSEAS_CHANNELS = {
    "group": "海外代购与线下电玩店",
    "options": [
        {"value": PurchaseChannelEnum.HAITAO.value, "label": "✈️ 海外海淘 (日亚 / 美亚 / Play-Asia)"},
        {"value": PurchaseChannelEnum.OFFLINE_STORE.value, "label": "🏪 线下电玩实体店"},
        {"value": PurchaseChannelEnum.OTHER.value, "label": "➕ 其他渠道"},
    ],
}

_MEDIA_FILTERS_BY_FAMILY = {
    "disc": [
        {"label": "实体光盘", "value": MediaTypeEnum.PHYSICAL_DISC.value},
        {"label": "数字版", "value": MediaTypeEnum.DIGITAL.value},
        {"label": "典藏限定", "value": MediaTypeEnum.COLLECTORS_EDITION.value},
    ],
    "cartridge": [
        {"label": "实体卡带", "value": MediaTypeEnum.PHYSICAL_CARTRIDGE.value},
        {"label": "数字版", "value": MediaTypeEnum.DIGITAL.value},
        {"label": "典藏限定", "value": MediaTypeEnum.COLLECTORS_EDITION.value},
    ],
    "digital": [
        {"label": "数字版", "value": MediaTypeEnum.DIGITAL.value},
    ],
}

_FILTER_TAB_MEDIA_FAMILY = {
    FilterTabEnum.PSN.value: "disc",
    FilterTabEnum.XBOX.value: "disc",
    FilterTabEnum.SWITCH.value: "cartridge",
    FilterTabEnum.STEAM.value: "digital",
    FilterTabEnum.EPIC.value: "digital",
}


def _channel_groups(*official_options: dict) -> list[dict]:
    groups = []
    if official_options:
        groups.append({"group": "官方数字商店与平台", "options": list(official_options)})
    groups.extend([_RETAIL_CHANNELS, _OVERSEAS_CHANNELS])
    return groups


def build_common_options() -> dict:
    ps_channels = _channel_groups(
        {"value": PurchaseChannelEnum.PS_STORE.value, "label": "🎮 PlayStation Store (PSN 官方商店)"},
        {"value": PurchaseChannelEnum.PS_PLUS.value, "label": "🎮 PlayStation Plus (PS+ 会员库 / 会免)"},
    )
    ns_channels = _channel_groups(
        {"value": PurchaseChannelEnum.ESHOP.value, "label": "🔴 Nintendo eShop (任天堂官方商店)"},
    )
    xbox_channels = _channel_groups(
        {"value": PurchaseChannelEnum.XBOX_STORE.value, "label": "🟢 Xbox Store (微软官方商店)"},
        {"value": PurchaseChannelEnum.XBOX_GAME_PASS.value, "label": "🟢 Xbox Game Pass (XGP / XGPU 订阅库)"},
    )
    pc_channels = _channel_groups(
        {"value": PurchaseChannelEnum.STEAM.value, "label": "🖥️ Steam (PC 官方商店)"},
        {"value": PurchaseChannelEnum.HEYBOX.value, "label": "🖥️ 小黑盒 (Heybox)"},
        {"value": PurchaseChannelEnum.SONKWO.value, "label": "🖥️ 杉果游戏 (Sonkwo)"},
        {"value": PurchaseChannelEnum.EPIC.value, "label": "🖥️ Epic Games Store"},
        {"value": PurchaseChannelEnum.GOG.value, "label": "🖥️ GOG.com (CDPR 官方无加密)"},
        {"value": PurchaseChannelEnum.UBISOFT.value, "label": "🖥️ Ubisoft Connect (育碧官方)"},
        {"value": PurchaseChannelEnum.EA_APP.value, "label": "🖥️ EA App (EA 官方)"},
    )

    media_all = [{"label": "全部介质", "value": ""}]
    media_filters_by_tab = {
        tab: media_all + _MEDIA_FILTERS_BY_FAMILY[family]
        for tab, family in _FILTER_TAB_MEDIA_FAMILY.items()
    }
    media_filters_by_tab["all"] = media_all + [
        {"label": "实体光盘", "value": MediaTypeEnum.PHYSICAL_DISC.value},
        {"label": "实体卡带", "value": MediaTypeEnum.PHYSICAL_CARTRIDGE.value},
        {"label": "数字版", "value": MediaTypeEnum.DIGITAL.value},
        {"label": "典藏限定", "value": MediaTypeEnum.COLLECTORS_EDITION.value},
    ]

    return {
        "revision": OPTIONS_REVISION,
        "defaults": {
            "platform": DEFAULT_PLATFORM,
            "media_type": DEFAULT_MEDIA_TYPE,
            "region": DEFAULT_REGION,
            "status": DEFAULT_STATUS,
            "currency": DEFAULT_CURRENCY,
            "purchase_channel": DEFAULT_PURCHASE_CHANNEL,
            "hardware_category": DEFAULT_HARDWARE_CATEGORY,
            "hardware_status": DEFAULT_HARDWARE_STATUS,
            "hardware_condition": DEFAULT_HARDWARE_CONDITION,
            "hardware_purchase_channel": DEFAULT_HARDWARE_PURCHASE_CHANNEL,
            "source": DEFAULT_SOURCE,
            "entry_type": DEFAULT_ENTRY_TYPE,
            "filter_tab": DEFAULT_FILTER_TAB,
            "sort_by": DEFAULT_SORT,
            "hardware_category_all": HARDWARE_CATEGORY_ALL,
            "scrape_source": DEFAULT_SCRAPE_SOURCE,
        },
        "exchange_rates": dict(CURRENCY_EXCHANGE_RATES),
        "filter_tabs": [{"label": tab.value, "value": tab.value} for tab in FilterTabEnum],
        "filter_tab_platforms": {key: list(names) for key, names in FILTER_TAB_PLATFORMS.items()},
        "filter_tab_to_sync": dict(FILTER_TAB_TO_SYNC),
        "filter_tab_query_aliases": dict(FILTER_TAB_QUERY_ALIASES),
        "sync_platforms": [item.value for item in SyncPlatformEnum],
        "platforms": [
            {"value": PlatformEnum.PS5.value, "label": "🎮 PlayStation 5"},
            {"value": PlatformEnum.PS4.value, "label": "🎮 PlayStation 4"},
            {"value": PlatformEnum.SWITCH.value, "label": "🔴 Nintendo Switch"},
            {"value": PlatformEnum.SWITCH2.value, "label": "🔴 Nintendo Switch 2"},
            {"value": PlatformEnum.XBOX_SERIES.value, "label": "🟢 Xbox Series X|S"},
            {"value": PlatformEnum.PC_STEAM.value, "label": "🖥️ PC / Steam"},
            {"value": PlatformEnum.PC_EPIC.value, "label": "🖥️ PC / Epic"},
        ],
        "regions": [
            {"value": RegionEnum.HK.value, "label": f"{REGION_FLAGS[RegionEnum.HK.value]} 港区"},
            {"value": RegionEnum.JP.value, "label": f"{REGION_FLAGS[RegionEnum.JP.value]} 日区"},
            {"value": RegionEnum.CN.value, "label": f"{REGION_FLAGS[RegionEnum.CN.value]} 国行"},
            {"value": RegionEnum.TW.value, "label": f"{REGION_FLAGS[RegionEnum.TW.value]} 台区"},
            {"value": RegionEnum.US.value, "label": f"{REGION_FLAGS[RegionEnum.US.value]} 美区"},
            {"value": RegionEnum.EU.value, "label": f"{REGION_FLAGS[RegionEnum.EU.value]} 欧区"},
            {"value": RegionEnum.KR.value, "label": f"{REGION_FLAGS[RegionEnum.KR.value]} 韩区"},
            {"value": RegionEnum.GLOBAL.value, "label": f"{REGION_FLAGS[RegionEnum.GLOBAL.value]} 全区"},
        ],
        "region_flags": dict(REGION_FLAGS),
        "play_statuses": [
            {"value": PlayStatusEnum.UNPLAYED.value, "label": "未开始"},
            {"value": PlayStatusEnum.PLAYING.value, "label": "游玩中"},
            {"value": PlayStatusEnum.COMPLETED.value, "label": "已通关"},
            {"value": PlayStatusEnum.PLATINUM.value, "label": "已白金 / 全成就"},
            {"value": PlayStatusEnum.ABANDONED.value, "label": "已弃坑"},
            {"value": PlayStatusEnum.SOLD.value, "label": "已出售"},
        ],
        "currencies": [
            {"value": CurrencyEnum.CNY.value, "label": "🇨🇳 CNY（人民币）"},
            {"value": CurrencyEnum.HKD.value, "label": "🇭🇰 HKD（港币）"},
            {"value": CurrencyEnum.JPY.value, "label": "🇯🇵 JPY（日元）"},
            {"value": CurrencyEnum.USD.value, "label": "🇺🇸 USD（美元）"},
        ],
        "media_types": {
            "disc_family": _DISC_MEDIA,
            "cartridge_family": _CARTRIDGE_MEDIA,
            "digital_only": _DIGITAL_MEDIA,
            "all": _ALL_MEDIA,
        },
        "media_filters_by_tab": media_filters_by_tab,
        "purchase_channels": {
            "playstation": ps_channels,
            "nintendo": ns_channels,
            "xbox": xbox_channels,
            "pc": pc_channels,
        },
        "sort_options": [
            {"label": "游玩时间", "value": SortByEnum.PLAY_HOURS_DESC.value},
            {"label": "最新入库", "value": SortByEnum.CREATED_AT_DESC.value},
            {"label": "发售时间", "value": SortByEnum.RELEASE_DATE_DESC.value},
            {"label": "参考价格", "value": SortByEnum.PRICE_DESC.value},
            {"label": "名称 (A-Z)", "value": SortByEnum.TITLE_ASC.value},
            {"label": "名称 (Z-A)", "value": SortByEnum.TITLE_DESC.value},
        ],
        "scrape_sources": [
            {"label": "智能聚合", "value": SourceEnum.ALL.value},
            {"label": "IGDB", "value": SourceEnum.IGDB.value},
            {"label": "RAWG", "value": SourceEnum.RAWG.value},
            {"label": "索尼 PlayStation", "value": SourceEnum.PLAYSTATION.value},
            {"label": "任天堂 Nintendo", "value": SourceEnum.NINTENDO.value},
            {"label": "微软 Xbox", "value": SourceEnum.XBOX.value},
            {"label": "Steam", "value": SourceEnum.STEAM.value},
        ],
        "hardware_categories": [
            {"value": HardwareCategoryEnum.CONSOLE.value, "label": "游戏主机 (PS / Switch / Xbox 等)"},
            {"value": HardwareCategoryEnum.PERIPHERALS.value, "label": "游戏外设 (手柄 / 键鼠 / 摇杆 等)"},
            {"value": HardwareCategoryEnum.PC_HANDHELD.value, "label": "PC / 掌机 (Steam Deck / 掌机 / PC)"},
            {"value": HardwareCategoryEnum.OTHER.value, "label": "其他配件 (VR / 耳机 / 拓展坞 等)"},
        ],
        "hardware_statuses": [
            {"value": HardwareStatusEnum.ACTIVE.value, "label": "主力服役中", "dot": "bg-emerald-500"},
            {"value": HardwareStatusEnum.IDLE.value, "label": "闲置备用", "dot": "bg-amber-500"},
            {"value": HardwareStatusEnum.COLLECTED.value, "label": "收藏封箱", "dot": "bg-blue-500"},
            {"value": HardwareStatusEnum.REPAIRING.value, "label": "故障保修", "dot": "bg-rose-500"},
            {"value": HardwareStatusEnum.SOLD.value, "label": "已转手回血", "dot": "bg-slate-400"},
        ],
        "hardware_conditions": [
            {"value": HardwareConditionEnum.BRAND_NEW.value, "label": "全新未拆 (Sealed)"},
            {"value": HardwareConditionEnum.LIKE_NEW.value, "label": "99新 / 仅拆封"},
            {"value": HardwareConditionEnum.VERY_GOOD.value, "label": "95新 / 微瑕"},
            {"value": HardwareConditionEnum.GOOD.value, "label": "9成新 / 正常使用"},
            {"value": HardwareConditionEnum.BATTLE_TESTED.value, "label": "战损 / 功能完好"},
        ],
        "hardware_purchase_channels": [
            {
                "group": "品牌官方旗舰店 / 官网",
                "options": [
                    {"value": PurchaseChannelEnum.SONY_OFFICIAL.value, "label": "索尼 PlayStation 官方店"},
                    {"value": PurchaseChannelEnum.NINTENDO_OFFICIAL.value, "label": "任天堂官方旗舰店 / 授权店"},
                    {"value": PurchaseChannelEnum.MICROSOFT_OFFICIAL.value, "label": "微软 Microsoft 官方商城"},
                    {"value": PurchaseChannelEnum.ROG_OFFICIAL.value, "label": "ROG 玩家国度官方旗舰店"},
                    {"value": PurchaseChannelEnum.STEAM_HARDWARE.value, "label": "Steam 硬件官方直邮"},
                    {"value": PurchaseChannelEnum.RAZER_LOGITECH.value, "label": "雷蛇 / 罗技官方旗舰店"},
                    {"value": PurchaseChannelEnum.EIGHTBITDO.value, "label": "八位堂 / 飞智官方店"},
                ],
            },
            {
                "group": "主流电商零售平台",
                "options": [
                    {"value": PurchaseChannelEnum.JD.value, "label": "京东自营 (次日达)"},
                    {"value": PurchaseChannelEnum.PDD.value, "label": "拼多多 (百亿补贴)"},
                    {"value": PurchaseChannelEnum.TB.value, "label": "淘宝 / 天猫精选"},
                    {"value": PurchaseChannelEnum.DOUYIN.value, "label": "抖音电商 / 直播间"},
                    {"value": PurchaseChannelEnum.XIANYU.value, "label": "闲鱼 (个人二手/转让)"},
                ],
            },
            {
                "group": "海外海淘与线下数码店",
                "options": [
                    {"value": PurchaseChannelEnum.HAITAO.value, "label": "海外海淘 (日亚 / 美亚 / B&H)"},
                    {"value": PurchaseChannelEnum.HARDWARE_OFFLINE.value, "label": "线下数码城 / 电玩专卖店"},
                    {"value": PurchaseChannelEnum.GIFT.value, "label": "朋友赠送 / 礼品"},
                    {"value": PurchaseChannelEnum.OTHER.value, "label": "其他渠道 (手动备注)"},
                ],
            },
        ],
    }
