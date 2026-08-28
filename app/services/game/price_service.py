"""官方标价的安全解析与同步回填规则。"""

import re
from collections.abc import Iterable
from typing import Any, Optional

from app.common.consts import CURRENCY_EXCHANGE_RATES


_OFFICIAL_PRICE_KEYS = (
    "officialPrice", "official_price", "formattedPrice", "formatted_price",
    "displayPrice", "display_price", "price", "priceInfo", "price_info",
)

# Steam 商店页上非标准版 SKU（豪华/黄金/终极/捆绑等），回退到 package_groups 时跳过。
_NON_STANDARD_EDITION = re.compile(
    r"豪华|豪華|黄金|黃金|终极|終極|典藏|年度|数字豪华|數位豪華|季票|数码豪华|"
    r"deluxe|ultimate|gold edition|premium|complete edition|goty|"
    r"season pass|bundle|shadow of the|expansion|\bdlc\b|add-on|附加内容",
    re.I,
)
_ZERO_PRICE_TEXT = re.compile(
    r"^[¥￥$]?\s*0+(?:\.0+)?(?:\s*(?:元|CNY|RMB))?$", re.I
)
_FREE_PRICE_MARKERS = ("免费", "free")
# IGDB 未命中时的兜底标价，不是任何平台商店的官方发售价。
_LORE_PLACEHOLDER = re.compile(
    r"\$\s*69\.99.*约\s*[¥￥]\s*508(?:\.00)?", re.I
)
_PLACEHOLDER_CNY = (508.0, 522.56, 522.6)


def official_price_text_from_payload(payload: dict[str, Any]) -> Optional[str]:
    """仅从平台官方 API 返回的价格字段取展示文本，不请求或信任第三方价格。"""
    for key in _OFFICIAL_PRICE_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            nested_keys = ("formattedPrice", "displayPrice", "price", "value")
            for nested_key in nested_keys:
                nested_value = value.get(nested_key)
                if isinstance(nested_value, str) and nested_value.strip():
                    return nested_value.strip()
    return None


def is_free_official_price(official_price: Optional[str]) -> bool:
    text = (official_price or "").strip().lower()
    return bool(text) and any(marker in text for marker in _FREE_PRICE_MARKERS)


def is_lore_placeholder_price(official_price: Optional[str]) -> bool:
    """IGDB 默认猜测价（$69.99 ≈ ¥508），不能当作官方发售价。"""
    text = (official_price or "").strip()
    return bool(text) and bool(_LORE_PLACEHOLDER.search(text))


def is_non_standard_edition_name(name: Optional[str]) -> bool:
    return bool(_NON_STANDARD_EDITION.search(name or ""))


def is_unwanted_extra_edition(query: str, candidate: str) -> bool:
    """候选是豪华/完整版等，但检索词本身不是该版本时才跳过。"""
    if not is_non_standard_edition_name(candidate):
        return False
    return not is_non_standard_edition_name(query)


def is_placeholder_reference_price(value: Optional[float]) -> bool:
    if value is None:
        return False
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return False
    return any(abs(amount - placeholder) < 0.05 for placeholder in _PLACEHOLDER_CNY)


def is_missing_official_price(official_price: Optional[str]) -> bool:
    """空文本、¥0.00、IGDB 占位价均视为尚未拿到官方发售价。"""
    text = (official_price or "").strip()
    if not text or is_free_official_price(text):
        return not text
    if _ZERO_PRICE_TEXT.match(text) or is_lore_placeholder_price(text):
        return True
    amount = official_price_to_cny(text)
    return amount is None


def official_price_to_cny(official_price: Optional[str]) -> Optional[float]:
    """从官方标价文本取可展示的人民币值；无可信价格时返回 None，绝不猜测默认价。"""
    text = (official_price or "").strip()
    if not text:
        return None
    if is_free_official_price(text):
        return 0.0

    # 清除逗号千分位，如 6,578 JPY
    clean_text = text.replace(",", "")

    cny = (
        re.search(r"[¥￥]\s*([\d.]+)", clean_text)
        or re.search(r"([\d.]+)\s*(?:元|RMB|CNY)", clean_text, re.I)
    )
    if cny:
        value = round(float(cny.group(1)), 2)
        return value if value > 0 else None

    hkd = re.search(
        r"(?:HKD|HK\$|港币)\s*([\d.]+)|([\d.]+)\s*(?:HKD|HK\$|港币)",
        clean_text,
        re.I,
    )
    if hkd:
        value = round(float(hkd.group(1) or hkd.group(2)) * 0.92, 2)
        return value if value > 0 else None

    usd = re.search(r"\$\s*([\d.]+)|([\d.]+)\s*USD", clean_text, re.I)
    if usd:
        value = round(float(usd.group(1) or usd.group(2)) * 7.25, 2)
        return value if value > 0 else None

    gbp = re.search(r"£\s*([\d.]+)|([\d.]+)\s*(?:GBP|英镑)", clean_text, re.I)
    if gbp:
        value = round(float(gbp.group(1) or gbp.group(2)) * 9.3, 2)
        return value if value > 0 else None

    eur = re.search(r"€\s*([\d.]+)|([\d.]+)\s*(?:EUR|欧元)", clean_text, re.I)
    if eur:
        value = round(float(eur.group(1) or eur.group(2)) * 7.8, 2)
        return value if value > 0 else None

    jpy = re.search(r"([\d.]+)\s*(?:JPY|日元)", clean_text, re.I)
    if jpy:
        value = round(float(jpy.group(1)) * 0.048, 2)
        return value if value > 0 else None
    return None


