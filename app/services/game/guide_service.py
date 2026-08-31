import asyncio
import hashlib
import re
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.consts import (
    DEFAULT_GUIDE_CATEGORY,
    DEFAULT_GUIDE_ITEM_TYPE,
    GUIDE_CATEGORIES,
    GUIDE_ITEM_TYPES,
    GUIDE_PRESET_COVERS,
    GUIDE_SOURCE_3DM,
    GUIDE_SOURCE_BILIBILI,
    GUIDE_SOURCE_GAMERSKY,
    GUIDE_SOURCE_LABELS,
    GUIDE_SOURCE_MANUAL,
    GUIDE_SOURCE_STEAM,
)
from app.common.enums import PlatformEnum
from app.models.game import GameRepo
from app.models.guide import GameGuideItem
from app.schemas.guide import (
    GuideCandidateOut,
    GuideCreateIn,
    GuideImportIn,
    GuideItemOut,
    GuideListOut,
    GuideSearchOut,
    GuideUpdateIn,
)
from app.services.guide import (
    bilibili_guide_client,
    gamersky_guide_client,
    steam_guide_client,
    threedm_guide_client,
)
from app.services.guide.guide_taxonomy import (
    has_intent_word,
    is_relevant_guide,
    suggest_category,
    suggest_item_type,
    unique_keep_order,
)
from app.services.common.image_service import image_service
from app.services.guide.steam_guide_client import resolve_steam_app_id


def _blank(value: Optional[str]) -> bool:
    return not str(value or "").strip()


def guide_source_label(source: Optional[str]) -> str:
    raw = str(source or "").strip().upper()
    if "BILIBILI" in raw:
        return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_BILIBILI]
    if "GAMERSKY" in raw:
        return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_GAMERSKY]
    if raw == "3DM" or "3DM" in raw:
        return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_3DM]
    if "STEAM" in raw:
        return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_STEAM]
    if "MANUAL" in raw:
        return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_MANUAL]
    return GUIDE_SOURCE_LABELS[GUIDE_SOURCE_MANUAL] if not raw else raw


def preset_guide_cover(source: Optional[str]) -> str:
    raw = str(source or "").strip().upper()
    if "BILIBILI" in raw:
        return GUIDE_PRESET_COVERS[GUIDE_SOURCE_BILIBILI]
    if "GAMERSKY" in raw:
        return GUIDE_PRESET_COVERS[GUIDE_SOURCE_GAMERSKY]
    if raw == "3DM" or "3DM" in raw:
        return GUIDE_PRESET_COVERS[GUIDE_SOURCE_3DM]
    if "STEAM" in raw:
        return GUIDE_PRESET_COVERS[GUIDE_SOURCE_STEAM]
    return GUIDE_PRESET_COVERS[GUIDE_SOURCE_MANUAL]


def display_guide_title(source: Optional[str], title: Optional[str], category: Optional[str] = None) -> str:
    text = str(title or "").strip()
    if text:
        return text
    label = guide_source_label(source)
    cat = str(category or "").strip()
    if cat and cat != DEFAULT_GUIDE_CATEGORY:
        return f"{label} · {cat}"
    return f"{label} 攻略"


def fill_guide_placeholders(item) -> bool:
    changed = False
    if _blank(getattr(item, "cover_url", None)) and _blank(getattr(item, "cover_local_path", None)):
        item.cover_local_path = preset_guide_cover(getattr(item, "source", None))
        changed = True
    title = display_guide_title(
        getattr(item, "source", None),
        getattr(item, "title", None),
        getattr(item, "category", None),
    )
    if str(getattr(item, "title", None) or "").strip() != title:
        item.title = title
        changed = True
    return changed


def _manual_source_id(url: str) -> str:
    return hashlib.sha1(str(url).encode("utf-8")).hexdigest()[:16]


