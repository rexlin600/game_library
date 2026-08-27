"""从各平台官方商店读取标准版发售价（未打折原价），不信任第三方报价。"""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.services.price_service import (
    format_store_price,
    is_missing_official_price,
    is_non_standard_edition_name,
)

_NAME_STRIP = re.compile(r"[《》™®]+")
_LATIN_TITLE = re.compile(r"[A-Za-z][A-Za-z0-9:'\- ]{2,}")


def _http_options() -> list[dict]:
    options: list[dict] = []
    if settings.effective_proxy_url:
        options.append({"proxy": settings.effective_proxy_url})
    options.extend((
        {"trust_env": True},
        {"proxy": "http://127.0.0.1:7897"},
        {"proxy": "http://127.0.0.1:7890"},
        {"trust_env": False},
    ))
    deduped = []
    seen = set()
    for opt in options:
        key = tuple(sorted(opt.items()))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(opt)
    return deduped


def _normalize_title(value: Optional[str]) -> str:
    return re.sub(r"\s+", " ", _NAME_STRIP.sub(" ", value or "")).strip().lower()


def titles_match(query: str, candidate: str) -> bool:
    q = _normalize_title(query)
    c = _normalize_title(candidate)
    if not q or not c:
        return False
    if q == c or q in c or c in q:
        return True
    q_tokens = set(re.findall(r"[a-z0-9]{3,}", q))
    c_tokens = set(re.findall(r"[a-z0-9]{3,}", c))
    return bool(q_tokens) and q_tokens <= c_tokens


def search_queries_for(*titles: Optional[str]) -> list[str]:
    queries: list[str] = []
    seen = set()

    def add(item: str):
        text = re.sub(r"\s+", " ", item).strip()
        key = text.lower()
        if len(text) >= 2 and key not in seen:
            seen.add(key)
            queries.append(text)

    for title in titles:
        raw = (title or "").strip()
        if not raw:
            continue
        cleaned = _NAME_STRIP.sub(" ", raw).strip()
        add(raw)
        add(cleaned)
        add(re.sub(r"[:：\-_/]+", " ", cleaned))
        latin = _LATIN_TITLE.search(cleaned)
        if latin:
            add(latin.group(0).strip(" -:'"))
    return queries


def extract_xbox_standard_official_price(product: dict[str, Any]) -> Optional[str]:
    fallback = None
    for sku_block in product.get("DisplaySkuAvailabilities") or []:
        sku = sku_block.get("Sku") or {}
        sku_title = ((sku.get("LocalizedProperties") or [{}])[0] or {}).get("SkuTitle") or ""
        for availability in sku_block.get("Availabilities") or []:
            price = ((availability.get("OrderManagementData") or {}).get("Price") or {})
            try:
                msrp = float(price.get("MSRP") or 0)
            except (TypeError, ValueError):
                continue
            if msrp <= 0:
                continue
            formatted = format_store_price(msrp, str(price.get("CurrencyCode") or "USD"))
            if fallback is None:
                fallback = formatted
            if not is_non_standard_edition_name(sku_title):
                return formatted
    return fallback


def extract_psn_standard_official_price(
    payload: dict[str, Any], query: str
) -> Optional[str]:
    matches: list[tuple[int, str]] = []
    for link in payload.get("links") or []:
        if not isinstance(link, dict):
            continue
        name = str(link.get("name") or "")
        content = str(link.get("game_contentType") or link.get("top_category") or "")
        if "add_on" in content.lower() or "音乐" in content or "soundtrack" in name.lower():
            continue
        if not titles_match(query, name):
            continue
        sku = link.get("default_sku") or {}
        display = str(sku.get("display_price") or "").strip()
        if not display or display.lower() in ("free", "免费"):
            if display:
                return "免费游玩"
            continue
        rank = 0 if not is_non_standard_edition_name(name) else 1
        if "一般版" in name or "标准" in name or "standard" in name.lower():
            rank = -1
        matches.append((rank, display))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0])
    return matches[0][1]


def extract_nintendo_standard_official_price(
    docs: list[dict[str, Any]],
    query: str,
    price_payload: Optional[dict[str, Any]] = None,
) -> Optional[str]:
    chosen = None
    for doc in docs:
        title = str(doc.get("title") or doc.get("pretty_title_s") or "")
        if not titles_match(query, title) or is_non_standard_edition_name(title):
            continue
        chosen = doc
        break
    if not chosen:
        return None

    prices = (price_payload or {}).get("prices") or []
    if prices:
        info = prices[0] if isinstance(prices[0], dict) else {}
        regular = info.get("regular_price") or {}
        raw = regular.get("raw_value")
        currency = regular.get("currency") or ""
        try:
            amount = float(raw)
        except (TypeError, ValueError):
            amount = 0.0
        if amount > 0:
            return format_store_price(amount, currency or "GBP")
        if str(info.get("sales_status") or "").lower() in ("free", "free_to_play"):
            return "免费游玩"

    try:
        eur = float(chosen.get("price_regular_f") or 0)
    except (TypeError, ValueError):
        eur = 0.0
    if eur > 0 and eur < 10000:
        return format_store_price(eur, "EUR")
    return None


