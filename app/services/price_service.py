"""官方标价的安全解析与同步回填规则。"""

import re
from typing import Any, Optional


_OFFICIAL_PRICE_KEYS = (
    "officialPrice", "official_price", "formattedPrice", "formatted_price",
    "displayPrice", "display_price", "price", "priceInfo", "price_info",
)


def official_price_text_from_payload(payload: dict[str, Any]) -> Optional[str]:
    """仅从平台官方 API 返回的价格字段取展示文本，不请求或信任第三方价格。"""
    for key in _OFFICIAL_PRICE_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            for nested_key in ("formattedPrice", "displayPrice", "price", "value"):
                nested_value = value.get(nested_key)
                if isinstance(nested_value, str) and nested_value.strip():
                    return nested_value.strip()
    return None


def official_price_to_cny(official_price: Optional[str]) -> Optional[float]:
    """从官方标价文本取可展示的人民币值；无可信价格时返回 None，绝不猜测默认价。"""
    text = (official_price or "").strip()
    if not text or "免费" in text.lower() or "free" in text.lower():
        return 0.0 if text else None

    cny = re.search(r"[¥￥]\s*([\d.]+)", text) or re.search(r"([\d.]+)\s*(?:元|RMB|CNY)", text, re.I)
    if cny:
        return round(float(cny.group(1)), 2)

    hkd = re.search(r"(?:HKD|HK\$|港币)\s*([\d.]+)|([\d.]+)\s*(?:HKD|HK\$|港币)", text, re.I)
    if hkd:
        return round(float(hkd.group(1) or hkd.group(2)) * 0.92, 2)

    usd = re.search(r"\$\s*([\d.]+)|([\d.]+)\s*USD", text, re.I)
    if usd:
        return round(float(usd.group(1) or usd.group(2)) * 7.25, 2)
    return None


def sync_reference_price(official_price: Optional[str], current_price: Optional[float]) -> Optional[float]:
    """只填充同步记录尚未填写的参考价格。"""
    if current_price is not None and current_price > 0:
        return None
    return official_price_to_cny(official_price)