def _normalize_type(value: Optional[str]) -> str:
    raw = (value or DEFAULT_GUIDE_ITEM_TYPE).strip()
    return raw if raw in GUIDE_ITEM_TYPES else DEFAULT_GUIDE_ITEM_TYPE


def _normalize_category(value: Optional[str]) -> str:
    raw = (value or DEFAULT_GUIDE_CATEGORY).strip()
    return raw if raw in GUIDE_CATEGORIES else DEFAULT_GUIDE_CATEGORY


class GuideService:
    async def _require_game(self, db: AsyncSession, game_id: int) -> GameRepo:
        game = (
            await db.execute(
                select(GameRepo)
                .options(selectinload(GameRepo.collections))
                .where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
            )
        ).scalar_one_or_none()
        if not game:
            raise HTTPException(status_code=404, detail="游戏档案未找到")
        return game

    async def _title_group_games(self, db: AsyncSession, game: GameRepo) -> List[GameRepo]:
        title = (game.title or "").strip()
        if not title:
            return [game]
        stmt = (
            select(GameRepo)
            .options(selectinload(GameRepo.collections))
            .where(GameRepo.title == title, GameRepo.is_deleted == 0)
            .order_by(GameRepo.id.asc())
        )
        games = list((await db.execute(stmt)).scalars().unique().all())
        return games or [game]

    async def _title_group_ids(self, db: AsyncSession, game: GameRepo) -> List[int]:
        return [item.id for item in await self._title_group_games(db, game)]

    @staticmethod
    def _dedupe_items(items: List[GameGuideItem]) -> List[GameGuideItem]:
        seen: set[tuple[str, str]] = set()
        unique: List[GameGuideItem] = []
        for item in items:
            key = (item.source, item.source_id)
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    async def _active_items(self, db: AsyncSession, game_ids: List[int]) -> List[GameGuideItem]:
        if not game_ids:
            return []
        stmt = (
            select(GameGuideItem)
            .where(
                GameGuideItem.game_repo_id.in_(game_ids),
                GameGuideItem.is_deleted == 0,
                GameGuideItem.is_hidden == 0,
            )
            .order_by(GameGuideItem.is_pinned.desc(), GameGuideItem.id.desc())
        )
        return self._dedupe_items(list((await db.execute(stmt)).scalars().all()))

    async def list_guides(self, db: AsyncSession, game_id: int) -> GuideListOut:
        game = await self._require_game(db, game_id)
        items = await self._active_items(db, await self._title_group_ids(db, game))
        dirty = False
        for item in items:
            dirty = fill_guide_placeholders(item) or dirty
        if dirty:
            await db.commit()
        counts = {key: 0 for key in GUIDE_ITEM_TYPES}
        categories: dict[str, int] = {}
        for item in items:
            counts[item.item_type] = counts.get(item.item_type, 0) + 1
            categories[item.category] = categories.get(item.category, 0) + 1
        return GuideListOut(
            game_id=game_id,
            counts=counts,
            categories=categories,
            items=[GuideItemOut.model_validate(item) for item in items],
        )

    async def search_guides(
        self,
        db: AsyncSession,
        game_id: int,
        q: str,
        item_type: Optional[str] = None,
        category: Optional[str] = None,
        sort: Optional[str] = None,
    ) -> GuideSearchOut:
        game = await self._require_game(db, game_id)
        group_games = await self._title_group_games(db, game)
        keyword = (q or "").strip() or (game.title or "").strip()
        game_query, extras = self._parse_search_query(keyword, game)
        want_video = item_type in (None, "", "all", "video")
        want_article = item_type in (None, "", "all", "article")
        has_playstation = any(self._has_playstation_collection(sibling) for sibling in group_games)
        video_queries, article_queries = self._build_search_queries(
            game,
            game_query,
            extras,
            category,
            want_video,
            want_article,
            has_playstation=has_playstation,
        )
        tasks = []
        labels: list[str] = []
        for query in video_queries:
            tasks.append(bilibili_guide_client.search_videos(query))
            labels.append("bilibili_video")
        for query in article_queries:
            tasks.append(bilibili_guide_client.search_articles(query))
            labels.append("bilibili_article")
        focused_q = " ".join(part for part in (game_query, " ".join(extras), category) if part).strip()
        steam_app_id = None
        if want_article:
            for sibling in group_games:
                steam_app_id = resolve_steam_app_id(sibling)
                if steam_app_id:
                    break
        if steam_app_id:
            tasks.append(steam_guide_client.search_guides(steam_app_id, focused_q))
            labels.append("steam")
        if want_article:
            tasks.append(gamersky_guide_client.search_guides(focused_q))
            labels.append("gamersky")
            tasks.append(threedm_guide_client.search_guides(focused_q))
            labels.append("threedm")

        results = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []
        warnings: list[str] = []
        merged: list[dict] = []
        seen: set[tuple[str, str]] = set()
        require_intent = not bool(category) and not extras and not has_intent_word(game_query)
        source_ok: dict[str, int] = {}
        source_failed: dict[str, int] = {}
        for label, result in zip(labels, results):
            family = str(label).split("_", 1)[0]
            if isinstance(result, Exception):
                print(f"[guide-search] {label} 失败: {result}")
                source_failed[family] = source_failed.get(family, 0) + 1
                continue
            source_ok[family] = source_ok.get(family, 0) + 1
            for raw in result or []:
                key = (str(raw.get("source") or ""), str(raw.get("source_id") or ""))
                if not key[1] or key in seen:
                    continue
                if not is_relevant_guide(
                    raw.get("title") or "",
                    raw.get("description") or "",
                    game_title=game.title or "",
                    original_title=game.original_title or "",
                    keyword=game_query,
                    extra_keywords=extras,
                    author=raw.get("author") or "",
                    require_intent=require_intent and raw.get("source") not in {"STEAM", "GAMERSKY", "3DM"},
                ):
                    continue
                seen.add(key)
                merged.append(raw)
        if source_failed.get("bilibili") and not source_ok.get("bilibili"):
            warnings.append("B 站暂不可用")
        if source_failed.get("gamersky") and not source_ok.get("gamersky"):
            warnings.append("游民星空暂不可用")
        if source_failed.get("threedm") and not source_ok.get("threedm"):
            warnings.append("3DM 暂不可用")

        imported = await self._imported_keys(db, [sibling.id for sibling in group_games])
        mixed = self._mix_by_source(merged)
        items = [
            GuideCandidateOut(
                source=raw["source"],
                source_id=raw["source_id"],
                item_type=raw.get("item_type") or raw.get("suggested_item_type") or "other",
                suggested_item_type=raw.get("suggested_item_type") or raw.get("item_type") or "other",
                suggested_category=raw.get("suggested_category") or suggest_category(raw.get("title") or ""),
                category=raw.get("category") or raw.get("suggested_category") or DEFAULT_GUIDE_CATEGORY,
                title=raw["title"],
                author=raw.get("author"),
                canonical_url=raw["canonical_url"],
                cover_url=raw.get("cover_url") or preset_guide_cover(raw.get("source")),
                duration_sec=raw.get("duration_sec"),
                play_count=int(raw.get("play_count") or 0),
                like_count=int(raw.get("like_count") or 0),
                share_count=int(raw.get("share_count") or 0),
                favorite_count=int(raw.get("favorite_count") or 0),
                already_imported=(raw["source"], raw["source_id"]) in imported,
            )
            for raw in mixed
        ]
        warning = "，".join(unique_keep_order(warnings)) or None
        return GuideSearchOut(q=keyword, items=items, warning=warning)

    def _build_search_queries(
        self,
        game: GameRepo,
        game_query: str,
        extras: Optional[List[str]],
        category: Optional[str],
        want_video: bool,
        want_article: bool,
        has_playstation: bool = False,
    ) -> tuple[list[str], list[str]]:
        extra = " ".join(item for item in (extras or []) if item).strip()
        base = " ".join(part for part in (game_query.strip(), extra, (category or "").strip()) if part).strip()
        video_queries: list[str] = []
        article_queries: list[str] = []
        if extra or category or has_intent_word(game_query):
            if want_video:
                video_queries.append(base)
            if want_article:
                article_queries.append(base)
            return unique_keep_order(video_queries), unique_keep_order(article_queries)
        if want_video:
            video_queries.extend((f"{base} 攻略", f"{base} 流程"))
            if has_playstation or self._has_playstation_collection(game):
                video_queries.append(f"{base} 白金")
        if want_article:
            article_queries.append(f"{base} 攻略")
        if want_video and want_article:
            video_queries = video_queries[:2]
        return unique_keep_order(video_queries)[:3], unique_keep_order(article_queries)[:1]

    @staticmethod
    def _parse_search_query(raw: str, game: GameRepo) -> tuple[str, List[str]]:
        text = (raw or "").strip()
        title = (getattr(game, "title", None) or "").strip()
        original = (getattr(game, "original_title", None) or "").strip()
        game_query = title or original or text

        def remainder_after(prefix: str) -> Optional[str]:
            if not prefix:
                return None
            if text == prefix or text.lower() == prefix.lower():
                return ""
            token = prefix + " "
            if text.startswith(token):
                return text[len(prefix):].strip()
            if text.lower().startswith(prefix.lower() + " "):
                return text[len(prefix):].strip()
            return None

        remainder = remainder_after(title)
        if remainder is None:
            remainder = remainder_after(original)
        if remainder is None:
            extras = [part for part in text.split() if part]
            if extras == [game_query] or (title and extras == title.split()) or (
                original and extras == original.split()
            ):
                extras = []
            elif title and extras and extras[0] == title:
                extras = extras[1:]
            return game_query, extras
        return game_query, [part for part in remainder.split() if part]

    _LIKE_REQUIRED_SOURCES = frozenset({"BILIBILI", "STEAM"})
    _MIN_LIKES = 1000

    @classmethod
    def _keep_candidate(cls, item: dict) -> bool:
        source = str(item.get("source") or "")
        if source in cls._LIKE_REQUIRED_SOURCES:
            return int(item.get("like_count") or 0) >= cls._MIN_LIKES
        return True

    @classmethod
    def _mix_by_source(cls, items: list[dict], per_source: int = 50, featured_likes: int = 100000) -> list[dict]:
        qualified = [item for item in items if cls._keep_candidate(item)]
        buckets: dict[str, list[dict]] = {}
        for item in qualified:
            source = str(item.get("source") or "OTHER")
            buckets.setdefault(source, []).append(item)
        for source, bucket in buckets.items():
            bucket.sort(
                key=lambda row: (
                    int(row.get("like_count") or 0),
                    int(row.get("play_count") or 0),
                ),
                reverse=True,
            )
            buckets[source] = bucket[:per_source]

        featured: list[dict] = []
        rest_bili: list[dict] = []
        for item in buckets.get("BILIBILI") or []:
            if int(item.get("like_count") or 0) >= featured_likes:
                featured.append(item)
            else:
                rest_bili.append(item)
        if rest_bili:
            buckets["BILIBILI"] = rest_bili
        else:
            buckets.pop("BILIBILI", None)

        rotate = [source for source in ("BILIBILI", "GAMERSKY", "3DM", "STEAM") if buckets.get(source)]
        for source in buckets:
            if source not in rotate:
                rotate.append(source)
        mixed = list(featured)
        while any(buckets.get(source) for source in rotate):
            for source in rotate:
                bucket = buckets.get(source) or []
                if bucket:
                    mixed.append(bucket.pop(0))
        return mixed

    @staticmethod
    def _has_playstation_collection(game: GameRepo) -> bool:
        for col in getattr(game, "collections", None) or []:
            platform = str(getattr(col, "platform", "") or "")
            if platform in {PlatformEnum.PS5.value, PlatformEnum.PS4.value} or "PlayStation" in platform:
                return True
        return False

    async def _imported_keys(self, db: AsyncSession, game_ids: List[int]) -> set[tuple[str, str]]:
        if not game_ids:
            return set()
        stmt = select(GameGuideItem.source, GameGuideItem.source_id).where(
            GameGuideItem.game_repo_id.in_(game_ids),
            GameGuideItem.is_deleted == 0,
        )
        return {(row[0], row[1]) for row in (await db.execute(stmt)).all()}

    async def create_manual(self, db: AsyncSession, game_id: int, payload: GuideCreateIn) -> GuideItemOut:
        game = await self._require_game(db, game_id)
        url = str(payload.canonical_url)
        source_id = _manual_source_id(url)
        existing = await self._find_existing(db, await self._title_group_ids(db, game), GUIDE_SOURCE_MANUAL, source_id)
        if existing and existing.is_deleted == 0:
            raise HTTPException(status_code=400, detail="该攻略已录入")
        item_type = _normalize_type(payload.item_type or suggest_item_type(url))
        category = _normalize_category(payload.category or suggest_category(payload.title or ""))
        title = display_guide_title(
            GUIDE_SOURCE_MANUAL,
            (payload.title or "").strip() or self._title_from_url(url),
            category,
        )
        if existing:
            existing.is_deleted = 0
            existing.is_hidden = 0
            existing.item_type = item_type
            existing.category = category
            existing.title = title
            existing.author = payload.author
            existing.canonical_url = url
            cover_url, cover_local = await self._resolve_cover(game, GUIDE_SOURCE_MANUAL, payload.cover_url)
            existing.cover_url = cover_url
            existing.cover_local_path = cover_local or existing.cover_local_path
            existing.origin = "manual"
            existing.fetched_at = datetime.utcnow()
            await db.commit()
            await db.refresh(existing)
            return GuideItemOut.model_validate(existing)
        cover_url, cover_local = await self._resolve_cover(game, GUIDE_SOURCE_MANUAL, payload.cover_url)
        item = GameGuideItem(
            game_repo_id=game_id,
            item_type=item_type,
            category=category,
            source=GUIDE_SOURCE_MANUAL,
            source_id=source_id,
            title=title,
            author=payload.author,
            canonical_url=url,
            cover_url=cover_url,
            cover_local_path=cover_local,
            origin="manual",
            fetched_at=datetime.utcnow(),
        )
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return GuideItemOut.model_validate(item)

    async def _resolve_cover(
        self,
        game: GameRepo,
        source: str,
        cover_url: Optional[str],
    ) -> tuple[Optional[str], Optional[str]]:
        url = str(cover_url or "").strip() or None
        if url and url.startswith("/static/"):
            return None, url
        cached = await self._cache_cover(game, url)
        if cached:
            return url, cached
        if url:
            return url, None
        return None, preset_guide_cover(source)

    async def _cache_cover(self, game: GameRepo, cover_url: Optional[str]) -> Optional[str]:
        if not cover_url:
            return None
        cached = await image_service.download_and_cache_image(
            str(cover_url),
            "guides",
            game_title=game.title,
            original_title=game.original_title,
        )
        return cached if cached and str(cached).startswith("/static/") else None

    async def import_items(self, db: AsyncSession, game_id: int, payload: GuideImportIn) -> GuideListOut:
        game = await self._require_game(db, game_id)
        group_ids = await self._title_group_ids(db, game)
        for raw in payload.items:
            url = str(raw.canonical_url)
            source = (raw.source or GUIDE_SOURCE_BILIBILI).strip() or GUIDE_SOURCE_BILIBILI
            source_id = (raw.source_id or _manual_source_id(url)).strip()
            existing = await self._find_existing(db, group_ids, source, source_id)
            if existing and existing.is_deleted == 0:
                continue
            item_type = _normalize_type(raw.item_type)
            category = _normalize_category(raw.category or suggest_category(raw.title))
            title = display_guide_title(source, raw.title, category)
            cover_url, cover_local = await self._resolve_cover(game, source, raw.cover_url)
            if existing:
                existing.is_deleted = 0
                existing.is_hidden = 0
                existing.item_type = item_type
                existing.category = category
                existing.title = title
                existing.author = raw.author
                existing.canonical_url = url
                existing.cover_url = cover_url
                existing.cover_local_path = cover_local or existing.cover_local_path
                existing.duration_sec = raw.duration_sec
                existing.play_count = raw.play_count
                existing.like_count = raw.like_count
                existing.share_count = raw.share_count
                existing.favorite_count = raw.favorite_count
                existing.origin = "scrape"
                existing.fetched_at = datetime.utcnow()
                continue
            db.add(
                GameGuideItem(
                    game_repo_id=game_id,
                    item_type=item_type,
                    category=category,
                    source=source,
                    source_id=source_id,
                    title=title,
                    author=raw.author,
                    canonical_url=url,
                    cover_url=cover_url,
                    cover_local_path=cover_local,
                    duration_sec=raw.duration_sec,
                    play_count=raw.play_count,
                    like_count=raw.like_count,
                    share_count=raw.share_count,
                    favorite_count=raw.favorite_count,
                    origin="scrape",
                    fetched_at=datetime.utcnow(),
                )
            )
        await db.commit()
        return await self.list_guides(db, game_id)

    async def update_item(self, db: AsyncSession, game_id: int, item_id: int, payload: GuideUpdateIn) -> GuideItemOut:
        item = await self._require_item(db, game_id, item_id)
        data = payload.model_dump(exclude_unset=True)
        if "item_type" in data:
            item.item_type = _normalize_type(data["item_type"])
        if "category" in data:
            item.category = _normalize_category(data["category"])
        if "is_pinned" in data:
            item.is_pinned = 1 if data["is_pinned"] else 0
        if "is_hidden" in data:
            item.is_hidden = 1 if data["is_hidden"] else 0
        await db.commit()
        await db.refresh(item)
        return GuideItemOut.model_validate(item)

    async def delete_item(self, db: AsyncSession, game_id: int, item_id: int) -> dict:
        item = await self._require_item(db, game_id, item_id)
        item.is_deleted = 1
        await db.commit()
        return {"ok": True}

    async def _require_item(self, db: AsyncSession, game_id: int, item_id: int) -> GameGuideItem:
        game = await self._require_game(db, game_id)
        group_ids = await self._title_group_ids(db, game)
        item = (
            await db.execute(
                select(GameGuideItem).where(
                    GameGuideItem.id == item_id,
                    GameGuideItem.game_repo_id.in_(group_ids),
                    GameGuideItem.is_deleted == 0,
                )
            )
        ).scalar_one_or_none()
        if not item:
            raise HTTPException(status_code=404, detail="攻略条目未找到")
        return item

    async def _find_existing(
        self, db: AsyncSession, game_ids: List[int], source: str, source_id: str
    ) -> Optional[GameGuideItem]:
        if not game_ids:
            return None
        return (
            await db.execute(
                select(GameGuideItem)
                .where(
                    GameGuideItem.game_repo_id.in_(game_ids),
                    GameGuideItem.source == source,
                    GameGuideItem.source_id == source_id,
                )
                .order_by(GameGuideItem.id.asc())
            )
        ).scalars().first()

    @staticmethod
    def _title_from_url(url: str) -> str:
        path = urlparse(url).path.rstrip("/")
        slug = path.split("/")[-1] if path else url
        return re.sub(r"[-_]+", " ", slug) or url


guide_service = GuideService()
