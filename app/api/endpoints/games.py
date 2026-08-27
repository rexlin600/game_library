from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func, desc, exists

from app.core.database import get_db
from app.models.game import Game, UserCollection, GameRepo, GameUserRepo
from app.schemas.game import (
    GameCreate, GameUpdate, GameOut, PaginatedGamesOut, 
    CollectionCreate, CollectionUpdate, CollectionOut, ScrapedGameItem
)
from app.services.image_service import image_service
from app.services.igdb_service import igdb_service

router = APIRouter()


def _normalize_dict(data: dict) -> dict:
    normalized = {}
    for k, v in data.items():
        if hasattr(v, "value"):
            v = v.value
        if k in ("purchase_date", "release_date"):
            if isinstance(v, str):
                v_str = v.strip()
                if v_str:
                    try:
                        v = date.fromisoformat(v_str[:10])
                    except Exception:
                        v = None
                else:
                    v = None
        normalized[k] = v
    return normalized

def _get_platform_condition(platform_str: str):
    p = platform_str.strip()
    p_lower = p.lower()
    if p_lower in ("psn", "playstation", "ps"):
        return GameUserRepo.platform.in_(["PlayStation 5", "PlayStation 4", "PlayStation", "PS5", "PS4", "PS3", "PSV"])
    elif p_lower in ("switch", "nintendo switch", "ns"):
        return GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2", "NS", "Switch"])
    elif p_lower in ("steam", "pc / steam", "pc/steam"):
        return GameUserRepo.platform.in_(["PC / Steam", "Steam", "PC", "Windows"])
    elif p_lower in ("xbox", "xbox series x|s", "xbox series", "xbox one", "xbox 360"):
        return GameUserRepo.platform.in_(["Xbox Series X|S", "Xbox One", "Xbox 360", "Xbox"])
    elif p_lower in ("epic", "epic games", "pc / epic", "pc/epic"):
        return GameUserRepo.platform.in_(["PC / Epic", "Epic Games", "Epic"])
    return GameUserRepo.platform == p

@router.get("", response_model=PaginatedGamesOut, summary="获取游戏海报墙列表 (多维筛选与分页)")
async def list_games(
    page: int = Query(1, ge=1, description="当前页码，从1开始"),
    page_size: int = Query(24, ge=1, le=100, description="每页条数，默认24条（3排×8个）"),
    platform: Optional[str] = Query(None, description="平台筛选"),
    media_type: Optional[str] = Query(None, description="介质筛选"),
    region: Optional[str] = Query(None, description="区服筛选"),
    q: Optional[str] = Query(None, description="搜索关键字（标题/原名/开发商/发行商/系列/主角/标签）"),
    sort_by: str = Query("play_hours_desc", description="排序方式: play_hours_desc (默认), created_at_desc, release_date_desc, price_desc, title_asc, title_desc, rating_desc"),
    db: AsyncSession = Depends(get_db)
):
    game_conditions = [GameRepo.is_deleted == 0]
    col_conditions = [GameUserRepo.is_deleted == 0]

    # 1. 处理资产级筛选条件 (平台、介质、区服)
    if platform and platform.strip():
        col_conditions.append(_get_platform_condition(platform))
    if media_type and media_type.strip():
        col_conditions.append(GameUserRepo.media_type == media_type.strip())
    if region and region.strip():
        col_conditions.append(GameUserRepo.region == region.strip())

    # 2. 使用 Exists 子查询关联 GameUserRepo
    if col_conditions:
        exists_clause = exists(
            select(1).where(
                GameUserRepo.game_repo_id == GameRepo.id,
                *col_conditions
            )
        )
        game_conditions.append(exists_clause)

    # 3. 处理全局多维度模糊搜索
    if q and q.strip():
        search_term = f"%{q.strip()}%"
        game_search_conditions = or_(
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
                    GameUserRepo.is_deleted == 0
                )
            )
        )
        game_conditions.append(game_search_conditions)

    # 4. 精确统计符合条件的总游戏数
    count_stmt = select(func.count(GameRepo.id))
    if game_conditions:
        count_stmt = count_stmt.where(*game_conditions)
    total_res = await db.execute(count_stmt)
    total = total_res.scalar() or 0

    # 5. 分页查询游戏列表
    stmt = select(GameRepo)
    if game_conditions:
        stmt = stmt.where(*game_conditions)

    if sort_by in ["play_hours_desc", "play_hours"]:
        subq_where = [GameUserRepo.game_repo_id == GameRepo.id, GameUserRepo.is_deleted == 0]
        if platform and platform.strip():
            subq_where.append(_get_platform_condition(platform))
        play_hours_subq = select(func.coalesce(func.sum(GameUserRepo.play_hours), 0.0)).where(*subq_where).correlate(GameRepo).scalar_subquery()
        stmt = stmt.order_by(desc(play_hours_subq), desc(GameRepo.id))
    elif sort_by in ["title_asc", "name_asc"]:
        stmt = stmt.order_by(GameRepo.title.asc(), GameRepo.original_title.asc())
    elif sort_by in ["title_desc", "name_desc"]:
        stmt = stmt.order_by(GameRepo.title.desc(), GameRepo.original_title.desc())
    elif sort_by in ["price_desc", "price"]:
        subq_where = [GameUserRepo.game_repo_id == GameRepo.id, GameUserRepo.is_deleted == 0]
        if platform and platform.strip():
            subq_where.append(_get_platform_condition(platform))
        price_subq = select(func.coalesce(func.max(GameUserRepo.reference_price), 0.0)).where(*subq_where).correlate(GameRepo).scalar_subquery()
        stmt = stmt.order_by(desc(price_subq), desc(GameRepo.id))
    elif sort_by == "price_asc":
        subq_where = [GameUserRepo.game_repo_id == GameRepo.id, GameUserRepo.is_deleted == 0]
        if platform and platform.strip():
            subq_where.append(_get_platform_condition(platform))
        price_subq = select(func.coalesce(func.max(GameUserRepo.reference_price), 0.0)).where(*subq_where).correlate(GameRepo).scalar_subquery()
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
    stmt = stmt.offset(offset).limit(page_size)

    result = await db.execute(stmt)
    games = result.scalars().unique().all()
    
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "items": games,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages
    }

