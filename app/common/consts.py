from typing import Dict, Optional
from app.common.enums import (
    PlatformEnum,
    MediaTypeEnum,
    RegionEnum,
    CurrencyEnum,
    PurchaseChannelEnum,
    PlayStatusEnum,
    HardwareCategoryEnum,
    HardwareStatusEnum,
    HardwareConditionEnum,
    FilterTabEnum,
    SourceEnum,
    EntryTypeEnum,
    SortByEnum,
)

# 默认字段常量
DEFAULT_PLATFORM = PlatformEnum.PS5.value
DEFAULT_MEDIA_TYPE = MediaTypeEnum.PHYSICAL_DISC.value
DEFAULT_REGION = RegionEnum.HK.value
DEFAULT_STATUS = PlayStatusEnum.UNPLAYED.value
DEFAULT_CURRENCY = CurrencyEnum.CNY.value
DEFAULT_PURCHASE_CHANNEL = PurchaseChannelEnum.PDD.value
DEFAULT_HARDWARE_CATEGORY = HardwareCategoryEnum.CONSOLE.value
DEFAULT_HARDWARE_STATUS = HardwareStatusEnum.ACTIVE.value
DEFAULT_HARDWARE_CONDITION = HardwareConditionEnum.BRAND_NEW.value
DEFAULT_HARDWARE_PURCHASE_CHANNEL = PurchaseChannelEnum.JD.value
DEFAULT_SOURCE = SourceEnum.MANUAL.value
DEFAULT_ENTRY_TYPE = EntryTypeEnum.MANUAL.value
DEFAULT_FILTER_TAB = FilterTabEnum.PSN.value
DEFAULT_SORT = SortByEnum.PLAY_HOURS_DESC.value
DEFAULT_SCRAPE_SOURCE = SourceEnum.ALL.value
HARDWARE_CATEGORY_ALL = "全部"

# 汇率换算常量 (以 CNY 为基准)
CURRENCY_EXCHANGE_RATES: Dict[str, float] = {
    CurrencyEnum.CNY.value: 1.0,
    CurrencyEnum.HKD.value: 0.92,
    CurrencyEnum.JPY.value: 0.048,
    CurrencyEnum.USD.value: 7.23
}

PHYSICAL_MEDIA_TYPES = frozenset({
    MediaTypeEnum.PHYSICAL_DISC.value,
    MediaTypeEnum.PHYSICAL_CARTRIDGE.value,
    MediaTypeEnum.COLLECTORS_EDITION.value,
})

REGION_FLAGS: Dict[str, str] = {
    RegionEnum.HK.value: "🇭🇰",
    RegionEnum.JP.value: "🇯🇵",
    RegionEnum.CN.value: "🇨🇳",
    RegionEnum.TW.value: "🇨🇳",
    RegionEnum.US.value: "🇺🇸",
    RegionEnum.EU.value: "🇪🇺",
    RegionEnum.KR.value: "🇰🇷",
    RegionEnum.GLOBAL.value: "🌐",
}

COUNTRY_FLAGS: Dict[str, str] = {
    "CN": "🇨🇳", "JP": "🇯🇵", "US": "🇺🇸", "HK": "🇭🇰",
    "TW": "🇨🇳", "KR": "🇰🇷", "GB": "🇬🇧", "DE": "🇩🇪",
}
COUNTRY_LABELS: Dict[str, str] = {
    "CN": "中国", "JP": "日本", "US": "美国", "HK": "中国香港",
    "TW": "中国台湾", "KR": "韩国", "GB": "英国", "DE": "德国",
}


def play_status_from_hours(hours: Optional[float]) -> str:
    return PlayStatusEnum.PLAYING.value if (hours or 0) > 0 else PlayStatusEnum.UNPLAYED.value


def country_flag(code: Optional[str]) -> str:
    key = (code or "").upper()
    if not key:
        return ""
    return COUNTRY_FLAGS.get(key, "🌐")


def country_label(code: Optional[str]) -> str:
    key = (code or "").upper()
    return COUNTRY_LABELS.get(key, key)