async def _request_json(
    method: str, url: str, *, json: Any = None, params: Optional[dict] = None
) -> Optional[Any]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }
    for opt in _http_options():
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=headers, **opt) as client:
                response = await client.request(method, url, json=json, params=params)
            if response.status_code != 200:
                continue
            return response.json()
        except Exception:
            continue
    return None


async def fetch_xbox_standard_official_price(*titles: Optional[str]) -> Optional[str]:
    markets = (("HK", "zh-HK"), ("US", "en-US"), ("CN", "zh-CN"))
    for query in search_queries_for(*titles):
        for market, lang in markets:
            payload = await _request_json(
                "GET",
                "https://displaycatalog.mp.microsoft.com/v7.0/productFamilies/autosuggest",
                params={
                    "query": query,
                    "market": market,
                    "languages": lang,
                    "productFamilyNames": "Games",
                },
            )
            product_id = _xbox_standard_product_id(payload, query)
            if not product_id:
                continue
            detail = await _request_json(
                "GET",
                "https://displaycatalog.mp.microsoft.com/v7.0/products",
                params={"bigIds": product_id, "market": market, "languages": lang},
            )
            for product in (detail or {}).get("Products") or []:
                price = extract_xbox_standard_official_price(product)
                if price:
                    return price
    return None


def _xbox_standard_product_id(payload: Optional[dict], query: str) -> Optional[str]:
    if not payload:
        return None
    matched: list[tuple[int, str]] = []
    games: list[tuple[int, str]] = []
    for family in payload.get("Results") or []:
        for product in family.get("Products") or []:
            if str(product.get("Type") or "") != "Game":
                continue
            title = str(product.get("Title") or "")
            product_id = str(product.get("ProductId") or "")
            if not product_id:
                continue
            rank = 1 if is_non_standard_edition_name(title) else 0
            item = (rank, product_id)
            if titles_match(query, title):
                matched.append(item)
            else:
                games.append(item)
    pool = matched or games
    if not pool:
        return None
    pool.sort(key=lambda item: item[0])
    return pool[0][1]


async def fetch_psn_standard_official_price(*titles: Optional[str]) -> Optional[str]:
    for query in search_queries_for(*titles):
        payload = await _request_json(
            "GET",
            (
                "https://store.playstation.com/store/api/chihiro/00_09_000/"
                f"tumbler/hk/zh/999/{quote(query)}"
            ),
            params={"suggested_size": 10, "mode": "game"},
        )
        if not isinstance(payload, dict):
            continue
        price = extract_psn_standard_official_price(payload, query)
        if price:
            return price
    return None


async def fetch_nintendo_standard_official_price(*titles: Optional[str]) -> Optional[str]:
    for query in search_queries_for(*titles):
        payload = await _request_json(
            "GET",
            "https://searching.nintendo-europe.com/en/select",
            params={"q": query, "wt": "json", "rows": 8, "start": 0, "fq": "type:GAME"},
        )
        docs = ((payload or {}).get("response") or {}).get("docs") or []
        if not docs:
            continue
        nsuid = None
        for doc in docs:
            title = str(doc.get("title") or "")
            if titles_match(query, title) and not is_non_standard_edition_name(title):
                ids = doc.get("nsuid_txt") or doc.get("related_nsuids_txt") or []
                if ids:
                    nsuid = str(ids[0])
                break
        price_payload = None
        if nsuid:
            price_payload = await _request_json(
                "GET",
                "https://api.ec.nintendo.com/v1/price",
                params={"country": "GB", "lang": "en", "ids": nsuid},
            )
        price = extract_nintendo_standard_official_price(docs, query, price_payload)
        if price:
            return price
    return None


async def fetch_standard_official_price(
    platform: str, *titles: Optional[str]
) -> Optional[str]:
    """按平台从官方商店取标准版发售价。拿不到则返回 None，绝不编造。"""
    plat = (platform or "").lower()
    if "xbox" in plat:
        return await fetch_xbox_standard_official_price(*titles)
    if "play" in plat or plat.startswith("ps"):
        return await fetch_psn_standard_official_price(*titles)
    if "nintendo" in plat or "switch" in plat:
        return await fetch_nintendo_standard_official_price(*titles)
    # Epic 商店 GraphQL/页面被 Cloudflare 拦截，没有可稳定使用的官方价接口。
    return None


async def resolve_official_store_price(
    platform: str,
    titles: Iterable[Optional[str]],
    current_official_price: Optional[str],
) -> Optional[str]:
    """仅在当前没有可信官方发售价时请求商店。"""
    if not is_missing_official_price(current_official_price):
        return None
    return await fetch_standard_official_price(platform, *list(titles))
