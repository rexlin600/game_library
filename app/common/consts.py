from typing import Dict, List, Any
from app.common.enums import (
    PlatformEnum,
    MediaTypeEnum,
    RegionEnum,
    CurrencyEnum,
    PurchaseChannelEnum
)

# 默认字段常量
DEFAULT_PLATFORM = PlatformEnum.PS5.value
DEFAULT_MEDIA_TYPE = MediaTypeEnum.PHYSICAL_DISC.value
DEFAULT_REGION = RegionEnum.HK.value
DEFAULT_STATUS = "unplayed"
DEFAULT_CURRENCY = CurrencyEnum.CNY.value
DEFAULT_PURCHASE_CHANNEL = PurchaseChannelEnum.PDD.value

# 平台与允许的介质版本联动常量映射
PLATFORM_MEDIA_MAP: Dict[str, List[str]] = {
    PlatformEnum.PS5.value: [
        MediaTypeEnum.PHYSICAL_DISC.value,
        MediaTypeEnum.DIGITAL.value,
        MediaTypeEnum.COLLECTORS_EDITION.value
    ],
    PlatformEnum.PS4.value: [
        MediaTypeEnum.PHYSICAL_DISC.value,
        MediaTypeEnum.DIGITAL.value,
        MediaTypeEnum.COLLECTORS_EDITION.value
    ],
    PlatformEnum.SWITCH.value: [
        MediaTypeEnum.PHYSICAL_CARTRIDGE.value,
        MediaTypeEnum.DIGITAL.value,
        MediaTypeEnum.COLLECTORS_EDITION.value
    ],
    PlatformEnum.SWITCH2.value: [
        MediaTypeEnum.PHYSICAL_CARTRIDGE.value,
        MediaTypeEnum.DIGITAL.value,
        MediaTypeEnum.COLLECTORS_EDITION.value
    ],
    PlatformEnum.XBOX_SERIES.value: [
        MediaTypeEnum.PHYSICAL_DISC.value,
        MediaTypeEnum.DIGITAL.value,
        MediaTypeEnum.COLLECTORS_EDITION.value
    ],
    PlatformEnum.PC_STEAM.value: [
        MediaTypeEnum.DIGITAL.value
    ],
    PlatformEnum.PC_EPIC.value: [
        MediaTypeEnum.DIGITAL.value
    ]
}

# 平台专属官方商店与分发渠道分组常量
PLATFORM_OFFICIAL_CHANNELS: Dict[str, List[Dict[str, str]]] = {
    PlatformEnum.PS5.value: [
        {"value": PurchaseChannelEnum.PS_STORE.value, "label": "PlayStation Store (PSN 官方商店)"}
    ],
    PlatformEnum.PS4.value: [
        {"value": PurchaseChannelEnum.PS_STORE.value, "label": "PlayStation Store (PSN 官方商店)"}
    ],
    PlatformEnum.SWITCH.value: [
        {"value": PurchaseChannelEnum.ESHOP.value, "label": "Nintendo eShop (任天堂官方商店)"}
    ],
    PlatformEnum.SWITCH2.value: [
        {"value": PurchaseChannelEnum.ESHOP.value, "label": "Nintendo eShop (任天堂官方商店)"}
    ],
    PlatformEnum.XBOX_SERIES.value: [
        {"value": PurchaseChannelEnum.XBOX_STORE.value, "label": "Xbox Store (微软官方商店)"}
    ],
    PlatformEnum.PC_STEAM.value: [
        {"value": PurchaseChannelEnum.STEAM.value, "label": "Steam (PC 官方商店)"},
        {"value": PurchaseChannelEnum.HEYBOX.value, "label": "小黑盒 (Heybox)"},
        {"value": PurchaseChannelEnum.SONKWO.value, "label": "杉果游戏 (Sonkwo)"},
        {"value": PurchaseChannelEnum.EPIC.value, "label": "Epic Games Store"},
        {"value": PurchaseChannelEnum.GOG.value, "label": "GOG.com (CDPR 官方无加密)"},
        {"value": PurchaseChannelEnum.UBISOFT.value, "label": "Ubisoft Connect (育碧官方)"},
        {"value": PurchaseChannelEnum.EA_APP.value, "label": "EA App (EA 官方)"}
    ],
    PlatformEnum.PC_EPIC.value: [
        {"value": PurchaseChannelEnum.EPIC.value, "label": "Epic Games Store"}
    ]
}

# 通用电商零售渠道分组
COMMON_RETAIL_CHANNELS: List[Dict[str, str]] = [
    {"value": PurchaseChannelEnum.PDD.value, "label": "拼多多 (百亿补贴)"},
    {"value": PurchaseChannelEnum.JD.value, "label": "京东 (自营 / 旗舰店)"},
    {"value": PurchaseChannelEnum.TB.value, "label": "淘宝 / 天猫"},
    {"value": PurchaseChannelEnum.XIANYU.value, "label": "闲鱼 (二手转让)"},
    {"value": PurchaseChannelEnum.DOUYIN.value, "label": "抖音电商"}
]

# 海外代购与线下渠道分组
OVERSEAS_AND_OFFLINE_CHANNELS: List[Dict[str, str]] = [
    {"value": PurchaseChannelEnum.HAITAO.value, "label": "海外海淘 (日亚 / 美亚 / Play-Asia)"},
    {"value": PurchaseChannelEnum.OFFLINE_STORE.value, "label": "线下电玩实体店"},
    {"value": PurchaseChannelEnum.OTHER.value, "label": "其他渠道 (手动输入备注)"}
]

