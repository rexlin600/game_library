"""Steam 指南搜索：仅当解析到 AppID 时启用，失败静默跳过。"""

from __future__ import annotations

import re
from typing import Optional

from app.common.consts import GUIDE_SOURCE_STEAM
from app.common.enums import PlatformEnum, SourceEnum
from app.services.guide.guide_taxonomy import clean_title, suggest_category
from app.services.guide.http_util import request_text

GUIDES_URL = "https://steamcommunity.com/app/{app_id}/guides/"
CARD_RE = re.compile(r'<a[^>]+data-publishedfileid="(?P<id>\d+)"[\s\S]{0,4000}?</a>', re.I)
COVER_RE = re.compile(r'workshopItemPreviewImage"[^>]*src="([^"]+)"', re.I)
RATING_RE = re.compile(r'fileRating"[^>]*src="([^"]+)"', re.I)
TITLE_RE = re.compile(r'workshopItemTitle">\s*([^<]+)', re.I)
AUTHOR_RE = re.compile(r'workshopItemAuthorName">([^<]+)', re.I)
DESC_RE = re.compile(r'workshopItemShortDesc">([^<]+)', re.I)
STAR_RE = re.compile(r"(\d)-star")


def resolve_steam_app_id(game) -> Optional[str]:
    source = str(getattr(game, "source", "") or "").upper()
    source_id = str(getattr(game, "source_id", "") or "").strip()
    if source == SourceEnum.STEAM.value and source_id.isdigit():
        return source_id
    collections = list(getattr(game, "collections", None) or [])
    for col in collections:
        platform = str(getattr(col, "platform", "") or "")
        if platform not in {PlatformEnum.PC_STEAM.value, "Steam", "PC / Steam"}:
            continue
        external = str(getattr(col, "sync_external_id", "") or "").strip()
        if external.isdigit():
            return external
        match = re.search(r"(\d{3,})", external)
        if match:
            return match.group(1)
    return None


def _likes_from_rating(url: str) -> int:
    match = STAR_RE.search(url or "")
    if not match:
        return 0
    stars = int(match.group(1))
    return {5: 5000, 4: 2000, 3: 800, 2: 200, 1: 50}.get(stars, 0)


def _first(pattern: re.Pattern, text: str) -> str:
    match = pattern.search(text or "")
    return match.group(1) if match else ""


def parse_guide_cards(html: str) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for match in CARD_RE.finditer(html or ""):
        file_id = match.group("id")
        block = match.group(0)
        title = clean_title(_first(TITLE_RE, block))
        if not file_id or not title or file_id in seen:
            continue
        seen.add(file_id)
        likes = _likes_from_rating(_first(RATING_RE, block))
        items.append(
            {
                "source": GUIDE_SOURCE_STEAM,
                "source_id": file_id,
                "item_type": "article",
                "suggested_item_type": "article",
                "suggested_category": suggest_category(title),
                "category": suggest_category(title),
                "title": title,
                "author": clean_title(_first(AUTHOR_RE, block)) or "Steam",
                "canonical_url": f"https://steamcommunity.com/sharedfiles/filedetails/?id={file_id}",
                "cover_url": (_first(COVER_RE, block) or "").strip() or None,
                "duration_sec": None,
                "play_count": 0,
                "like_count": likes,
                "share_count": 0,
                "favorite_count": max(likes // 2, 0),
                "description": clean_title(_first(DESC_RE, block)),
            }
        )
    return items


async def search_guides(app_id: str, keyword: str = "") -> list[dict]:
    if not app_id or not str(app_id).isdigit():
        return []
    params = {}
    extra = (keyword or "").strip()
    if extra and not extra.isascii():
        extra = ""
    if extra:
        params["searchText"] = extra
    html = await request_text(
        "GET",
        GUIDES_URL.format(app_id=app_id),
        params=params or None,
        headers={"Referer": f"https://steamcommunity.com/app/{app_id}/"},
    )
    if not html:
        return []
    return parse_guide_cards(html)