def sync_reference_price(
    official_price: Optional[str], current_price: Optional[float]
) -> Optional[float]:
    """只填充尚未填写或仍是 IGDB 占位的参考价格。默认官方标准版发售价。"""
    if is_missing_official_price(official_price):
        return None
    parsed = official_price_to_cny(official_price)
    if current_price is not None and current_price > 0:
        if (
            is_placeholder_reference_price(current_price)
            and parsed is not None
            and not is_placeholder_reference_price(parsed)
        ):
            return parsed
        return None
    return parsed


def format_store_price(amount: float, currency: str) -> str:
    value = round(float(amount), 2)
    code = (currency or "CNY").upper().replace("HK$", "HKD")
    if code == "CNY":
        return f"¥{value:.2f}"
    if code == "USD":
        return f"${value:.2f}"
    if code == "HKD":
        return f"{value:.2f} HKD"
    if code in ("GBP", "£"):
        return f"£{value:.2f}"
    if code in ("EUR", "€"):
        return f"€{value:.2f}"
    if code == "JPY":
        return f"{value:.0f} JPY"
    return f"{value:.2f} {code}"


def usable_official_price(official_price: Optional[str]) -> Optional[str]:
    """商店或刮削结果里可写入主档的官方价；占位猜测价丢弃。"""
    text = (official_price or "").strip()
    if not text or is_missing_official_price(text):
        return None
    return text


def extract_steam_standard_official_price(
    app_data: Optional[dict[str, Any]],
) -> Optional[str]:
    """
    从 Steam appdetails 提取标准版官方发售价（未打折原价），而不是折扣价或豪华版。

    返回:
    - "¥298.00" / "$69.99" 等官方标价文本
    - "免费游玩" 表示免费游戏（参考价应为 0）
    - None 表示本次未拿到可信价格，调用方不得写成 ¥0.00
    """
    if not app_data:
        return None
    if app_data.get("is_free"):
        return "免费游玩"

    overview = app_data.get("price_overview") or {}
    cents = _positive_cents(overview.get("initial")) or _positive_cents(
        overview.get("final")
    )
    if cents:
        return format_store_price(cents / 100.0, overview.get("currency") or "CNY")

    package_cents = _standard_edition_package_cents(app_data)
    if package_cents:
        return format_store_price(package_cents / 100.0, "CNY")
    return None


def _positive_cents(value: Any) -> Optional[int]:
    try:
        cents = int(value)
    except (TypeError, ValueError):
        return None
    return cents if cents > 0 else None


def _standard_edition_package_cents(app_data: dict[str, Any]) -> Optional[int]:
    """price_overview 缺失时，取默认购买组里第一个非免费、非豪华版的标准包。"""
    paid_subs: list[dict[str, Any]] = []
    for group in app_data.get("package_groups") or []:
        if group.get("name") not in (None, "", "default"):
            continue
        for sub in group.get("subs") or []:
            if sub.get("is_free_license"):
                continue
            cents = _positive_cents(sub.get("price_in_cents_with_discount"))
            if not cents:
                continue
            paid_subs.append(sub)
    if not paid_subs:
        return None

    standard = [
        sub for sub in paid_subs
        if not _NON_STANDARD_EDITION.search(sub.get("option_text") or "")
    ]
    chosen = standard[0] if standard else paid_subs[0]
    return _positive_cents(chosen.get("price_in_cents_with_discount"))


def reference_value_to_cny(amount: float | None, currency: str | None) -> float:
    """按已配置汇率将一条游戏参考价换算为人民币。"""
    try:
        value = float(amount or 0.0)
    except (TypeError, ValueError):
        value = 0.0
    rate = CURRENCY_EXCHANGE_RATES.get(str(currency or "CNY").upper(), 1.0)
    return value * rate


def sum_reference_value_cny(items: Iterable[Any]) -> float:
    """汇总游戏条目的人民币参考价值；同步与手动条目具有相同权重。"""
    return round(
        sum(
            reference_value_to_cny(
                getattr(item, "reference_price", 0.0),
                getattr(item, "purchase_currency", "CNY"),
            )
            for item in items
        ),
        2,
    )
