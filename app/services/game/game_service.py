import asyncio
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import desc, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import FilterTabEnum
from app.common.platforms import (
    collection_platforms_for_filter,
    resolve_filter_tab,
    tab_counts_from_platform_rows,
)
from app.common.consts import DEFAULT_SOURCE
from app.models.game import GameRepo, GameUserRepo
from app.schemas.game import (
    CollectionCreate,
    CollectionUpdate,
    GameCreate,
    GameDetailOut,
    GameOut,
    GameUpdate,
    ScrapedGameItem,
)
from app.services.common.image_service import image_service
from app.services.scrape.game_scraper import game_scraper_service
from app.utils.game.metadata_util import (
    LOCKED_GAME_ORIGINAL_FIELDS,
    METADATA_FETCH_FIELDS,
    GameMetadataUtil,
)
from app.utils.game.payload_util import PayloadUtil


class GameService:
    @staticmethod
    def _platform_condition(platform_str: str):
        platforms = collection_platforms_for_filter(platform_str)
        if platforms:
            return GameUserRepo.platform.in_(list(platforms))
        return GameUserRepo.platform == platform_str.strip()

    @staticmethod
    def _subquery_conditions(platform, *, platform_exact: bool, purchase_channel: Optional[str]) -> list:
        """排序子查询的藏品过滤条件，须与列表过滤保持同一口径。"""
        conditions = [GameUserRepo.game_repo_id == GameRepo.id, GameUserRepo.is_deleted == 0]
        if platform and platform.strip():
            if platform_exact:
                conditions.append(GameUserRepo.platform == platform.strip())
            else:
                platforms = collection_platforms_for_filter(platform)
                conditions.append(
                    GameUserRepo.platform.in_(list(platforms))
                    if platforms
                    else GameUserRepo.platform == platform.strip()
                )
        if purchase_channel and purchase_channel.strip():
            conditions.append(GameUserRepo.purchase_platform == purchase_channel.strip())
        return conditions

    async def list_games(
        self,
        db: AsyncSession,
        page: int,
        page_size: int,
        platform: Optional[str],
        media_type: Optional[str],
        region: Optional[str],
        q: Optional[str],
        sort_by: str,
        platform_exact: bool = False,
        purchase_channel: Optional[str] = None,
    ) -> dict:
        game_conditions = [GameRepo.is_deleted == 0]
        col_conditions = [GameUserRepo.is_deleted == 0]

        if platform and platform.strip():
            # platform_exact 供二级 Tab 使用：PSN 全部/PS4/PS5、Switch 全部/NS/NS2
            # 需要精确匹配机型，而不是展开成整个平台家族。
            if platform_exact:
                col_conditions.append(GameUserRepo.platform == platform.strip())
            else:
                col_conditions.append(self._platform_condition(platform))
        if media_type and media_type.strip():
            col_conditions.append(GameUserRepo.media_type == media_type.strip())
        if region and region.strip():
            col_conditions.append(GameUserRepo.region == region.strip())
        if purchase_channel and purchase_channel.strip():
            col_conditions.append(GameUserRepo.purchase_platform == purchase_channel.strip())

        if col_conditions:
            exists_clause = exists(
                select(1).where(
                    GameUserRepo.game_repo_id == GameRepo.id,
                    *col_conditions,
                )
            )
            game_conditions.append(exists_clause)

        if q and q.strip():
            search_term = f"%{q.strip()}%"
            game_conditions.append(
                or_(
                    GameRepo.title.ilike(search_term),
                    GameRepo.original_title.ilike(search_term),
                    GameRepo.developer.ilike(search_term),
                    GameRepo.publisher.ilike(search_term),
                    GameRepo.genres.ilike(search_term),
                    GameRepo.director.ilike(search_term),
                    GameRepo.protagonist.ilike(search_term),
                    GameRepo.franchise.ilike(search_term),
                    exists(
                        select(1).where(
                            GameUserRepo.game_repo_id == GameRepo.id,
                            GameUserRepo.purchase_platform.ilike(search_term),
                            GameUserRepo.is_deleted == 0,
                        )
                    ),
                )
            )

        count_stmt = select(func.count(GameRepo.id))
        if game_conditions:
            count_stmt = count_stmt.where(*game_conditions)
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = select(GameRepo)
        if game_conditions:
            stmt = stmt.where(*game_conditions)

        if sort_by in ["play_hours_desc", "play_hours"]:
            subq_where = self._subquery_conditions(platform, platform_exact=platform_exact, purchase_channel=purchase_channel)
            play_hours_subq = (
                select(func.coalesce(func.sum(GameUserRepo.play_hours), 0.0))
                .where(*subq_where)
                .correlate(GameRepo)
                .scalar_subquery()
            )
            stmt = stmt.order_by(desc(play_hours_subq), desc(GameRepo.id))
        elif sort_by in ["title_asc", "name_asc"]:
            stmt = stmt.order_by(GameRepo.title.asc(), GameRepo.original_title.asc())
        elif sort_by in ["title_desc", "name_desc"]:
            stmt = stmt.order_by(GameRepo.title.desc(), GameRepo.original_title.desc())
        elif sort_by in ["price_desc", "price"]:
            subq_where = self._subquery_conditions(platform, platform_exact=platform_exact, purchase_channel=purchase_channel)
            price_subq = (
                select(func.coalesce(func.max(GameUserRepo.reference_price), 0.0))
                .where(*subq_where)
                .correlate(GameRepo)
                .scalar_subquery()
            )
            stmt = stmt.order_by(desc(price_subq), desc(GameRepo.id))
        elif sort_by == "price_asc":
            subq_where = self._subquery_conditions(platform, platform_exact=platform_exact, purchase_channel=purchase_channel)
            price_subq = (
                select(func.coalesce(func.max(GameUserRepo.reference_price), 0.0))
                .where(*subq_where)
                .correlate(GameRepo)
                .scalar_subquery()
            )
            stmt = stmt.order_by(price_subq.asc(), desc(GameRepo.id))
        elif sort_by in ["release_date_desc", "release_date"]:
            stmt = stmt.order_by(desc(GameRepo.release_date), desc(GameRepo.id))
        elif sort_by == "release_date_asc":
            stmt = stmt.order_by(GameRepo.release_date.asc(), desc(GameRepo.id))
        elif sort_by == "rating_desc":
            stmt = stmt.order_by(desc(GameRepo.critic_rating), desc(GameRepo.id))
        elif sort_by in ["created_at_desc", "created_at"]:
            stmt = stmt.order_by(desc(GameRepo.created_at), desc(GameRepo.id))
        else:
            stmt = stmt.order_by(desc(GameRepo.id))

        offset = (page - 1) * page_size
        games = (await db.execute(stmt.offset(offset).limit(page_size))).scalars().unique().all()
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return {
            "items": games,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    async def platform_counts(self, db: AsyncSession) -> dict:
        rows = (
            await db.execute(
                select(GameUserRepo.game_repo_id, GameUserRepo.platform)
                .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
                .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
                .distinct()
            )
        ).all()
        platforms = {tab.value: 0 for tab in FilterTabEnum}
        platforms.update(tab_counts_from_platform_rows(rows))
        unique_total = (
            await db.execute(
                select(func.count(func.distinct(GameUserRepo.game_repo_id)))
                .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
                .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
            )
        ).scalar() or 0
        return {"platforms": platforms, "total": int(unique_total)}

    async def create_game(self, db: AsyncSession, payload: GameCreate):
        existing_game = None
        source = payload.source or DEFAULT_SOURCE
        source_id = payload.source_id or (str(payload.igdb_id) if payload.igdb_id else None)

        if source_id:
            stmt = select(GameRepo).where(GameRepo.source_id == source_id, GameRepo.is_deleted == 0)
            existing_game = (await db.execute(stmt)).scalar_one_or_none()

        if not existing_game:
            cover_local = await image_service.download_and_cache_image(
                payload.cover_url, "covers", game_title=payload.title, original_title=payload.original_title
            )
            new_game = GameRepo(
                source=source,
                source_id=source_id,
                title=payload.title,
                original_title=GameMetadataUtil.original_on_create(
                    payload.title, payload.original_title
                ),
                summary=payload.summary,
                cover_url=payload.cover_url,
                banner_url=payload.banner_url,
                cover_local_path=cover_local,
                banner_local_path=None,
                release_date=payload.release_date,
                developer=payload.developer,
                publisher=payload.publisher,
                genres=payload.genres,
                critic_rating=payload.critic_rating,
                director=payload.director,
                protagonist=payload.protagonist,
                franchise=payload.franchise,
                story_duration=payload.story_duration,
                completion_duration=payload.completion_duration,
                age_rating=payload.age_rating,
                official_price=payload.official_price,
                screenshots=payload.screenshots,
                is_deleted=0,
            )
            db.add(new_game)
            await db.flush()
            target_game = new_game
        else:
            target_game = existing_game

        col_data = PayloadUtil.normalize(payload.collection.model_dump())
        db.add(GameUserRepo(game_repo_id=target_game.id, is_deleted=0, **col_data))
        await db.commit()
        await db.refresh(target_game)
        return target_game

    async def list_other_platform_games_by_title(
        self, db: AsyncSession, *, game_id: int, title: Optional[str]
    ) -> list[GameRepo]:
        """按 title 精确匹配其他游戏主档，仅用于详情页只读关联展示。"""
        normalized_title = (title or "").strip()
        if not normalized_title:
            return []
        stmt = (
            select(GameRepo)
            .where(
                GameRepo.title == normalized_title,
                GameRepo.id != game_id,
                GameRepo.is_deleted == 0,
            )
            .order_by(GameRepo.id)
        )
        return list((await db.execute(stmt)).scalars().unique().all())

    @staticmethod
    def _needs_remote_detail_media(game: GameRepo) -> bool:
        screenshot_value = game.screenshots or ""
        return (
            bool(game.banner_local_path)
            or "/static/" in screenshot_value
            or screenshot_value in ("", "[]")
        )

    @classmethod
    def _needs_remote_metadata(cls, game: GameRepo) -> bool:
        return cls._needs_remote_detail_media(game) or any(
            GameMetadataUtil.is_blank(getattr(game, field, None)) for field in METADATA_FETCH_FIELDS
        )

    async def enrich_game_metadata(self, db: AsyncSession, game_id: int) -> bool:
        """后台补全缺失的公共资料与媒体字段，仅在本地有空字段时写入。"""
        stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        game = (await db.execute(stmt)).scalar_one_or_none()
        if not game or not self._needs_remote_metadata(game):
            return False

        screenshot_value = game.screenshots or ""
        needs_remote_detail_media = self._needs_remote_detail_media(game)
        metadata = await game_scraper_service.scrape_game_metadata(game.original_title or game.title)
        game.banner_local_path = None
        changed = False
        if metadata:
            changed = GameMetadataUtil.apply_remote_if_blank(game, metadata) or changed
            if metadata.banner_url and (
                needs_remote_detail_media or GameMetadataUtil.is_blank(game.banner_url)
            ):
                game.banner_url = metadata.banner_url
                changed = True
            if metadata.screenshots and (
                needs_remote_detail_media or GameMetadataUtil.is_blank(game.screenshots)
            ):
                game.screenshots = metadata.screenshots
                changed = True
            if GameMetadataUtil.is_blank(game.cover_local_path) and game.cover_url:
                game.cover_local_path = await image_service.download_and_cache_image(
                    game.cover_url, "covers", game_title=game.title, original_title=game.original_title
                )
                changed = True
        elif "/static/" in screenshot_value:
            game.screenshots = None
            changed = True

        if changed:
            await db.commit()
        return changed

    @staticmethod
    async def _schedule_metadata_enrichment(game_id: int) -> None:
        try:
            from app.core.database import AsyncSessionLocal

            async with AsyncSessionLocal() as db:
                await game_service.enrich_game_metadata(db, game_id)
        except Exception as exc:
            print(f"⚠️ [Game Library] 游戏 {game_id} 后台资料补全失败: {exc}")

    async def get_game_detail(
        self,
        db: AsyncSession,
        game_id: int,
        platform: Optional[str] = None,
    ) -> GameDetailOut:
        stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        game = (await db.execute(stmt)).scalar_one_or_none()
        if not game:
            raise HTTPException(status_code=404, detail="游戏档案未找到")

        if self._needs_remote_metadata(game):
            asyncio.create_task(self._schedule_metadata_enrichment(game_id))

        other_platform_games = await self.list_other_platform_games_by_title(
            db, game_id=game.id, title=game.title
        )
        return GameDetailOut(
            **GameOut.model_validate(game).model_dump(),
            other_platform_games=[GameOut.model_validate(item) for item in other_platform_games],
            platform=resolve_filter_tab(platform or ""),
        )

    async def update_game(self, db: AsyncSession, game_id: int, payload: GameUpdate):
        stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        game = (await db.execute(stmt)).scalar_one_or_none()
        if not game:
            raise HTTPException(status_code=404, detail="游戏档案未找到")
        update_data = GameMetadataUtil.drop_locked_fields(
            PayloadUtil.normalize(payload.model_dump(exclude_unset=True)),
            *LOCKED_GAME_ORIGINAL_FIELDS,
        )
        for field, val in update_data.items():
            setattr(game, field, val)
        await db.commit()
        await db.refresh(game)
        return game

    async def calibrate_game_metadata(self, db: AsyncSession, game_id: int, payload: ScrapedGameItem):
        stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        game = (await db.execute(stmt)).scalar_one_or_none()
        if not game:
            raise HTTPException(status_code=404, detail="游戏档案未找到")

        public_fields = (
            "title", "original_title", "summary", "cover_url", "banner_url", "release_date",
            "developer", "publisher", "genres", "critic_rating", "director", "protagonist",
            "franchise", "story_duration", "completion_duration", "age_rating", "official_price",
            "screenshots",
        )
        for field in public_fields:
            if field in ("title", *LOCKED_GAME_ORIGINAL_FIELDS):
                continue
            setattr(game, field, getattr(payload, field))

        game.cover_local_path = await image_service.download_and_cache_image(
            payload.cover_url, "covers", game_title=payload.title, original_title=payload.original_title
        )
        game.banner_local_path = None
        await db.commit()
        await db.refresh(game)
        return game

    async def delete_game(self, db: AsyncSession, game_id: int) -> dict:
        exists_stmt = select(GameRepo.id).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        if not (await db.execute(exists_stmt)).scalar_one_or_none():
            raise HTTPException(status_code=404, detail="游戏档案未找到")
        await db.execute(
            update(GameUserRepo)
            .where(GameUserRepo.game_repo_id == game_id, GameUserRepo.is_deleted == 0)
            .values(is_deleted=1)
        )
        await db.execute(
            update(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0).values(is_deleted=1)
        )
        await db.commit()
        return {"message": "游戏已删除"}

    async def add_collection(self, db: AsyncSession, game_id: int, payload: CollectionCreate):
        stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
        if not (await db.execute(stmt)).scalar_one_or_none():
            raise HTTPException(status_code=404, detail="游戏档案未找到")
        new_col = GameUserRepo(
            game_repo_id=game_id,
            is_deleted=0,
            **PayloadUtil.normalize(payload.model_dump()),
        )
        db.add(new_col)
        await db.commit()
        await db.refresh(new_col)
        return new_col

    async def _require_collection(
        self, db: AsyncSession, game_id: int, collection_id: int
    ) -> GameUserRepo:
        stmt = select(GameUserRepo).where(GameUserRepo.id == collection_id, GameUserRepo.is_deleted == 0)
        col = (await db.execute(stmt)).scalar_one_or_none()
        if not col or col.game_repo_id != game_id:
            raise HTTPException(status_code=404, detail="藏品记录未找到")
        return col

    async def _release_deleted_sync_identity(
        self, db: AsyncSession, collection: GameUserRepo
    ) -> None:
        """改平台等身份字段时，让出已被软删记录占用的同步唯一键。"""
        platform = (collection.platform or "").strip()
        sync_id = (collection.sync_external_id or "").strip()
        entry_type = (collection.entry_type or "").strip()
        if not platform or not sync_id or not entry_type:
            return
        others = list(
            (
                await db.execute(
                    select(GameUserRepo).where(
                        GameUserRepo.id != collection.id,
                        GameUserRepo.platform == platform,
                        GameUserRepo.sync_external_id == sync_id,
                        GameUserRepo.entry_type == entry_type,
                    )
                )
            ).scalars().all()
        )
        if any(not row.is_deleted for row in others):
            raise HTTPException(
                status_code=409,
                detail="该平台已存在同一同步版本，无法改成这个平台。请先删除已有版本，或改回原平台。",
            )
        for row in others:
            row.sync_external_id = None

    async def update_collection(
        self, db: AsyncSession, game_id: int, collection_id: int, payload: CollectionUpdate
    ):
        col = await self._require_collection(db, game_id, collection_id)
        updates = PayloadUtil.normalize(payload.model_dump(exclude_unset=True))
        identity_changed = any(field in updates for field in ("platform", "sync_external_id", "entry_type"))
        for field, val in updates.items():
            setattr(col, field, val)
        if identity_changed:
            await self._release_deleted_sync_identity(db, col)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=409,
                detail="该平台已存在同一同步版本，无法改成这个平台。请先删除已有版本，或改回原平台。",
            )
        await db.refresh(col)
        return col

    async def delete_collection(self, db: AsyncSession, game_id: int, collection_id: int) -> dict:
        col = await self._require_collection(db, game_id, collection_id)
        col.is_deleted = 1
        remaining_collection_count = await db.scalar(
            select(func.count(GameUserRepo.id)).where(
                GameUserRepo.game_repo_id == col.game_repo_id,
                GameUserRepo.is_deleted == 0,
            )
        )
        if not remaining_collection_count:
            game = await db.get(GameRepo, col.game_repo_id)
            if game:
                game.is_deleted = 1
        await db.commit()
        return {"message": "藏品已删除"}


game_service = GameService()
