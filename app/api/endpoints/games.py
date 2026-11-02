from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.consts import DEFAULT_SORT
from app.core.database import get_db
from app.schemas.game import (
    CollectionCreate,
    CollectionOut,
    CollectionUpdate,
    GameCreate,
    GameDetailOut,
    GameOut,
    GamePlatformCountsOut,
    GameUpdate,
    PaginatedGamesOut,
    ScrapedGameItem,
)
from app.schemas.response import ApiResponse
from app.services.game.game_service import game_service

router = APIRouter()


@router.get("", response_model=ApiResponse[PaginatedGamesOut], summary="分页列表")
async def list_games(
    page: int = Query(1, ge=1, description="当前页码，从1开始"),
    page_size: int = Query(24, ge=1, le=100, description="每页条数，默认24条（3排×8个）"),
    platform: Optional[str] = Query(None, description="平台筛选"),
    media_type: Optional[str] = Query(None, description="介质筛选"),
    region: Optional[str] = Query(None, description="区服筛选"),
    q: Optional[str] = Query(None, description="搜索关键字（标题/原名/开发商/发行商/系列/主角/标签）"),
    sort_by: str = Query(DEFAULT_SORT, description="排序方式: play_hours_desc (默认), created_at_desc, release_date_desc, price_desc, title_asc, title_desc, rating_desc"),
    platform_exact: bool = Query(False, description="精确匹配机型（二级 Tab 用，如 PlayStation 5 / Nintendo Switch 2），默认按平台家族展开"),
    purchase_channel: Optional[str] = Query(None, description="入手渠道精确筛选（二级 Tab 用，如 PlayStation Plus）"),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await game_service.list_games(
        db, page, page_size, platform, media_type, region, q, sort_by,
        platform_exact=platform_exact, purchase_channel=purchase_channel,
    ))


@router.get("/counts", response_model=ApiResponse[GamePlatformCountsOut], summary="平台数量")
async def game_platform_counts(db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await game_service.platform_counts(db))


@router.post("", response_model=ApiResponse[GameOut], summary="录入游戏")
async def create_game(payload: GameCreate, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await game_service.create_game(db, payload))


@router.get("/{game_id}", response_model=ApiResponse[GameDetailOut], summary="游戏详情")
async def get_game_detail(
    game_id: int,
    platform: Optional[str] = Query(None, description="平台筛选，与列表接口一致；空表示全部游戏"),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await game_service.get_game_detail(db, game_id, platform))


@router.patch("/{game_id}", response_model=ApiResponse[GameOut], summary="更新游戏")
async def update_game(game_id: int, payload: GameUpdate, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await game_service.update_game(db, game_id, payload))


@router.post("/{game_id}/calibrate", response_model=ApiResponse[GameOut], summary="校准游戏")
async def calibrate_game_metadata(
    game_id: int,
    payload: ScrapedGameItem,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await game_service.calibrate_game_metadata(db, game_id, payload))


@router.delete("/{game_id}", response_model=ApiResponse[dict], summary="删除游戏")
async def delete_game(game_id: int, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await game_service.delete_game(db, game_id))


@router.post("/{game_id}/collections", response_model=ApiResponse[CollectionOut], summary="新增游戏版本")
async def add_collection_to_game(
    game_id: int,
    payload: CollectionCreate,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await game_service.add_collection(db, game_id, payload))


@router.patch(
    "/{game_id}/collections/{collection_id}",
    response_model=ApiResponse[CollectionOut],
    summary="更新游戏版本",
)
async def update_collection(
    game_id: int,
    collection_id: int,
    payload: CollectionUpdate,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await game_service.update_collection(db, game_id, collection_id, payload))


@router.delete(
    "/{game_id}/collections/{collection_id}",
    response_model=ApiResponse[dict],
    summary="删除游戏版本",
)
async def delete_collection(
    game_id: int, collection_id: int, db: AsyncSession = Depends(get_db)
):
    return ApiResponse.ok(await game_service.delete_collection(db, game_id, collection_id))