@router.post("", response_model=GameOut, summary="录入游戏与个人资产")
async def create_game(
    payload: GameCreate,
    db: AsyncSession = Depends(get_db)
):
    existing_game = None
    source = payload.source or "MANUAL"
    source_id = payload.source_id or (str(payload.igdb_id) if payload.igdb_id else None)

    if source_id:
        stmt = select(GameRepo).where(GameRepo.source_id == source_id, GameRepo.is_deleted == 0)
        res = await db.execute(stmt)
        existing_game = res.scalar_one_or_none()

    if not existing_game:
        cover_local = await image_service.download_and_cache_image(
            payload.cover_url, "covers", game_title=payload.title, original_title=payload.original_title
        )
        new_game = GameRepo(
            source=source,
            source_id=source_id,
            title=payload.title,
            original_title=payload.original_title,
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
            is_deleted=0
        )
        db.add(new_game)
        await db.flush()
        target_game = new_game
    else:
        target_game = existing_game

    col_data = _normalize_dict(payload.collection.model_dump())
    new_collection = GameUserRepo(
        game_repo_id=target_game.id,
        is_deleted=0,
        **col_data
    )
    db.add(new_collection)
    await db.commit()
    await db.refresh(target_game)
    return target_game

@router.get("/{game_id}", response_model=GameOut, summary="获取单个游戏详情")
async def get_game_detail(
    game_id: int,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
    res = await db.execute(stmt)
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")

    screenshot_value = game.screenshots or ""
    needs_remote_detail_media = (
        bool(game.banner_local_path)
        or "/static/" in screenshot_value
        or screenshot_value in ("", "[]")
    )
    if needs_remote_detail_media:
        metadata = await igdb_service.scrape_game_metadata(game.original_title or game.title)
        game.banner_local_path = None
        if metadata:
            if metadata.banner_url:
                game.banner_url = metadata.banner_url
            if metadata.screenshots:
                game.screenshots = metadata.screenshots
        elif "/static/" in screenshot_value:
            game.screenshots = None
        await db.commit()
        await db.refresh(game)

    return game

@router.patch("/{game_id}", response_model=GameOut, summary="更新游戏档案与剧照画廊")
async def update_game(
    game_id: int,
    payload: GameUpdate,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
    res = await db.execute(stmt)
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    
    update_data = _normalize_dict(payload.model_dump(exclude_unset=True))
    for field, val in update_data.items():
        setattr(game, field, val)
        
    await db.commit()
    await db.refresh(game)
    return game


@router.post("/{game_id}/calibrate", response_model=GameOut, summary="以选定的刮削候选校准公共游戏资料")
async def calibrate_game_metadata(
    game_id: int,
    payload: ScrapedGameItem,
    db: AsyncSession = Depends(get_db)
):
    """只更新 game_repo 公共资料，绝不修改关联的个人收藏版本。"""
    stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
    res = await db.execute(stmt)
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")

    # 同步来源和 source_id 是账户库对账身份，校准资料时必须保持不变。
    public_fields = (
        "title", "original_title", "summary", "cover_url", "banner_url", "release_date",
        "developer", "publisher", "genres", "critic_rating", "director", "protagonist",
        "franchise", "story_duration", "completion_duration", "age_rating", "official_price",
        "screenshots",
    )
    for field in public_fields:
        setattr(game, field, getattr(payload, field))

    # 封面需要重新缓存；详情横幅和剧照保持远程 URL，由前端按需加载。
    game.cover_local_path = await image_service.download_and_cache_image(
        payload.cover_url, "covers", game_title=payload.title, original_title=payload.original_title
    )
    game.banner_local_path = None

    await db.commit()
    await db.refresh(game)
    return game

@router.delete("/{game_id}", summary="删除游戏及其所有资产记录")
async def delete_game(game_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(GameRepo).where(GameRepo.id == game_id)
    res = await db.execute(stmt)
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    
    # 级联删除/软删除
    game.is_deleted = 1
    for col in game.collections:
        col.is_deleted = 1
    await db.commit()
    return {"message": "Game deleted successfully"}

@router.post("/{game_id}/collections", response_model=CollectionOut, summary="为已有游戏新增资产版本")
async def add_collection_to_game(
    game_id: int,
    payload: CollectionCreate,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameRepo).where(GameRepo.id == game_id, GameRepo.is_deleted == 0)
    res = await db.execute(stmt)
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Game not found")

    col_dict = _normalize_dict(payload.model_dump())
    new_col = GameUserRepo(game_repo_id=game_id, is_deleted=0, **col_dict)
    db.add(new_col)
    await db.commit()
    await db.refresh(new_col)
    return new_col

@router.put("/collections/{collection_id}", response_model=CollectionOut, summary="更新个人资产记录")
async def update_collection(
    collection_id: int,
    payload: CollectionUpdate,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameUserRepo).where(GameUserRepo.id == collection_id, GameUserRepo.is_deleted == 0)
    res = await db.execute(stmt)
    col = res.scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Collection item not found")

    update_dict = _normalize_dict(payload.model_dump(exclude_unset=True))
    for field, val in update_dict.items():
        setattr(col, field, val)

    await db.commit()
    await db.refresh(col)
    return col

@router.delete("/collections/{collection_id}", summary="删除单个资产条目")
async def delete_collection(
    collection_id: int,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameUserRepo).where(GameUserRepo.id == collection_id, GameUserRepo.is_deleted == 0)
    res = await db.execute(stmt)
    col = res.scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Collection item not found")

    col.is_deleted = 1
    remaining_collection_count = await db.scalar(
        select(func.count(GameUserRepo.id)).where(
            GameUserRepo.game_repo_id == col.game_repo_id,
            GameUserRepo.is_deleted == 0,
        )
    )
    # 最后一个版本被删除时，游戏本体也从游戏库中软删除，避免留下无版本孤儿记录。
    if not remaining_collection_count:
        game = await db.get(GameRepo, col.game_repo_id)
        if game:
            game.is_deleted = 1
    await db.commit()
    return {"message": "Collection item deleted"}


@router.post("/calibrate-prices", summary="全库缺失与0元参考价格自动校准与对账")
async def calibrate_game_prices(
    limit: Optional[int] = Query(None, description="最大校准数量限制"),
    db: AsyncSession = Depends(get_db)
):
    from app.services.price_calibration_service import price_calibration_service
    return await price_calibration_service.calibrate_zero_prices(db, limit=limit)

