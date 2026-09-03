"""攻略形态 / 分类预填，以及搜索候选的相关性过滤。"""

from __future__ import annotations

import html
import re
from typing import Iterable, Optional
from urllib.parse import urlparse

from app.common.consts import DEFAULT_GUIDE_CATEGORY, DEFAULT_GUIDE_ITEM_TYPE, GUIDE_ITEM_TYPES

INTENT_WORDS = (
    "攻略",
    "流程",
    "图文",
    "全收集",
    "白金",
    "成就",
    "解说",
    "地图",
    "点位",
    "boss",
    "隐藏",
    "结局",
    "无伤",
    "速通",
    "新手",
    "入门",
    "教学",
    "guide",
    "walkthrough",
)
BLACKLIST_WORDS = (
    "开箱",
    "拆包",
    "抽卡",
    "直播录像",
    "闲聊",
    "二创歌曲",
    "手办",
    "外设评测",
    "商品带货",
)
_TITLE_NOISE = frozenset(
    {
        "the",
        "a",
        "an",
        "of",
        "and",
        "edition",
        "remaster",
        "remastered",
        "definitive",
        "complete",
        "deluxe",
        "game",
        "goty",
    }
)
_CATEGORY_HINTS = (
    (("无伤",), "无伤"),
    (("全收集", "全收集", "白金", "全成就"), "全收集"),
    (("boss", "王战"), "BOSS 战"),
    (("地图", "点位"), "地图点位"),
    (("结局", "分支", "真结局"), "结局分支"),
    (("速通", "any%"), "速通"),
    (("新手", "入门", "教学"), "新手入门"),
    (("流程", "攻略"), "全流程"),
)
_HTML_TAG = re.compile(r"<[^>]+>")
_SPLIT_NAME = re.compile(r"[\s:：\-_/·]+")


def clean_title(value: Optional[str]) -> str:
    text = html.unescape(_HTML_TAG.sub("", value or ""))
    return re.sub(r"\s+", " ", text).strip()


def to_int(value) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return 0
    multiplier = 1.0
    if text.endswith("亿"):
        text, multiplier = text[:-1], 100000000.0
    elif text.endswith("万"):
        text, multiplier = text[:-1], 10000.0
    try:
        return int(float(text) * multiplier)
    except ValueError:
        return 0


def parse_duration(value) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    parts = text.split(":")
    if parts and all(part.isdigit() for part in parts):
        seconds = 0
        for part in parts:
            seconds = seconds * 60 + int(part)
        return seconds
    return None


def suggest_category(title: str) -> str:
    text = (title or "").lower()
    for words, category in _CATEGORY_HINTS:
        if any(word.lower() in text for word in words):
            if category == "全收集" and any(w in text for w in ("白金", "全成就")):
                return "白金/成就"
            return category
    return DEFAULT_GUIDE_CATEGORY


def suggest_item_type(url: str, fallback: str = DEFAULT_GUIDE_ITEM_TYPE) -> str:
    host = (urlparse(str(url)).netloc or "").lower()
    path = (urlparse(str(url)).path or "").lower()
    if "bilibili.com" in host and ("/read/" in path or "article" in path):
        return "article"
    if "bilibili.com" in host and "/video/" in path:
        return "video"
    if "steamcommunity.com" in host:
        return "article"
    if "gamersky.com" in host or "3dmgame.com" in host:
        return "article"
    if fallback in GUIDE_ITEM_TYPES:
        return fallback
    return "other"


def normalize_url(url: Optional[str]) -> str:
    text = (url or "").strip()
    if text.startswith("//"):
        return f"https:{text}"
    if text.startswith("http://"):
        return "https://" + text[7:]
    return text


def name_tokens(*names: Optional[str]) -> list[str]:
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in names:
        text = clean_title(raw)
        if not text:
            continue
        folded = text.lower()
        if folded not in seen:
            tokens.append(folded)
            seen.add(folded)
        for part in _SPLIT_NAME.split(text):
            cleaned = part.strip("()（）[]【】").lower()
            if len(cleaned) < 4 or cleaned in _TITLE_NOISE or cleaned in seen:
                continue
            tokens.append(cleaned)
            seen.add(cleaned)
    return tokens


def has_intent_word(text: str) -> bool:
    hay = (text or "").lower()
    return any(word.lower() in hay for word in INTENT_WORDS)


def is_blacklisted(text: str) -> bool:
    hay = (text or "").lower()
    return any(word.lower() in hay for word in BLACKLIST_WORDS)


def category_matches(title: str, suggested_category: str = "", category: str = "") -> bool:
    wanted = (category or "").strip()
    if not wanted:
        return True
    if (suggested_category or "").strip() == wanted:
        return True
    hay = (title or "").lower()
    if wanted.lower() in hay:
        return True
    for words, label in _CATEGORY_HINTS:
        if label != wanted:
            continue
        if any(word.lower() in hay for word in words):
            return True
    return False


def guide_relevance_score(
    title: str,
    description: str = "",
    *,
    game_title: str = "",
    original_title: str = "",
    keyword: str = "",
    extra_keywords: Optional[list[str]] = None,
    author: str = "",
    category: str = "",
    suggested_category: str = "",
) -> int:
    """标题 / 作者 / 分类命中越高，越应排在候选最前。"""
    title_text = (title or "").lower()
    author_text = (author or "").lower()
    hay = f"{title_text} {description or ''} {author_text}"
    score = 0
    for token in name_tokens(game_title, original_title, keyword):
        if title_text.startswith(token):
            score += 50
        elif token in title_text:
            score += 35
        elif token in hay:
            score += 12
    extras = [str(item).strip().lower() for item in (extra_keywords or []) if str(item).strip()]
    for extra in extras:
        if extra == author_text or extra in author_text:
            score += 90
        if extra in title_text:
            score += 70
        elif extra in hay:
            score += 25
    if category:
        if (suggested_category or "").strip() == category:
            score += 55
        elif category_matches(title, suggested_category, category):
            score += 40
    if has_intent_word(title_text):
        score += 8
    return score


def is_relevant_guide(
    title: str,
    description: str = "",
    *,
    game_title: str = "",
    original_title: str = "",
    keyword: str = "",
    extra_keywords: Optional[list[str]] = None,
    author: str = "",
    require_intent: bool = True,
) -> bool:
    hay = f"{title} {description} {author}".lower()
    if is_blacklisted(hay):
        return False
    tokens = name_tokens(game_title, original_title, keyword)
    if tokens and not any(token in hay for token in tokens):
        return False
    for extra in extra_keywords or []:
        needle = (extra or "").strip().lower()
        if needle and needle not in hay:
            return False
    if require_intent and not has_intent_word(hay):
        return False
    return True


def unique_keep_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        text = (item or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out
