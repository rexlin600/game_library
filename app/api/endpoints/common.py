from fastapi import APIRouter
from app.common.enums import (
    PlatformEnum,
    MediaTypeEnum,
    RegionEnum,
    CurrencyEnum,
    PurchaseChannelEnum
)
from app.common.consts import (
    DEFAULT_PLATFORM,
    DEFAULT_MEDIA_TYPE,
    DEFAULT_REGION,
    DEFAULT_CURRENCY,
    DEFAULT_PURCHASE_CHANNEL,
    PLATFORM_MEDIA_MAP,
    PLATFORM_OFFICIAL_CHANNELS,
    COMMON_RETAIL_CHANNELS,
    OVERSEAS_AND_OFFLINE_CHANNELS,
    REGION_FLAG_MAP,
    CURRENCY_EXCHANGE_RATES
)

router = APIRouter()

@router.get("/options", summary="获取系统所有资产常量、枚举及联动配置字典")
async def get_system_options():
    """供前端或第三方客户端动态获取标准枚举与常量联动配置"""
    return {
        "platforms": [p.value for p in PlatformEnum],
        "media_types": [m.value for m in MediaTypeEnum],
        "regions": [r.value for r in RegionEnum],
        "currencies": [c.value for c in CurrencyEnum],
        "purchase_channels": [ch.value for ch in PurchaseChannelEnum],
        "defaults": {
            "platform": DEFAULT_PLATFORM,
            "media_type": DEFAULT_MEDIA_TYPE,
            "region": DEFAULT_REGION,
            "currency": DEFAULT_CURRENCY,
            "purchase_platform": DEFAULT_PURCHASE_CHANNEL
        },
        "platform_media_map": PLATFORM_MEDIA_MAP,
        "platform_official_channels": PLATFORM_OFFICIAL_CHANNELS,
        "common_retail_channels": COMMON_RETAIL_CHANNELS,
        "overseas_offline_channels": OVERSEAS_AND_OFFLINE_CHANNELS,
        "region_flag_map": REGION_FLAG_MAP,
        "currency_exchange_rates": CURRENCY_EXCHANGE_RATES
    }
