"""游民星空攻略搜索：解析公开搜索页，只取标题 / 链接 / 摘要。"""

from __future__ import annotations

import re

from app.common.consts import GUIDE_SOURCE_GAMERSKY
from app.services.guide.guide_taxonomy import clean_title, normalize_url, suggest_category
from app.services.guide.http_util import request_text

SEARCH_URL = "https://so.gamersky.com/all/handbook"
LINK_RE = re.compile(
    r'<div class="t2"><a href="(?P<url>https?://(?:www\.)?gamersky\.com/handbook/\d+/(?P<id>\d+)\.shtml)"[^>]*>'
    r"(?P<title>[\s\S]*?)</a>",
    re.I,
)
DESC_RE = re.compile(r'<div class="con">\s*([\s\S]*?)</div>', re.I)


def parse_guide_cards(html: str) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for match in LINK_RE.finditer(html or ""):
        source_id = match.group("id")
        title = clean_title(match.group("title"))
        if not source_id or not title or source_id in seen:
            continue
        seen.add(source_id)
        tail = (html or "")[match.end() : match.end() + 800]
        desc_match = DESC_RE.search(tail)
        items.append(
            {
                "source": GUIDE_SOURCE_GAMERSKY,
                "source_id": source_id,
                "item_type": "article",
                "suggested_item_type": "article",
                "suggested_category": suggest_category(title),
                "category": suggest_category(title),
                "title": title,
                "author": "游民星空",
                "canonical_url": normalize_url(match.group("url")),
                "cover_url": None,
                "duration_sec": None,
                "play_count": 0,
                "like_count": 0,
                "share_count": 0,
                "favorite_count": 0,
                "description": clean_title(desc_match.group(1) if desc_match else ""),
            }
        )
    return items


async def search_guides(keyword: str, limit: int = 50) -> list[dict]:
    query = (keyword or "").strip()
    if not query:
        return []
    items: list[dict] = []
    seen: set[str] = set()
    for page in range(1, 4):
        html = await request_text(
            "GET",
            SEARCH_URL,
            params={"s": query, "sort": "des", "type": "hot", "p": page},
            headers={"Referer": "https://www.gamersky.com/"},
        )
        added = 0
        for item in parse_guide_cards(html or ""):
            if item["source_id"] in seen:
                continue
            seen.add(item["source_id"])
            items.append(item)
            added += 1
        if added == 0 or len(items) >= limit:
            break
    return items[:limit]
