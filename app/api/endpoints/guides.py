from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.guide import GuideCreateIn, GuideImportIn, GuideItemOut, GuideListOut, GuideSearchOut, GuideUpdateIn
from app.schemas.response import ApiResponse
from app.services.game.guide_service import guide_service

router = APIRouter()


@router.get("/{game_id}/guides", response_model=ApiResponse[GuideListOut], summary="已录入攻略")
async def list_game_guides(game_id: int, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await guide_service.list_guides(db, game_id))


@router.get("/{game_id}/guides/search", response_model=ApiResponse[GuideSearchOut], summary="搜索攻略候选")
async def search_game_guides(
    game_id: int,
    q: Optional[str] = Query(None, description="关键词，默认游戏名"),
    item_type: Optional[str] = Query(None, description="video / article / all"),
    category: Optional[str] = Query(None, description="分类，空为不限"),
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(20, ge=1, le=50, description="每页条数"),
    sort: Optional[str] = Query(None, description="已忽略，按关键词相关性返回"),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(
        await guide_service.search_guides(db, game_id, q or "", item_type, category, sort, page, page_size)
    )


@router.post("/{game_id}/guides", response_model=ApiResponse[GuideItemOut], summary="手动粘贴攻略")
async def create_game_guide(game_id: int, payload: GuideCreateIn, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await guide_service.create_manual(db, game_id, payload))


@router.post("/{game_id}/guides/import", response_model=ApiResponse[GuideListOut], summary="录入勾选攻略")
async def import_game_guides(game_id: int, payload: GuideImportIn, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await guide_service.import_items(db, game_id, payload))


@router.patch("/{game_id}/guides/{item_id}", response_model=ApiResponse[GuideItemOut], summary="更新已录攻略")
async def update_game_guide(
    game_id: int, item_id: int, payload: GuideUpdateIn, db: AsyncSession = Depends(get_db)
):
    return ApiResponse.ok(await guide_service.update_item(db, game_id, item_id, payload))


@router.delete("/{game_id}/guides/{item_id}", response_model=ApiResponse[dict], summary="移除已录攻略")
async def delete_game_guide(game_id: int, item_id: int, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await guide_service.delete_item(db, game_id, item_id))
