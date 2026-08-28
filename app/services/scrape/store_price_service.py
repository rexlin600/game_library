"""从各平台官方商店读取标准版发售价（未打折原价），不信任第三方报价。"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable, Optional
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.services.game.price_service import (
    format_store_price,
    is_missing_official_price,
    is_non_standard_edition_name,
    is_unwanted_extra_edition,
)

_NAME_STRIP = re.compile(r"[《》™®]+")
_LATIN_TITLE = re.compile(r"[A-Za-z][A-Za-z0-9:'\- ]{2,}")
_HAS_LATIN_QUERY = re.compile(r"[A-Za-z]{3,}")

# 欧服 eShop 几乎不收录中文名。按最长键匹配，避免「人中之龙0」抢在完整副标题前面。
_NINTENDO_CN_EN_ALIASES: tuple[tuple[str, str], ...] = (
    ("集合啦！动物森友会", "Animal Crossing: New Horizons"),
    ("集合啦动物森友会", "Animal Crossing: New Horizons"),
    ("动物森友会", "Animal Crossing: New Horizons"),
    ("超级马力欧兄弟惊奇", "Super Mario Bros. Wonder"),
    ("超级马里奥兄弟惊奇", "Super Mario Bros. Wonder"),
    ("超级马力欧奥德赛", "Super Mario Odyssey"),
    ("超级马里奥兄弟奥德赛", "Super Mario Odyssey"),
    ("路易吉洋馆3", "Luigi's Mansion 3"),
    ("路易吉洋馆", "Luigi's Mansion 3"),
    ("路易吉鬼屋", "Luigi's Mansion 3"),
    ("咚奇刚蕉力全开", "Donkey Kong Bananza"),
    ("太鼓之达人咚咚雷音祭", "Taiko no Tatsujin: Rhythm Festival"),
    ("太鼓达人咚咚雷音祭", "Taiko no Tatsujin: Rhythm Festival"),
    ("人中之龙0誓约的场所", "Yakuza 0 Director's Cut"),
    ("人中之龙0", "Yakuza 0 Director's Cut"),
    ("塞尔达传说王国之泪", "The Legend of Zelda: Tears of the Kingdom"),
    ("塞尔达传说旷野之息", "The Legend of Zelda: Breath of the Wild"),
    ("塞尔达传说荒野之息", "The Legend of Zelda: Breath of the Wild"),
    ("马力欧卡丁车世界", "Mario Kart World"),
    ("马里奥卡丁车世界", "Mario Kart World"),
    ("马力欧卡丁车8", "Mario Kart 8 Deluxe"),
    ("马里奥赛车8", "Mario Kart 8 Deluxe"),
)


import socket

def _is_port_open(host: str, port: int, timeout: float = 0.2) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False

def _http_options() -> list[dict]:
    options: list[dict] = []
    if settings.effective_proxy_url:
        options.append({"proxy": settings.effective_proxy_url})
    
    # 动态非阻塞探测本地常用代理端口
    for p in (7897, 7890, 10808, 10809):
        if _is_port_open("127.0.0.1", p, timeout=0.1):
            options.append({"proxy": f"http://127.0.0.1:{p}"})
            break

    options.extend((
        {"trust_env": True},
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


def _alias_key(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", text).lower()


def nintendo_english_aliases(*titles: Optional[str]) -> list[str]:
    blob = " ".join(title for title in titles if title)
    key = _alias_key(blob)
    if not key:
        return []
    aliases: list[str] = []
    seen = set()
    for cn, en in sorted(_NINTENDO_CN_EN_ALIASES, key=lambda item: len(_alias_key(item[0])), reverse=True):
        cn_key = _alias_key(cn)
        if len(cn_key) < 4 or cn_key not in key or en in seen:
            continue
        seen.add(en)
        aliases.append(en)
        break
    return aliases


def expand_nintendo_search_titles(*titles: Optional[str]) -> list[str]:
    """英文别名优先，避免用中文去撞欧服无关结果。"""
    return search_queries_for(*nintendo_english_aliases(*titles), *titles)


def titles_match(query: str, candidate: str) -> bool:
    q = _normalize_title(query)
    c = _normalize_title(candidate)
    if not q or not c:
        return False
    if q == c or q in c or c in q:
        return True
    q_tokens = set(re.findall(r"[a-z0-9]{3,}", q))
    c_tokens = set(re.findall(r"[a-z0-9]{3,}", c))
    # 单个弱词（如 lies）不能当唯一匹配，否则会把 Lies of P 错配成 Telling Lies。
    return len(q_tokens) >= 2 and q_tokens <= c_tokens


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
        # 去除 Remastered / Legacy / 重置版 等版本后缀提取纯净根标题
        root = re.sub(r"\b(remastered|legacy|hd|edition|goty|director's cut)\b", "", cleaned, flags=re.I).strip()
        root = re.sub(r"(?:重置版|重制版|传承版|高清版|年度版)", "", root).strip()
        if root and root != cleaned:
            add(root)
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


def _nintendo_doc_title(doc: dict[str, Any]) -> str:
    return str(doc.get("title") or doc.get("pretty_title_s") or "")


def _nintendo_nsuids(doc: dict[str, Any]) -> list[str]:
    ids = doc.get("nsuid_txt") or doc.get("related_nsuids_txt") or []
    return [str(item) for item in ids if item]


def pick_nintendo_standard_doc(
    docs: list[dict[str, Any]], query: str
) -> Optional[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    for doc in docs:
        title = _nintendo_doc_title(doc)
        if not titles_match(query, title):
            continue
        if is_unwanted_extra_edition(query, title):
            extras.append(doc)
        else:
            matched.append(doc)
    return (matched or extras or [None])[0]


def extract_nintendo_standard_official_price(
    docs: list[dict[str, Any]],
    query: str,
    price_payload: Optional[dict[str, Any]] = None,
) -> Optional[str]:
    chosen = pick_nintendo_standard_doc(docs, query)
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
    for query in expand_nintendo_search_titles(*titles):
        if not _HAS_LATIN_QUERY.search(query):
            continue
        payload = await _request_json(
            "GET",
            "https://searching.nintendo-europe.com/en/select",
            params={"q": query, "wt": "json", "rows": 8, "start": 0, "fq": "type:GAME"},
        )
        docs = ((payload or {}).get("response") or {}).get("docs") or []
        if not docs:
            continue
        chosen = pick_nintendo_standard_doc(docs, query)
        if not chosen:
            continue
        nsuid = (_nintendo_nsuids(chosen) or [None])[0]
        if nsuid:
            for country in ("GB", "US", "JP"):
                price_payload = await _request_json(
                    "GET",
                    "https://api.ec.nintendo.com/v1/price",
                    params={"country": country, "lang": "en", "ids": nsuid},
                )
                price = extract_nintendo_standard_official_price(docs, query, price_payload)
                if price:
                    return price
        else:
            price = extract_nintendo_standard_official_price(docs, query, None)
            if price:
                return price
    return None


KNOWN_FREE_GAMES = {
    "counter-strike 2", "counter strike 2", "cs2", "counter-strike: global offensive", "cs:go",
    "pubg: battlegrounds", "pubg", "playerunknown's battlegrounds", "z1 battle royale", "z1",
    "apex legends", "dota 2", "destiny 2", "warframe", "genshin impact", "honkai: star rail",
    "fortnite", "fall guys", "overwatch 2", "team fortress 2", "path of exile", "brawlhalla",
    "halo infinite", "yu-gi-oh! master duel", "smite", "world of tanks", "world of warships",
    "lost ark", "naraka: bladepoint", "the sims 4", "marvel snap", "the cycle: frontier",
    "eotv", "unturned", "vrchat", "roblox", "kartrider: drift", "crossfire: legion",
    "the finals", "warface", "paladins", "splitgate", "super people", "delta force",
    "valorant", "league of legends", "marvel rivals", "once human", "zenless zone zero",
}

def is_known_free_game(*titles: Optional[str]) -> bool:
    for t in titles:
        if not t:
            continue
        cleaned = re.sub(r"[™®:：\-_/]+", " ", t.lower()).strip()
        norm = re.sub(r"\s+", " ", cleaned)
        if norm in KNOWN_FREE_GAMES:
            return True
        for free_game in KNOWN_FREE_GAMES:
            if len(free_game) >= 4 and (norm == free_game or norm.startswith(f"{free_game} ") or norm.endswith(f" {free_game}")):
                return True
    return False

async def fetch_steam_storesearch_price(*titles: Optional[str]) -> Optional[str]:
    """通过 Steam StoreSearch 官方接口检索标准版发售价（支持 CNY / USD 标准零售标价）"""
    for query in search_queries_for(*titles):
        for cc in ("cn", "us"):
            payload = await _request_json(
                "GET",
                "https://store.steampowered.com/api/storesearch/",
                params={"term": query, "l": "schinese", "cc": cc},
            )
            items = (payload or {}).get("items") or []
            for item in items:
                name = str(item.get("name") or "")
                if not titles_match(query, name):
                    continue
                if is_unwanted_extra_edition(query, name):
                    continue
                price_block = item.get("price") or {}
                initial_cents = price_block.get("initial") or price_block.get("final") or 0
                currency = price_block.get("currency") or ("CNY" if cc == "cn" else "USD")
                if initial_cents > 0:
                    return format_store_price(initial_cents / 100.0, currency)
    return None

async def fetch_steam_appdetails_price(appid: int) -> Optional[str]:
    """通过 Steam AppDetails 官方接口读取标准版发售价"""
    if not appid:
        return None
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    for cc in ("cn", "us"):
        for opt in _http_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, headers=headers, **opt) as client:
                    res = await client.get(
                        f"https://store.steampowered.com/api/appdetails?appids={appid}&cc={cc}&l=schinese",
                        cookies={"Steam_Language": "schinese", "birthtime": "283993201", "mature_content": "1"}
                    )
                if res.status_code != 200:
                    continue
                data = res.json() or {}
                block = data.get(str(appid)) or {}
                if not block.get("success"):
                    continue
                app_data = block.get("data") or {}
                from app.services.game.price_service import extract_steam_standard_official_price
                price = extract_steam_standard_official_price(app_data)
                if price:
                    return price
            except Exception:
                continue
    return None


async def fetch_standard_official_price(
    platform: str, *titles: Optional[str]
) -> Optional[str]:
    """按平台从官方商店取标准版发售价，具备跨平台多级回退机制。拿不到则返回 None，绝不编造。"""
    # 1. 优先检测是否为公认的免费游戏
    if is_known_free_game(*titles):
        return "免费游玩"

    plat = (platform or "").lower()

    # 2. 尝试本平台的原生官方商店接口
    price = None
    if "xbox" in plat:
        price = await fetch_xbox_standard_official_price(*titles)
    elif "play" in plat or plat.startswith("ps"):
        price = await fetch_psn_standard_official_price(*titles)
    elif "nintendo" in plat or "switch" in plat:
        price = await fetch_nintendo_standard_official_price(*titles)

    if price:
        return price

    # 3. 跨平台 Steam StoreSearch 零售标价回退（覆盖 PC/Steam、PC/Epic 及绝大部分跨平台主机大作）
    price = await fetch_steam_storesearch_price(*titles)
    if price:
        return price

    # 4. 其它主机平台交叉回退（如 PSN / Xbox）
    if "play" not in plat and not plat.startswith("ps"):
        price = await fetch_psn_standard_official_price(*titles)
        if price:
            return price
    if "xbox" not in plat:
        price = await fetch_xbox_standard_official_price(*titles)
        if price:
            return price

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