# 区服名称与国旗/标识映射
REGION_FLAG_MAP: Dict[str, str] = {
    RegionEnum.HK.value: "🇭🇰",
    RegionEnum.JP.value: "🇯🇵",
    RegionEnum.CN.value: "🇨🇳",
    RegionEnum.CN_SERVER.value: "🇨🇳",
    RegionEnum.CN_STEAM.value: "🇨🇳",
    RegionEnum.TW.value: "🇨🇳",
    RegionEnum.US.value: "🇺🇸",
    RegionEnum.EU.value: "🇪🇺",
    RegionEnum.KR.value: "🇰🇷",
    RegionEnum.GLOBAL.value: "🌐"
}

# 汇率换算常量 (以 CNY 为基准)
CURRENCY_EXCHANGE_RATES: Dict[str, float] = {
    CurrencyEnum.CNY.value: 1.0,
    CurrencyEnum.HKD.value: 0.92,
    CurrencyEnum.JPY.value: 0.048,
    CurrencyEnum.USD.value: 7.23
}

# ---------------- 硬件资产常量配置 ----------------
from app.common.enums import (
    HardwareCategoryEnum,
    HardwareStatusEnum,
    HardwareConditionEnum
)

DEFAULT_HARDWARE_CATEGORY = HardwareCategoryEnum.CONSOLE.value
DEFAULT_HARDWARE_STATUS = HardwareStatusEnum.ACTIVE.value
DEFAULT_HARDWARE_CONDITION = HardwareConditionEnum.BRAND_NEW.value

# 硬件分类选项列表常量
HARDWARE_CATEGORY_OPTIONS: List[Dict[str, str]] = [
    {"value": HardwareCategoryEnum.CONSOLE.value, "label": "游戏主机", "icon": "tv"},
    {"value": HardwareCategoryEnum.PERIPHERALS.value, "label": "游戏外设", "icon": "gamepad-2"},
    {"value": HardwareCategoryEnum.PC_HANDHELD.value, "label": "PC / 掌机", "icon": "laptop"},
    {"value": HardwareCategoryEnum.OTHER.value, "label": "其他配件", "icon": "headphones"}
]

# 硬件服役状态选项与文案常量
HARDWARE_STATUS_OPTIONS: List[Dict[str, str]] = [
    {"value": HardwareStatusEnum.ACTIVE.value, "label": "主力服役中", "color": "emerald", "dot": "bg-emerald-500"},
    {"value": HardwareStatusEnum.IDLE.value, "label": "闲置备用", "color": "amber", "dot": "bg-amber-500"},
    {"value": HardwareStatusEnum.COLLECTED.value, "label": "收藏封箱", "color": "blue", "dot": "bg-blue-500"},
    {"value": HardwareStatusEnum.REPAIRING.value, "label": "故障保修", "color": "rose", "dot": "bg-rose-500"},
    {"value": HardwareStatusEnum.SOLD.value, "label": "已转手回血", "color": "slate", "dot": "bg-slate-400"}
]

# 硬件成色选项常量
HARDWARE_CONDITION_OPTIONS: List[Dict[str, str]] = [
    {"value": HardwareConditionEnum.BRAND_NEW.value, "label": "全新未拆 (Sealed)"},
    {"value": HardwareConditionEnum.LIKE_NEW.value, "label": "99新 / 仅拆封 (Like New)"},
    {"value": HardwareConditionEnum.VERY_GOOD.value, "label": "95新 / 微瑕 (Very Good)"},
    {"value": HardwareConditionEnum.GOOD.value, "label": "9成新 / 正常成色 (Good)"},
    {"value": HardwareConditionEnum.BATTLE_TESTED.value, "label": "战损 / 功能完好 (Fair)"}
]

# 硬件主流购买渠道分组常量
HARDWARE_PURCHASE_CHANNELS: List[Dict[str, Any]] = [
    {
        "group": "品牌官方旗舰店 / 官网",
        "options": [
            {"value": "索尼官方旗舰店", "label": "索尼 PlayStation 官方店"},
            {"value": "任天堂官方旗舰店", "label": "任天堂官方旗舰店 / 线下授权店"},
            {"value": "微软官方商城", "label": "微软 Microsoft 官方商城"},
            {"value": "ROG 玩家国度官方", "label": "ROG 玩家国度官方旗舰店"},
            {"value": "Steam 硬件商店", "label": "Steam 硬件官方直邮 (Valve / Komodo)"},
            {"value": "雷蛇/罗技官方店", "label": "雷蛇 / 罗技官方旗舰店"},
            {"value": "八位堂/飞智官方店", "label": "八位堂 / 飞智官方店"}
        ]
    },
    {
        "group": "主流电商零售平台",
        "options": [
            {"value": "京东自营", "label": "京东自营 (次日达)"},
            {"value": "拼多多", "label": "拼多多 (百亿补贴)"},
            {"value": "淘宝/天猫", "label": "淘宝 / 天猫精选"},
            {"value": "抖音电商", "label": "抖音电商 / 直播间"},
            {"value": "闲鱼", "label": "闲鱼 (个人二手/玩家转让)"}
        ]
    },
    {
        "group": "海外海淘与线下数码店",
        "options": [
            {"value": "海外海淘", "label": "海外海淘 (日亚 / 美亚 / B&H)"},
            {"value": "线下数码电玩店", "label": "线下数码城 / 电玩专卖店"},
            {"value": "朋友赠送", "label": "朋友赠送 / 奖品礼品"},
            {"value": "其他", "label": "其他渠道 (手动备注)"}
        ]
    }
]
