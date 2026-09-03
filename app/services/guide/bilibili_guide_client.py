"""B 站攻略搜索：后端签发 WBI，只在抽屉点搜索时调用。"""

from __future__ import annotations

import asyncio
import hashlib
import time
from typing import Any, Optional
from urllib.parse import urlencode

from app.common.consts import GUIDE_SOURCE_BILIBILI
from app.services.guide.guide_taxonomy import (
    clean_title,
    normalize_url,
    parse_duration,
    suggest_category,
    to_int,
)
from app.services.guide.http_util import BROWSER_UA, request_json

NAV_URL = "https://api.bilibili.com/x/web-interface/nav"
SEARCH_URL = "https://api.bilibili.com/x/web-interface/wbi/search/type"
MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]
_HEADERS = {
    "User-Agent": BROWSER_UA,
    "Referer": "https://www.bilibili.com/",
    "Origin": "https://www.bilibili.com",
}
_KEY_TTL_SEC = 3600
_RATE_MAX = 12
_RATE_WINDOW = 60.0

_wbi_cache: dict[str, Any] = {"img_key": "", "sub_key": "", "expires": 0.0}
_rate_times: list[float] = []
_rate_lock = asyncio.Lock()


class BilibiliGuideError(Exception):
    def __init__(self, message: str, code: Optional[int] = None):
        super().__init__(message)
        self.code = code


def _key_from_url(url: str) -> str:
    name = (url or "").rsplit("/", 1)[-1]
    return name.split(".")[0]


def mixin_key(img_key: str, sub_key: str) -> str:
    raw = f"{img_key}{sub_key}"
    return "".join(raw[i] for i in MIXIN_KEY_ENC_TAB if i < len(raw))[:32]


def sign_wbi(params: dict, img_key: str, sub_key: str, wts: Optional[int] = None) -> dict:
    signed = {str(key): value for key, value in params.items() if value is not None}
    signed["wts"] = int(wts if wts is not None else time.time())
    filtered = {
        key: "".join(ch for ch in str(value) if ch not in "!'()*")
        for key, value in sorted(signed.items())
    }
    query = urlencode(filtered)
    filtered["w_rid"] = hashlib.md5((query + mixin_key(img_key, sub_key)).encode("utf-8")).hexdigest()
    return filtered


async def _acquire_rate_slot() -> bool:
    async with _rate_lock:
        now = time.monotonic()
        while _rate_times and now - _rate_times[0] >= _RATE_WINDOW:
            _rate_times.pop(0)
        if len(_rate_times) < _RATE_MAX:
            _rate_times.append(now)
            return True
        wait = _RATE_WINDOW - (now - _rate_times[0])
        if wait > 3:
            return False
        await asyncio.sleep(max(wait, 0))
        now = time.monotonic()
        while _rate_times and now - _rate_times[0] >= _RATE_WINDOW:
            _rate_times.pop(0)
        _rate_times.append(now)
        return True


async def _load_wbi_keys() -> tuple[str, str]:
    now = time.time()
    if _wbi_cache["img_key"] and _wbi_cache["expires"] > now:
        return _wbi_cache["img_key"], _wbi_cache["sub_key"]
    payload = await request_json("GET", NAV_URL, headers=_HEADERS)
    wbi = ((payload or {}).get("data") or {}).get("wbi_img") or {}
    img_key = _key_from_url(str(wbi.get("img_url") or ""))
    sub_key = _key_from_url(str(wbi.get("sub_url") or ""))
    if not img_key or not sub_key:
        raise BilibiliGuideError("B 站签名暂不可用", (payload or {}).get("code"))
    _wbi_cache.update(img_key=img_key, sub_key=sub_key, expires=now + _KEY_TTL_SEC)
    return img_key, sub_key


def _parse_video(raw: dict) -> Optional[dict]:
    bvid = str(raw.get("bvid") or "").strip()
    title = clean_title(raw.get("title"))
    if not bvid or not title:
        return None
    url = normalize_url(f"https://www.bilibili.com/video/{bvid}")
    return {
        "source": GUIDE_SOURCE_BILIBILI,
        "source_id": bvid,
        "item_type": "video",
        "suggested_item_type": "video",
        "suggested_category": suggest_category(title),
        "category": suggest_category(title),
        "title": title,
        "author": clean_title(raw.get("author") or raw.get("uname")) or None,
        "canonical_url": url,
        "cover_url": normalize_url(raw.get("pic") or raw.get("cover")) or None,
        "duration_sec": parse_duration(raw.get("duration")),
        "play_count": to_int(raw.get("play")),
        "like_count": to_int(raw.get("like")),
        "share_count": to_int(raw.get("share")),
        "favorite_count": to_int(raw.get("favorites") or raw.get("favorite")),
        "description": clean_title(raw.get("description") or raw.get("desc")),
    }


def _parse_article(raw: dict) -> Optional[dict]:
    cid = raw.get("id") or raw.get("cvid")
    title = clean_title(raw.get("title"))
    if not cid or not title:
        return None
    source_id = f"cv{cid}"
    images = raw.get("image_urls") or raw.get("image_url") or []
    cover = images[0] if isinstance(images, list) and images else raw.get("pic")
    return {
        "source": GUIDE_SOURCE_BILIBILI,
        "source_id": source_id,
        "item_type": "article",
        "suggested_item_type": "article",
        "suggested_category": suggest_category(title),
        "category": suggest_category(title),
        "title": title,
        "author": clean_title(raw.get("uname") or raw.get("author")) or None,
        "canonical_url": f"https://www.bilibili.com/read/{source_id}",
        "cover_url": normalize_url(cover) or None,
        "duration_sec": None,
        "play_count": to_int(raw.get("view") or raw.get("play") or raw.get("views")),
        "like_count": to_int(raw.get("like")),
        "share_count": to_int(raw.get("share")),
        "favorite_count": to_int(raw.get("favorite") or raw.get("favorites")),
        "description": clean_title(raw.get("desc") or raw.get("description")),
    }


def _extract_results(payload: Any) -> list[dict]:
    data = (payload or {}).get("data") or {}
    result = data.get("result")
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]
    if isinstance(result, dict):
        nested = result.get("result") or result.get("data") or []
        return [item for item in nested if isinstance(item, dict)]
    return []


async def search_type(keyword: str, search_type: str, page: int = 1, page_size: int = 20) -> list[dict]:
    if not await _acquire_rate_slot():
        raise BilibiliGuideError("B 站搜索过于频繁，请稍后再试")
    img_key, sub_key = await _load_wbi_keys()
    params = sign_wbi(
        {
            "search_type": search_type,
            "keyword": keyword,
            "page": max(int(page or 1), 1),
            "page_size": min(max(int(page_size or 20), 1), 50),
            "order": "totalrank",
        },
        img_key,
        sub_key,
    )
    payload = await request_json("GET", SEARCH_URL, params=params, headers=_HEADERS)
    if payload is None:
        raise BilibiliGuideError("B 站搜索暂不可用")
    code = payload.get("code")
    if code not in (0, None):
        raise BilibiliGuideError("B 站暂不可用", code)
    parsed: list[dict] = []
    parser = _parse_article if search_type == "article" else _parse_video
    for raw in _extract_results(payload):
        item = parser(raw)
        if item:
            parsed.append(item)
    return parsed


async def search_videos(keyword: str, page: int = 1, page_size: int = 20) -> list[dict]:
    return await search_type(keyword, "video", page=page, page_size=page_size)


async def search_articles(keyword: str, page: int = 1, page_size: int = 20) -> list[dict]:
    return await search_type(keyword, "article", page=page, page_size=page_size)
